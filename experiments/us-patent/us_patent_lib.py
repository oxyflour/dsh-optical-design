"""Shared helpers for adapting US11635587B2 examples into the 7P lens IR.

Only reads the patent-derived JSON and the local engine.  It never modifies
shared files.  Lengths are mm; angles are degrees.
"""
from __future__ import annotations

import copy
import json
import math
import pathlib
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "engine"))

from model import sag, geometry, validate  # noqa: E402
from backends import OptilandBackend, analyze  # noqa: E402

TARGET = json.loads((ROOT / "examples" / "7p-target.json").read_text(encoding="utf8"))
EXAMPLES = json.loads((HERE / "us11635587-examples.json").read_text(encoding="utf8"))["examples"]
SETTINGS = {"device": "cpu", "pixel_pitch_um": 1.0, "wavelength_um": 0.5876,
            "pupil_grid": 32, "curve": False}
F_TARGET = TARGET["efl_mm"]
EPD_TARGET = F_TARGET / TARGET["f_number"]
TARGET_MTF_FIELDS = [0.0, 0.3, 0.5, 0.8]
FREQ = 125.0 / TARGET["pixel_pitch_um"]  # 125 lp/mm


def example(index):
    return next(e for e in EXAMPLES if e["index"] == index)


def _curvature(radius):
    return 0.0 if radius is None else 1.0 / radius


