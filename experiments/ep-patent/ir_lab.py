"""Build engine-compatible 7P IR candidates from EP4148478B1 embodiments and
probe what the shared Optiland backend can actually trace.

The shared engine v0.1 supports a single aperture stop at the first refracting
surface and no explicit internal stops.  Internal stops are approximated by the
clear semi-diameters of the following lens surfaces (the same convention used by
examples/7p-ep4148478b1-emb2-seed.json): S1 -> L3 front (IR S5), S2 -> L5 front
(IR S9).  Full 3-stop ray tracing is done separately in lenslab.py.
"""
import copy
import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent
WORKSPACE = ROOT.parent.parent
sys.path.insert(0, str(WORKSPACE / "engine"))

import numpy as np  # noqa: E402
from backends import OptilandBackend, analyze, settings_normalize  # noqa: E402

import lenslab as lab  # noqa: E402

def lens_sequence(ex):
    """Patent aspheric surface numbers in sequential order (14 for every 7P)."""
    return sorted(int(k) for k in ex["asphere"])


def stop_ir_mapping(ex):
    """IR surface that approximates each internal stop (the next aspheric surface)."""
    seq = lens_sequence(ex)
    mapping = {}
    for key, info in ex["stops"].items():
        nxt = [s for s in seq if s > info["surface"]]
        mapping[key] = seq.index(nxt[0]) + 1 if nxt else None
    return mapping


FIELD_LIST = [0.0, 0.3, 0.5, 0.7, 0.8, 1.0]


def make_ir(ex, scale, semis, fov=85.0, image_height=5.16,
            epd=None, name=None, tag=None, source_note=""):
    epd = lab.EPD_TARGET if epd is None else epd
    rows, z = lab.surface_rows(ex)
    byk = {r["patent_surface"]: r for r in rows}
    seq = lens_sequence(ex)
    image = lab.image_surface(ex)
    filt = lab.filter_surface(ex)
    surfaces = []
    for i, k in enumerate(seq):
        nxt = seq[i + 1] if i + 1 < len(seq) else None
        if nxt is not None:
            thickness = z[nxt] - z[k]
        else:
            # Replace the filter by an air-equivalent thickness (same convention
            # as the existing Emb2 seed).
            thick = z[image] - z[k]
            if filt is not None:
                t_glass = byk[filt]["thickness_mm"]
                thick = thick - t_glass + t_glass / byk[filt]["nd"]
            thickness = thick
        r = byk[k]
        mat = r["material"]
        material_after = "AIR" if mat is None else {"nd": float(r["nd"]), "vd": float(r["vd"])}
        asp = ex["asphere"][str(k)]
        asphere = [float(asp.get(f"A{n}", 0.0)) / scale ** (n - 1)
                   for n in range(4, 31, 2)]
        surfaces.append({
            "id": f"S{i + 1}",
            "curvature": (1.0 / r["radius_mm"]) / scale,
            "conic": float(asp.get("conic", 0.0)),
            "asphere": asphere,
            "thickness_mm": thickness * scale,
            "semi_diameter_mm": semis[k] * scale,
            "material_after": material_after,
        })
    lens = {
        "schema_version": 1,
        "name": name or f"7P EP4148478B1 Emb{ex['embodiment']} candidate",
        "stop_surface": 1,
        "epd_mm": epd,
        "fov_deg": float(fov),
        "image_height_mm": float(image_height),
        "surfaces": surfaces,
        "source": {
            "kind": "patent-example",
            "url": "https://patents.google.com/patent/EP4148478B1/en",
            "description": (
                f"EP4148478B1 Embodiment {ex['embodiment']} (f={ex['meta'].get('f_mm')} mm, "
                f"Fno={ex['meta'].get('fno')}, HFOV={ex['meta'].get('hfov_deg')} deg), "
                f"uniformly scaled by {scale:.6f} to EFL {lab.TARGET['efl_mm']} mm. "
                "Front aperture stop ST (published offset) approximated at the first lens "
                "surface; internal stops S1/S2 approximated by the clear semi-diameters of "
                "L3/L5 front (published effective radii); filter replaced by air-equivalent "
                f"thickness; A4-A30 retained. {source_note}"
            ),
        },
    }
    if tag:
        lens["tag"] = tag
    return lens


def lens_to_optic(lens, wavelength=0.5876, fields=FIELD_LIST):
    settings = settings_normalize({"wavelength_um": wavelength, "pupil_grid": 32})
    settings["fields"] = list(fields)
    o = OptilandBackend().build(lens, settings)
    return o


