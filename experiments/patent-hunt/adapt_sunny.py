"""Adapt US20200363611A1 (Sunny) Embodiment 2 to the fixed 7P target IR.

Transcription corrections used (validated in probe_sunny.py / report.md):
  * nd=1.545 for the Abbe-56.11 glass (printed 1.68 is internally inconsistent
    with the patent's own lens focal lengths and system f);
  * S7 A4=-2.7775E-02, S7 A14=-1.5886E-02, S10 A12=-4.1680E-04,
    S11 A16=-1.5073E-06 (printed values are almost certainly typos).
The prescription is uniformly scaled so the engine d-line paraxial EFL is
exactly 5.52 mm.  The target entrance pupil is EPD=5.52/1.85=2.98378 mm.
The stop (0.7615 mm before S1 in the patent) is approximated at S1 because the
v0.1 IR only supports stop_surface=1.  The IR-cut filter is folded into the
air-equivalent final thickness.  Clear semi-diameters: S9 and S14 are anchored
by the patent's SAG51=-0.26 mm and SAG72=-1.42 mm conditions (effective radius
at the given sag); other surfaces use the 0.9-field live-ray envelope from the
faithful model +2%.  See report.md for the caveats (especially the FNO
convention question).
"""
from __future__ import annotations

import json
import math
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "experiments" / "optimizer"))

from model import geometry, validate  # noqa: E402
from backends import ParaxialBackend  # noqa: E402

import optiland.backend as be  # noqa: E402
from optiland import optic as optiland_optic  # noqa: E402
from optiland.materials.abbe import AbbeMaterial  # noqa: E402
from optiland.physical_apertures.radial import RadialAperture  # noqa: E402

from robust_intersection import install_robust_distance  # noqa: E402

RAW = HERE / "raw" / "us20200363611a1-emb2.json"
OUT = HERE / "candidates"
OUT.mkdir(exist_ok=True)
TARGET = {"efl_mm": 5.52, "f_number": 1.85, "fov_deg": 85.0, "image_height_mm": 5.16}
ORDERS = list(range(4, 21, 2))


def load_raw():
    return json.loads(RAW.read_text(encoding="utf8"))


def raw_rows(raw):
    rows = []
    for r in raw["surface_data"][:14]:
        a = raw["asphere"][f"S{r['surface']}"]
        rows.append({
            "surface": r["surface"],
            "radius_mm": r["radius_mm"],
            "thickness_mm": r["thickness_mm"],
            "nd": r.get("nd"),
            "vd": r.get("vd"),
            "k": r["k"],
            "A": [a[f"A{o}"] for o in ORDERS],
        })
    return rows


def build_optiland(surfaces, epd, semis, stop_offset=0.0, include_filter=None,
                   fields=(0, 0.3, 0.5, 0.7, 0.8, 1.0), fov=84.88, wavelength=0.58756):
    o = optiland_optic.Optic()
    o.surfaces.add(index=0, radius=math.inf, thickness=math.inf)
    if stop_offset > 0:
        o.surfaces.add(index=1, radius=math.inf, thickness=stop_offset, material="air", is_stop=True,
                       aperture=RadialAperture(epd / 2 * 1.02))
        base = 2
    else:
        base = 1
    n = len(surfaces)
    for j, r in enumerate(surfaces):
        idx = base + j
        mat = "air" if (r["surface"] % 2 == 0) else AbbeMaterial(r["nd"], r["vd"])
        o.surfaces.add(index=idx, radius=1.0 / (1.0 / r["radius_mm"]) if r["radius_mm"] not in (float("inf"), float("-inf")) else math.inf,
                       thickness=r["thickness_mm"], material=mat,
                       is_stop=(stop_offset == 0 and j == 0),
                       surface_type="even_asphere", conic=r["k"], coefficients=[0.0] + r["A"],
                       aperture=RadialAperture(semis[j]))
    next_index = base + n
    if include_filter is not None:
        fil = include_filter
        o.surfaces.add(index=next_index, radius=math.inf, thickness=fil["thickness_mm"],
                       material=AbbeMaterial(fil["nd"], fil["vd"]))
        o.surfaces.add(index=next_index + 1, radius=math.inf, thickness=fil["air_to_image_mm"], material="air")
        o.surfaces.add(index=next_index + 2, radius=math.inf, thickness=0.0)
    else:
        o.surfaces.add(index=next_index, radius=math.inf, thickness=0.0)
    o.set_aperture(aperture_type="EPD", value=epd)
    o.wavelengths.add(value=wavelength, is_primary=True)
    if fields:
        o.fields.set_type("angle")
        for f in fields:
            o.fields.add(y=f * fov / 2)
    return o, base