def scaled_lens(ex, f_target=F_TARGET, ca_scheme="onaxis", margin=1.05,
                stop_plate=False, plate_nd=1.01, plate_vd=100.0,
                ca_override=None):
    """Return (lens, info).  Uniformly scale the patent example to f_target.

    * asphere A_(2j) scales as s^(1-2j)
    * the IR filter is removed and its glass thickness replaced by t/n
    * the patent's front stop (|d| in front of L1) is approximated at S1 for
      the 14-surface IR; optional stop_plate=True prepends a near-air plane
      parallel window so that the entrance pupil stays |d| in front of L1.
    """
    s = f_target / ex["f_mm"]
    surf = []
    for rec in ex["surfaces_2_15"]:
        # R' = s R, therefore c' = c / s (curvature scales inversely with length)
        c = _curvature(rec["radius_mm"]) / s
        asp = [a * (s ** (1 - (4 + 2 * j))) for j, a in enumerate(rec["asphere_A4_A20"])]
        surf.append({
            "curvature": c,
            "conic": rec["conic"],
            "asphere": asp,
            "thickness_mm": rec["d_mm"] * s,
            "material": None if rec["nd"] is None else {"nd": rec["nd"], "vd": rec["vd"]},
        })
    # last lens surface thickness: d15 + filter air-equivalent + d19
    fl = ex["filter"]
    last_d = surf[-1]["thickness_mm"] + (
        fl["thickness_mm"] / fl["nd"] + fl["to_image_after_filter_mm"]) * s
    surf[-1]["thickness_mm"] = last_d
    # geometry/validity guard: non-zero thickness
    for r in surf:
        r["thickness_mm"] = max(r["thickness_mm"], 1e-4)

    # provisional large clear apertures for tracing/optimisation
    placeholder = 6.0
    stem = []
    for r in surf:
        stem.append({
            "curvature": r["curvature"], "conic": r["conic"],
            "asphere": r["asphere"], "thickness_mm": r["thickness_mm"],
            "semi_diameter_mm": placeholder,
            "material_after": r["material"] if r["material"] is not None else "AIR",
        })
    # material_after: front of each lens gets material, back is AIR
    # stem already alternates because the patent rows alternate lens/air.
    lens = {
        "schema_version": 1,
        "name": f"US11635587B2 Ex{ex['index']} scaled",
        "source": {
            "kind": "patent-example",
            "url": "https://patents.google.com/patent/US11635587B2/en",
            "description": "",
        },
        "epd_mm": EPD_TARGET,
        "fov_deg": TARGET["fov_deg"],
        "image_height_mm": TARGET["image_height_mm"],
        "stop_surface": 1,
        "surfaces": stem,
    }
    # IDs
    for j, srec in enumerate(lens["surfaces"], 1):
        srec["id"] = f"S{j}"

    # determine clear apertures
    if ca_scheme == "onaxis":
        ca = onaxis_clear_apertures(lens, margin=margin)
    elif ca_scheme == "safe":
        ca = safe_clear_apertures(lens)
    elif ca_scheme == "field08":
        ca = field_clear_apertures(lens, field=0.8, margin=margin)
    elif ca_scheme == "field10":
        ca = field_clear_apertures(lens, field=1.0, margin=margin)
    elif ca_scheme == "override":
        ca = list(ca_override)
    else:
        raise ValueError(ca_scheme)
    if len(ca) != 14:
        raise ValueError("expected 14 clear apertures")
    for srec, c in zip(lens["surfaces"], ca):
        srec["semi_diameter_mm"] = c

    info = {
        "scale": s,
        "source_f_mm": ex["f_mm"], "source_fno": ex["fno"],
        "source_hfov_deg": ex["hfov_deg"], "source_ih_mm": ex["ih_mm"],
        "source_ttl_mm": ex["ttl_mm"],
        "scaled_native_ih_mm": ex["ih_mm"] * s,
        "scaled_native_hfov_deg": ex["hfov_deg"],
        "scaled_native_fno": ex["fno"],
        "stop_offset_mm": abs(ex["stop_printed_d_mm"]) * s,
        "stop_printed_d_mm": ex["stop_printed_d_mm"],
        "stop_handling": "front stop approximated at S1 (stop on L1)" if not stop_plate else
                         "front stop represented by a near-air plane-parallel window in front of L1",
        "filter_air_equiv_removed": True,
        "last_surface_to_image_mm": last_d,
        "ca_scheme": ca_scheme,
    }

    if stop_plate:
        # Prepend S0 (plate front = aperture stop) and S1 (plate back).
        # n=1.01 and t = offset gives an optical path close to air while keeping
        # the entrance pupil offset.  Only for diagnostic comparison; it makes
        # lens_count 8 (7 powered lenses + 1 zero-power window).
        d = info["stop_offset_mm"]
        plate = [
            {"id": "S0", "curvature": 0.0, "conic": 0.0, "asphere": [0.0] * 9,
             "thickness_mm": d, "semi_diameter_mm": max(EPD_TARGET / 2 * margin, 1.0),
             "material_after": {"nd": plate_nd, "vd": plate_vd}},
            {"id": "S1", "curvature": 0.0, "conic": 0.0, "asphere": [0.0] * 9,
             "thickness_mm": 0.001, "semi_diameter_mm": max(ca[0], 1.0),
             "material_after": "AIR"},
        ]
        lens["surfaces"] = plate + lens["surfaces"]
        for j, srec in enumerate(lens["surfaces"], 1):
            srec["id"] = f"S{j}"
        lens["epd_mm"] = EPD_TARGET
        info["plate"] = {"nd": plate_nd, "vd": plate_vd, "thickness_mm": d}

    lens["name"] = (f"US11635587B2 Ex{ex['index']} adapted f={f_target:g} "
                    f"({ca_scheme}{', stop window' if stop_plate else ', stop@L1'})")
    lens["source"]["description"] = (
        f"US11635587B2 Example {ex['index']} (f={ex['f_mm']} mm, Fno={ex['fno']}, "
        f"HFOV={ex['hfov_deg']} deg, ih={ex['ih_mm']} mm, TTL={ex['ttl_mm']} mm). "
        f"Uniformly scaled by {s:.6f} to target EFL {f_target} mm. Stop at "
        f"{info['stop_offset_mm']:.4f} mm in front of L1 (patent printed d="
        f"{ex['stop_printed_d_mm']}); {info['stop_handling']}. IR cut filter "
        f"(nd={fl['nd']}, t={fl['thickness_mm']} mm) replaced by air-equivalent "
        f"back distance. A4-A20 retained. Clear semi-diameters: {ca_scheme}. "
        f"Native scaled image height {info['scaled_native_ih_mm']:.3f} mm at "
        f"HFOV {ex['hfov_deg']} deg; target metadata fov/IH are kept fixed.")
    return lens, info


def onaxis_clear_apertures(lens, margin=1.05):
    """1.05 x on-axis marginal ray height at each surface (seed method).

    The provisional apertures are large enough that the on-axis ray is not
    clipped.  Only the meridional marginal ray (P=1) is needed for the
    rotationally symmetric system.
    """
    l = copy.deepcopy(lens)
    for s in l["surfaces"]:
        s["semi_diameter_mm"] = 6.0
    o = OptilandBackend().build(l, SETTINGS)
    o.trace_generic(0.0, 0.0, 0.0, 1.0, SETTINGS["wavelength_um"])
    hs = np.abs(np.asarray(o.surfaces.y, dtype=float)[:, 0])
    # rows: 0 object, 1..N surfaces, N+1 image
    vals = [float(hs[i]) for i in range(1, len(l["surfaces"]) + 1)]
    return [max(v * margin, 0.05) for v in vals]


def _slope(s, r, dr=1e-4):
    return (sag(s, r + dr) - sag(s, r - dr)) / (2 * dr)