def trace_field(optic, lens, field, wavelength, num_rays=5):
    """Trace one normalized field; report finite / un-vignetted ray counts."""
    num_surf = len(lens["surfaces"]) + 1
    optic.trace(0.0, field, wavelength, num_rays, "hexapolar")
    out = []
    for i in range(1, num_surf + 1):
        x = np.asarray(optic.surfaces.x[i, :], dtype=float).ravel()
        y = np.asarray(optic.surfaces.y[i, :], dtype=float).ravel()
        inten = np.asarray(optic.surfaces.intensity[i, :], dtype=float).ravel()
        finite = np.isfinite(x) & np.isfinite(y)
        unvignetted = finite & (inten > 0)
        out.append({
            "surface": i,
            "finite": int(finite.sum()),
            "unvignetted": int(unvignetted.sum()),
            "max_r_finite": float(np.sqrt(x[finite] ** 2 + y[finite] ** 2).max()) if finite.any() else None,
            "max_r_unvignetted": float(np.sqrt(x[unvignetted] ** 2 + y[unvignetted] ** 2).max()) if unvignetted.any() else None,
        })
    return out


def first_failure(optic, lens, field, wavelength, num_rays=5):
    stats = trace_field(optic, lens, field, wavelength, num_rays)
    for s in stats:
        if s["finite"] == 0:
            return s["surface"], stats
    return None, stats


def on_axis_heights(lens, wavelength=0.5876, num_rays=5):
    """Max unvignetted radius per IR surface at field 0."""
    o = lens_to_optic(lens, wavelength)
    stats = trace_field(o, lens, 0.0, wavelength, num_rays)
    return {s["surface"]: s["max_r_unvignetted"] for s in stats}


def full_field_heights(lens, wavelength=0.5876, fields=FIELD_LIST, num_rays=12):
    """Max unvignetted radius per surface over fields (finite rays only)."""
    o = lens_to_optic(lens, wavelength)
    acc = {}
    finite_count = {}
    for f in fields:
        stats = trace_field(o, lens, f, wavelength, num_rays)
        for s in stats:
            i = s["surface"]
            if s["max_r_unvignetted"] is not None:
                acc[i] = max(acc.get(i, 0.0), s["max_r_unvignetted"])
            if s["finite"] > 0:
                finite_count[i] = finite_count.get(i, 0) + 1
    return acc, finite_count


def seed_semis(on_axis, ex, scale, margin=1.1, stop_override=True):
    """Adapted convention of the existing Emb2 seed: 1.1 x on-axis marginal height,
    except the internal-stop surfaces which take the published stop radii."""
    seq = lens_sequence(ex)
    mapping = stop_ir_mapping(ex)
    ir_to_patent = {i + 1: k for i, k in enumerate(seq)}
    semis = {}
    for k in seq:
        ir = seq.index(k) + 1
        h = on_axis.get(ir) or lab.EPD_TARGET / 2 / scale
        semis[k] = max(margin * h, lab.EPD_TARGET / 2 / scale if k == seq[0] else 0.0)
    if stop_override:
        stops = ex["stops"]
        for key, ir in mapping.items():
            if ir is not None:
                semis[ir_to_patent[ir]] = stops[key]["effective_radius_mm"]
    return semis


def run_engine(lens, mode, wavelength=0.5876, pixel_pitch_um=1.0, pupil_grid=32,
               mtf_fields=None):
    settings = settings_normalize({"wavelength_um": wavelength,
                                   "pixel_pitch_um": pixel_pitch_um,
                                   "pupil_grid": pupil_grid, "device": "cpu"})
    return analyze(lens, "optiland", settings, mode, mtf_fields=mtf_fields)


def summarize_engine(lens, label):
    out = {"label": label}
    try:
        fo = run_engine(lens, "first_order")
        out["first_order"] = {k: fo[k] for k in ("efl_mm", "f_number", "ttl_mm", "image_height_real_mm")}
    except Exception as e:  # noqa: BLE001
        out["first_order"] = {"error": f"{type(e).__name__}: {e}"}
    try:
        sp = run_engine(lens, "spot")
        out["spot_um"] = sp["spot_um"]
        out["image_height_real_mm"] = sp.get("image_height_real_mm")
    except Exception as e:  # noqa: BLE001
        out["spot_um"] = {"error": f"{type(e).__name__}: {e}"}
    return out


if __name__ == "__main__":
    data = lab.load_examples()
    for ex in data["examples"]:
        emb = ex["embodiment"]
        scale = lab.TARGET["efl_mm"] / ex["meta"]["f_mm"]
        # preliminary IR with deliberately generous but geometry-safe semis
        prelim_semis = {k: 1.6 for k in lens_sequence(ex)}
        prelim = make_ir(ex, scale, prelim_semis)
        onax = on_axis_heights(prelim)
        semis = seed_semis(onax, ex, scale)
        lens = make_ir(ex, scale, semis)
        info = {"embodiment": emb, "scale": scale,
                "on_axis_heights": {k: (None if v is None else round(v, 4)) for k, v in onax.items()},
                "semis": {str(k): round(v, 4) for k, v in semis.items()}}
        for f in FIELD_LIST:
            try:
                o = lens_to_optic(lens)
                fail, stats = first_failure(o, lens, f, 0.5876, 5)
                info[f"field_{f}"] = {"first_failure_surface": fail,
                                      "finite_at_last": stats[-1]["finite"]}
            except Exception as e:  # noqa: BLE001
                info[f"field_{f}"] = {"error": f"{type(e).__name__}: {e}"}
        print(json.dumps(info, ensure_ascii=False))