def set_wavelength(o, wl):
    while o.wavelengths.num_wavelengths:
        o.wavelengths.remove(0)
    o.wavelengths.add(value=wl, is_primary=True)


def sag(radius, k, A, r):
    c = 0.0 if radius in (None, float("inf"), float("-inf")) else 1.0 / radius
    q = 1 - (1 + k) * (c * r) ** 2
    if q < 0:
        return float("nan")
    return c * r * r / (1 + math.sqrt(q)) + sum(a * r ** (4 + 2 * j) for j, a in enumerate(A))


def solve_radius_for_sag(radius, k, A, target, rmax=8.0):
    rs = np.linspace(0.05, rmax, 5000)
    vals = np.array([sag(radius, k, A, r) for r in rs])
    for i in range(len(rs) - 1):
        if not (np.isfinite(vals[i]) and np.isfinite(vals[i + 1])):
            continue
        if (vals[i] - target) * (vals[i + 1] - target) <= 0:
            lo, hi = rs[i], rs[i + 1]
            for _ in range(80):
                mid = 0.5 * (lo + hi)
                fm = sag(radius, k, A, mid) - target
                if (sag(radius, k, A, lo) - target) * fm <= 0:
                    hi = mid
                else:
                    lo = mid
            return 0.5 * (lo + hi)
    return None


def paraxial_efl_nd(surfaces):
    A, B, C, D = 1.0, 0.0, 0.0, 1.0
    n = 1.0
    for r in surfaces:
        n2 = 1.0 if r["surface"] % 2 == 0 else r["nd"]
        c = 0.0 if r["radius_mm"] in (float("inf"), float("-inf")) else 1.0 / r["radius_mm"]
        p = (n2 - n) * c
        C = C - p * A
        D = D - p * B
        t = r["thickness_mm"] / n2
        A = A + t * C
        B = B + t * D
        n = n2
    return -1.0 / C


def live_envelope(o, field, num_rays=48, wavelength=0.58756):
    """Max radial ray height at each refracting surface over rays live at image."""
    o.trace(0.0, field, wavelength, num_rays)
    img = o.surfaces.num_surfaces - 1
    x = np.asarray(o.surfaces.x[img]).ravel()
    y = np.asarray(o.surfaces.y[img]).ravel()
    inten = np.asarray(o.surfaces.intensity[img]).ravel()
    live = np.isfinite(x) & np.isfinite(y) & (inten > 0)
    env = []
    for idx in range(2, 16):  # stop-offset model: 2=S1 ... 15=S14
        xx = np.asarray(o.surfaces.x[idx]).ravel()
        yy = np.asarray(o.surfaces.y[idx]).ravel()
        rr = np.sqrt(xx * xx + yy * yy)
        good = live & np.isfinite(rr)
        env.append(float(rr[good].max()) if good.any() else float("nan"))
    return env, int(live.sum()), int(len(x))


def scaled_surfaces(raw, s):
    asp = raw["asphere"]
    rows = []
    for r in raw["surface_data"][:14]:
        i = f"S{r['surface']}"
        rows.append({
            "surface": r["surface"],
            "radius_mm": r["radius_mm"] * s if r["radius_mm"] not in (float("inf"), float("-inf")) else r["radius_mm"],
            "thickness_mm": r["thickness_mm"] * s,
            "nd": r.get("nd"), "vd": r.get("vd"), "k": r["k"],
            "A": [asp[i][f"A{o}"] / s ** (o - 1) for o in ORDERS],
        })
    return rows