def safe_clear_apertures(lens, slope_limit=2.0, sag_limit=2.5, gap_min=0.02,
                         r_step=0.005, r_cap=6.0):
    """Largest radius per surface that is locally reasonable and geometrically
    non-intersecting with its neighbours.  This is an exploration bound, not a
    manufacturing specification."""
    ss = lens["surfaces"]
    n = len(ss)
    slope_lim = []
    for s in ss:
        last = 0.0
        for k in range(1, int(r_cap / r_step) + 1):
            r = k * r_step
            try:
                if abs(sag(s, r)) > sag_limit or abs(_slope(s, r)) > slope_limit:
                    break
            except Exception:
                break
            last = r
        slope_lim.append(last)

    pair_lim = []
    for i in range(n - 1):
        a, b = ss[i], ss[i + 1]
        last = 0.0
        for k in range(1, int(r_cap / r_step) + 1):
            r = k * r_step
            try:
                gap = a["thickness_mm"] + sag(b, r) - sag(a, r)
            except Exception:
                break
            if not math.isfinite(gap) or gap <= gap_min:
                break
            last = r
        pair_lim.append(last)
    # image space after last surface
    last = 0.0
    a = ss[-1]
    for k in range(1, int(r_cap / r_step) + 1):
        r = k * r_step
        try:
            gap = a["thickness_mm"] - sag(a, r)
        except Exception:
            break
        if not math.isfinite(gap) or gap <= gap_min:
            break
        last = r
    image_lim = last

    ca = []
    for i in range(n):
        lims = [slope_lim[i]]
        if i > 0:
            lims.append(pair_lim[i - 1])
        if i < n - 1:
            lims.append(pair_lim[i])
        else:
            lims.append(image_lim)
        ca.append(max(min(lims), 0.05))
    return ca


def field_clear_apertures(lens, field=0.8, margin=1.05):
    """CA = min(safe bound, |chief(height at field)| + margin*onaxis height).

    Computed with the provisional stop-at-L1 model and generous apertures so
    that the chief ray is not clipped while estimating the footprint.  This
    approximates the beam envelope that a real clear aperture must cover.
    """
    l = copy.deepcopy(lens)
    for s in l["surfaces"]:
        s["semi_diameter_mm"] = 6.0
    o = OptilandBackend().build(l, SETTINGS)
    # on-axis marginal
    o.trace_generic(0.0, 0.0, 0.0, 1.0, SETTINGS["wavelength_um"])
    marg = np.abs(np.asarray(o.surfaces.y, dtype=float)[:, 0])
    # chief at requested normalized field
    o.trace_generic(0.0, field, 0.0, 0.0, SETTINGS["wavelength_um"])
    chief = np.abs(np.asarray(o.surfaces.y, dtype=float)[:, 0])
    n = len(l["surfaces"])
    safe = safe_clear_apertures(l)
    out = []
    for i in range(n):
        m = float(marg[i + 1]); c = float(chief[i + 1])
        target = c + margin * m
        if not (math.isfinite(m) and math.isfinite(c)):
            target = safe[i]
        out.append(max(min(target, safe[i]), 0.05))
    return out


def geometry_info(lens):
    g = geometry(lens)
    return {"ttl_mm": g["ttl_mm"], "min_gap_mm": g["min_gap_mm"],
            "valid": g["valid"], "gaps": g["gaps"]}


def first_order_optiland(lens):
    try:
        return analyze(lens, "optiland", SETTINGS, "first_order")
    except Exception as e:  # noqa: BLE001
        return {"error": f"{type(e).__name__}: {e}"}


def paraxial(lens):
    try:
        return analyze(lens, "paraxial", SETTINGS, "first_order")
    except Exception as e:  # noqa: BLE001
        return {"error": f"{type(e).__name__}: {e}"}


def pupil_samples(angles=48, radii=10):
    a = np.linspace(0, 2 * np.pi, angles, endpoint=False)
    r = np.linspace(0.05, 0.95, radii)
    px = np.concatenate([[0.0], (r[:, None] * np.cos(a[None, :])).ravel()])
    py = np.concatenate([[0.0], (r[:, None] * np.sin(a[None, :])).ravel()])
    return px, py


def optic_for(lens):
    return OptilandBackend().build(lens, SETTINGS)


def per_field_trace(optic, fields=(0.0, 0.3, 0.5, 0.7, 0.8, 1.0)):
    """Trace a dense pupil sample at each normalized field.  Reports ray
    survival (finite AND nonzero intensity at the image), centroid image
    height and RMS radius about the centroid.  The chief ray is also checked
    separately for finite surface intersections (the engine's image-height
    criterion)."""
    px, py = pupil_samples()
    out = []
    for f in fields:
        o = optic
        chief = o.trace_generic(0.0, f, 0.0, 0.0, SETTINGS["wavelength_um"])
        cy = np.asarray(o.surfaces.y, dtype=float)[:, 0]
        cx = np.asarray(o.surfaces.x, dtype=float)[:, 0]
        chief_ok = bool(np.isfinite(cx).all() and np.isfinite(cy).all())
        first_bad = None
        if not chief_ok:
            first_bad = next((i for i in range(len(cy)) if not np.isfinite(cy[i])), None)
        rays = o.trace_generic(np.full_like(px, f), np.full_like(py, f), px, py,
                               SETTINGS["wavelength_um"])
        xx = np.asarray(o.surfaces.x, dtype=float)
        yy = np.asarray(o.surfaces.y, dtype=float)
        ii = np.asarray(rays.i, dtype=float)
        fin = (np.isfinite(xx[-1]) & np.isfinite(yy[-1]) & (ii > 0))
        rec = {"field": f, "chief_finite": chief_ok, "first_nonfinite_surface": first_bad,
               "usable_rays": int(fin.sum()), "sampled_rays": int(px.size)}
        if fin.any():
            x = xx[-1][fin]; y = yy[-1][fin]
            rec["transmission"] = float(fin.mean())
            rec["rms_um"] = float(np.sqrt(np.mean((x - x.mean()) ** 2 +
                                                  (y - y.mean()) ** 2)) * 1000)
            rec["centroid_x_mm"] = float(x.mean())
            rec["centroid_y_mm"] = float(y.mean())
        else:
            rec["transmission"] = 0.0
            rec["rms_um"] = None
        out.append(rec)
    return out


def per_field_mtf(optic, fields=TARGET_MTF_FIELDS, freq=FREQ):
    from optiland.mtf import SampledMTF
    out = []
    for f in fields:
        rec = {"field": f, "frequency_lp_mm": freq}
        try:
            mtf = SampledMTF(optic, field=(0, f), wavelength="primary",
                             num_rays=SETTINGS["pupil_grid"])
            vals = mtf.calculate_mtf([(freq, 0), (0, freq)])
            rec["sagittal"] = float(vals[0]); rec["tangential"] = float(vals[1])
        except Exception as e:  # noqa: BLE001
            rec["error"] = f"{type(e).__name__}: {e}"
        out.append(rec)
    return out


def evaluate(lens, do_engine=True, do_custom=True, do_mtf=True):
    res = {"name": lens["name"], "geometry": geometry_info(lens),
           "paraxial": paraxial(lens), "first_order": first_order_optiland(lens)}
    if do_engine:
        eng = {}
        for mode, extra in [("spot", None), ("mtf", TARGET_MTF_FIELDS)]:
            try:
                r = analyze(lens, "optiland", SETTINGS, mode, extra)
                if mode == "spot":
                    eng[mode] = {"ok": True,
                                 "image_height_real_mm": r.get("image_height_real_mm"),
                                 "spot_um": r.get("spot_um")}
                else:
                    eng[mode] = {"ok": True,
                                 "image_height_real_mm": r.get("image_height_real_mm"),
                                 "mtf": r.get("mtf")}
            except Exception as e:  # noqa: BLE001
                eng[mode] = {"ok": False, "error": f"{type(e).__name__}: {e}"}
        res["engine"] = eng
    if do_custom:
        o = optic_for(lens)
        res["trace"] = per_field_trace(o)
        if do_mtf:
            res["mtf"] = per_field_mtf(o)
    return res


def compact_eval(res):
    """Small set of numbers for tables."""
    fo = res.get("first_order", {})
    g = res.get("geometry", {})
    eng = res.get("engine", {})
    out = {
        "ttl_mm": g.get("ttl_mm"), "geometry_valid": g.get("valid"),
        "min_gap_mm": g.get("min_gap_mm"),
        "paraxial_efl_mm": res.get("paraxial", {}).get("efl_mm"),
        "optiland_efl_mm": fo.get("efl_mm"), "f_number": fo.get("f_number"),
        "focus_offset_mm": fo.get("paraxial_focus_offset_mm"),
        "engine_spot": eng.get("spot", {}).get("ok"),
        "engine_mtf": eng.get("mtf", {}).get("ok"),
        "engine_error": (eng.get("spot", {}).get("error") or
                         eng.get("mtf", {}).get("error")),
    }
    tr = {str(t["field"]): t for t in res.get("trace", [])}
    for f in ["0.0", "0.3", "0.5", "0.8", "1.0"]:
        t = tr.get(f)
        if t:
            out[f"trans_{f}"] = round(t.get("transmission", 0), 3)
            out[f"rms_um_{f}"] = None if t.get("rms_um") is None else round(t["rms_um"], 2)
            out[f"chief_{f}"] = t.get("chief_finite")
    for m in res.get("mtf", []):
        f = str(m["field"])
        if "error" in m:
            out[f"mtf_{f}"] = "ERR"
        else:
            out[f"mtf_{f}_sag"] = round(m["sagittal"], 3)
            out[f"mtf_{f}_tan"] = round(m["tangential"], 3)
    return out