def assemble_ir(raw, surfaces, epd, semis, description):
    out = {
        "schema_version": 1,
        "name": f"7P patent seed · {raw['source']['publication']} Emb{raw['stated']['embodiment']} adapted",
        "source": {
            "kind": "patent-example",
            "url": raw["source"]["url"],
            "pdf_url": raw["source"]["pdf_url"],
            "publication": raw["source"]["publication"],
            "embodiment": "2",
            "description": description,
        },
        "epd_mm": epd,
        "fov_deg": TARGET["fov_deg"],
        "image_height_mm": TARGET["image_height_mm"],
        "stop_surface": 1,
        "surfaces": [],
    }
    for k, r in enumerate(surfaces):
        i = r["surface"]
        mat = {"nd": r["nd"], "vd": r["vd"]} if i % 2 == 1 else "AIR"
        out["surfaces"].append({
            "id": f"S{i}",
            "curvature": (1.0 / r["radius_mm"]) if r["radius_mm"] not in (float("inf"), float("-inf")) else 0.0,
            "conic": r["k"],
            "asphere": [float(x) for x in r["A"]],
            "thickness_mm": r["thickness_mm"],
            "semi_diameter_mm": float(semis[k]),
            "material_after": mat,
        })
    return out


def cap_semis_by_geometry(surfaces, semis):
    """Reduce a shared clear semi-diameter if an adjacent-pair edge gap closes."""
    semis = list(semis)
    for i in range(len(surfaces) - 1):
        a, b = surfaces[i], surfaces[i + 1]
        rmax = min(semis[i], semis[i + 1])
        if rmax <= 0:
            continue
        gap = a["thickness_mm"] + sag(b["radius_mm"], b["k"], b["A"], rmax) - sag(a["radius_mm"], a["k"], a["A"], rmax)
        if gap > 0:
            continue
        rs = np.linspace(0.05 * rmax, rmax, 4000)
        gaps = np.array([
            a["thickness_mm"] + sag(b["radius_mm"], b["k"], b["A"], r) - sag(a["radius_mm"], a["k"], a["A"], r)
            for r in rs
        ])
        neg = np.where(gaps <= 0)[0]
        if len(neg):
            rlim = rs[neg[0]] * 0.995
            semis[i] = min(semis[i], rlim)
            semis[i + 1] = min(semis[i + 1], rlim)
    return semis


def main():
    raw = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf8")) if len(sys.argv) > 1 else load_raw()
    be.set_backend("numpy")
    rows = raw_rows(raw)
    stated = raw["stated"]
    epd_patent = stated["f_mm"] / stated["fno"]
    fov_patent = 2 * stated["hfov_deg"]
    stop_offset = -raw["stop"]["table_thickness_mm"]

    # 1) verify the raw prescription (stop offset + filter, printed EPD)
    o_raw, _ = build_optiland(rows, epd_patent, [50.0] * 14, stop_offset=stop_offset,
                              include_filter=raw["filter"], fov=fov_patent)
    first = {}
    for wl in (0.58756, 0.555, 0.55, 0.486, 0.656):
        set_wavelength(o_raw, wl)
        first[f"{wl}"] = {"efl_mm": float(o_raw.paraxial.f2()), "fno": float(o_raw.paraxial.FNO())}
        print(f"raw wl={wl}: EFL={first[f'{wl}']['efl_mm']:.6f} FNO={first[f'{wl}']['fno']:.6f}")
    set_wavelength(o_raw, 0.58756)

    # 2) patent effective-radius anchors from SAG51 / SAG72
    asp = raw["asphere"]
    raw_semis_env = None
    anchors = {}
    anchors_cfg = raw.get("anchors", {
        "SAG51": {"surface": 9, "sag_mm": -0.26},
        "SAG72": {"surface": 14, "sag_mm": -1.42},
    })
    sag_surfaces = []
    for key in ("SAG51", "SAG72"):
        s = int(anchors_cfg[key]["surface"])
        sag_surfaces.append((f"S{s}", s, float(anchors_cfg[key]["sag_mm"])))
    for label, s, target in sag_surfaces:
        r = rows[s - 1]
        rr = solve_radius_for_sag(r["radius_mm"], r["k"], r["A"], target)
        anchors[label] = rr
        print(f"SAG anchor {label}: effective radius = {rr:.6f} mm")

    # 3) live 0.9-field envelope of the faithful model (robust intersection/aiming)
    install_robust_distance(o_raw)
    o_raw.ray_tracer.set_aiming("robust")
    env, nlive, ntot = live_envelope(o_raw, 0.9)
    print(f"0.9-field live envelope: live {nlive}/{ntot}")
    print("  env:", [round(x, 4) for x in env])
    raw_semis_env = [1.02 * x for x in env]
    raw_semis_env[8] = anchors["S9"]   # S9
    raw_semis_env[13] = anchors["S14"] # S14
    raw_semis = [round(float(x), 4) for x in raw_semis_env]
    print("raw semis:", raw_semis)

    # 4) scale to target EFL (engine paraxial nd)
    raw_efl_nd = paraxial_efl_nd(rows)
    s = TARGET["efl_mm"] / raw_efl_nd
    print(f"raw engine-paraxial nd EFL = {raw_efl_nd:.6f}; scale s = {s:.9f}")
    surfaces = scaled_surfaces(raw, s)

    # fold the IR-cut filter into the last thickness (air-equivalent)
    filt = raw["filter"]
    air_equiv_extra = filt["thickness_mm"] / filt["nd"] + filt["air_to_image_mm"]
    surfaces[-1]["thickness_mm"] += air_equiv_extra * s
    epd = TARGET["efl_mm"] / TARGET["f_number"]
    semis = [float(x * s) for x in raw_semis]
    semis_before_cap = list(semis)
    semis = cap_semis_by_geometry(surfaces, semis)
    capped = [i + 1 for i, (a, b) in enumerate(zip(semis_before_cap, semis)) if abs(a - b) > 1e-9]
    if capped:
        print("geometry-capped surfaces (1-based):", capped)

    pub = raw["source"]["publication"]
    st = raw["stated"]
    emb = st["embodiment"]
    notes = " ".join(raw.get("transcription_notes", [])[:2])
    desc_placeholder = (
        f"{pub} Embodiment {emb} ({raw['source'].get('assignee', '')}; stated f={st['f_mm']} mm @587.56 nm, "
        f"Fno={st['fno']}, HFOV={st['hfov_deg']} deg, TTL={st['ttl_mm']} mm, ImgH={st['imgh_mm']} mm, "
        "7 plastic lenses + IR-cut filter). "
        f"Transcription corrections: {notes} "
        f"Uniformly scaled by {s:.6f} so d-line paraxial EFL=5.52 mm. EPD=5.52/1.85=2.9838 mm "
        f"(target F/1.85). The patent's front stop ({stop_offset:.4f} mm before S1; {stop_offset * s:.4f} mm after scaling) "
        "is approximated at S1 because the v0.1 IR only supports stop_surface=1. "
        "IR-cut filter (0.110 mm, nd 1.52) folded into air-equivalent back focus. "
        "Clear semi-diameters: S9 and S14 from the patent SAG conditions; other surfaces "
        "from the 0.9-field live-ray envelope of the faithful stop-offset model +2%; adjacent-pair "
        "edge-gap-limited surfaces are capped. "
        "Not a production qualification."
    )
    ir = assemble_ir(raw, surfaces, epd, semis, desc_placeholder)
    g = geometry(ir)
    print("geometry valid:", g["valid"], "min gap:", round(g["min_gap_mm"], 5), "ttl:", round(g["ttl_mm"], 5))
    print("gaps:", [(x["after"], round(x["min_mm"], 4)) for x in g["gaps"]])
    if not g["valid"]:
        raise SystemExit("geometry invalid; adjust clear apertures")
    validate(ir)
    par = ParaxialBackend().analyze(ir, {}, "first_order")
    print("engine paraxial:", json.dumps(par))
    stem = f"{raw['source']['publication'].lower()}-emb{emb}-adapted"
    path = OUT / f"{stem}.json"
    path.write_text(json.dumps(ir, indent=2, ensure_ascii=False), encoding="utf8")
    meta = {
        "scale": s,
        "raw_engine_paraxial_efl_nd": raw_efl_nd,
        "raw_first_order": first,
        "anchors_effective_radius_raw_mm": anchors,
        "raw_semis": raw_semis,
        "semis_scaled": semis,
        "epd_mm": epd,
        "epd_patent_raw_mm": epd_patent,
        "epd_scaled_patent_mm": epd_patent * s,
        "geometry": g,
        "paraxial": par,
        "raw_0p9_env": env,
        "raw_0p9_live": [nlive, ntot],
        "ttl_folded_raw_mm": sum(r["thickness_mm"] for r in rows) - rows[-1]["thickness_mm"] + (rows[-1]["thickness_mm"] + air_equiv_extra),
    }
    (OUT / f"{stem}.meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf8"
    )
    print("wrote", path)


if __name__ == "__main__":
    main()
