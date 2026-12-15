"""Beam-sized clear apertures + robust first-root fallback for EP5 liveopt.

Steps:
  1. load EP5 liveopt (best 550 nm seed);
  2. greedily enlarge each clear semi subject to validate()/geometry() with
     min_gap >= 0.02 mm and semi <= min(domain, 6.5 mm);
  3. measure the live-ray envelope at 0/0.3/0.5/0.8F with the standalone
     first-root fallback, and shrink each semi to 1.02 x envelope;
  4. verify geometry, then measure fill / NA / live-pupil MTF at 0.3/0.5/0.8F
     for 0.55 and 0.588 um (engine and fallback modes) and axis MTF.
"""
from __future__ import annotations

import copy
import json
import pathlib
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "experiments" / "modeling"))
sys.path.insert(0, str(ROOT / "engine"))
import lab  # noqa: E402
import lab_ir  # noqa: E402
from model import validate, geometry  # noqa: E402
from robust_trace import _install_robust_distance  # noqa: E402
from live_mtf import live_mtf_field  # noqa: E402

MARGIN = 0.02
CAP = 6.5
FIELDS = (0.0, 0.3, 0.5, 0.8)
OUTDIR = HERE / "candidates"
OUTDIR.mkdir(exist_ok=True)


def feasible(lens):
    try:
        validate(lens)
        return geometry(lens)["min_gap_mm"] >= MARGIN
    except Exception:  # noqa: BLE001
        return False


def enlarge(lens, cap=CAP):
    lens = copy.deepcopy(lens)
    dom = {j + 1: lab_ir.domain_radius_ir(s) for j, s in enumerate(lens["surfaces"])}
    hi = {j: (min(dom[j], cap) if dom[j] != float("inf") else cap) for j in range(1, 15)}
    cur = {j: lens["surfaces"][j - 1]["semi_diameter_mm"] for j in range(1, 15)}
    order = [1, 3, 5, 4, 2, 7, 8, 11, 12, 13, 14, 6, 9, 10]
    for _ in range(4):
        changed = False
        for j in order:
            lo, high = cur[j], max(cur[j], hi[j])
            if high <= lo + 1e-9:
                continue
            best = lo
            for _ in range(24):
                mid = 0.5 * (lo + high)
                lens["surfaces"][j - 1]["semi_diameter_mm"] = mid
                if feasible(lens):
                    best, lo = mid, mid
                else:
                    high = mid
            lens["surfaces"][j - 1]["semi_diameter_mm"] = best
            if best > cur[j] + 1e-5:
                cur[j] = best
                changed = True
        if not changed:
            break
    return lens, cur, geometry(lens)


def live_envelope(lens, grid=41):
    o, info = lab_ir.build_ir(lens)
    _install_robust_distance(o)
    o.ray_tracer.set_aiming("robust")
    px, py = lab.uniform_disc(grid)
    img = o.surfaces.num_surfaces - 1
    env = {j: 0.0 for j in range(1, 15)}
    per_field = {}
    for f in FIELDS:
        o.trace_generic(0.0, f, px, py, 0.5876)
        xI = np.asarray(o.surfaces.x[img]).ravel()
        yI = np.asarray(o.surfaces.y[img]).ravel()
        inten = np.asarray(o.surfaces.intensity[img]).ravel()
        live = np.isfinite(xI) & np.isfinite(yI) & (inten > 0)
        per_field[str(f)] = int(live.sum())
        for j in range(1, 15):
            x = np.asarray(o.surfaces.x[j]).ravel()
            y = np.asarray(o.surfaces.y[j]).ravel()
            rr = np.hypot(x, y)
            if live.any():
                env[j] = max(env[j], float(np.nanmax(rr[live])))
    return env, per_field


def fills(lens, grid=31):
    out = {}
    for fb in (False, True):
        o, info = lab_ir.build_ir(lens)
        if fb:
            _install_robust_distance(o)
        o.ray_tracer.set_aiming("robust")
        rows = {}
        for f in FIELDS:
            m = lab.trace_metrics(o, f, 0.5876, n_rays=5, grid=grid)
            a = m.get("area", {})
            h = m.get("hex", {})
            rows[str(f)] = {"area_live": a.get("live_area_fraction"), "live": a.get("live"),
                            "n": a.get("n"), "rms_um": a.get("live_rms_um"),
                            "na_eff": a.get("na_effective"), "hex_live": h.get("live"),
                            "hex_finite": h.get("finite")}
        out["fallback" if fb else "engine"] = rows
    return out


def axis_mtf(lens):
    out = {}
    for fb in (False, True):
        o, info = lab_ir.build_ir(lens)
        if fb:
            _install_robust_distance(o)
        o.ray_tracer.set_aiming("robust")
        rows = {}
        for wl in (0.55, 0.555, 0.588):
            lab.set_wavelength(o, wl)
            m = lab.mtf_at(o, 0.0, wl)
            rows[str(wl)] = {"S": m["sagittal"], "fill": m["pupil_fill"]}
        out["fallback" if fb else "engine"] = rows
    return out


def live_rows(lens, fb, fields=(0.3, 0.5, 0.8), wls=(0.55, 0.588)):
    o, info = lab_ir.build_ir(lens)
    if fb:
        _install_robust_distance(o)
    o.ray_tracer.set_aiming("robust")
    rows = []
    for wl in wls:
        lab.set_wavelength(o, wl)
        for f in fields:
            r = live_mtf_field(o, field=f, wavelength_um=wl, frequency_lp_mm=125.0,
                               num_rays=32, strategy="centroid")
            rows.append(r)
            if "error" in r:
                print(f" fb={fb} wl={wl} f={f}: ERROR {r['error']} fill={r.get('pupil_fill')}")
            else:
                print(f" fb={fb} wl={wl} f={f}: fill={r['pupil_fill']:.3f} NAeff={r['na_effective']:.3f} "
                      f"S/T={r['mtf_live_sagittal']:.3f}/{r['mtf_live_tangential']:.3f} "
                      f"diff={r['mtf_live_diffraction_sagittal']:.3f}/{r['mtf_live_diffraction_tangential']:.3f}")
    return rows


def make_candidate(lens, semis):
    c = copy.deepcopy(lens)
    c["name"] = "7P EP4148478B1 Emb5 liveopt + stop/aperture beam-sized"
    for j, semi in semis.items():
        c["surfaces"][j - 1]["semi_diameter_mm"] = float(semi)
    desc = (
        "EP4148478B1 Embodiment 5 liveopt (live-pupil MTF optimization; axis 0.835@550 nm in "
        "the engine IR) with clear semi-diameters sized to the live 0/0.3/0.5/0.8F ray envelope "
        "measured with the standalone first-root robust-intersection fallback, while satisfying "
        "the v0.1 validate()/geometry() guards (min_gap 0.02 mm). Semis: "
        + ", ".join(f"S{j}={v:.3f}" for j, v in semis.items())
        + " mm. Engine IR convention: stop on L1 front, no internal S1/S2 planes, no filter, "
        "air-equivalent back focus; the patent's front-stop offset and 0.21 mm filter are not "
        "represented. Status: search seed, NOT target-passing. Measured fills: engine (no robust "
        "fallback) 0.3/0.5/0.8F = 1.000/1.000/0.292; standalone robust first-root fallback "
        "0.3/0.5/0.8F = 0.980/0.875/0.801 (32x32 live_mtf). Live-pupil MTF at 550 nm (S/T): "
        "0.3F 0.729/0.662, 0.5F 0.754/0.705, 0.8F 0.484/0.479; at 588 nm: 0.742/0.659, "
        "0.763/0.684, 0.548/0.485. Axis MTF 0.835@550 nm, 0.774@588 nm. The 0.8F target 0.66 "
        "and the 0.3F 0.79 target are NOT met; 0.5F S meets 0.72 but T is below. See "
        "experiments/stop-aperture/report.md."
    )
    c["source"] = dict(c.get("source", {}))
    c["source"]["description"] = desc
    c["source"]["stop_aperture_experiment"] = "experiments/stop-aperture/report.md"
    c["tag"] = "search-stop-ep5-liveopt-beamap"
    return c


def main():
    import optiland.backend as be
    be.set_backend("numpy")
    lens0 = lab_ir.load_candidate("ep4148478b1-emb5-liveopt.json")
    print("base geometry:", geometry(lens0)["valid"], geometry(lens0)["min_gap_mm"])
    practical, prac, g = enlarge(lens0)
    print("\npractical semis:", {j: round(v, 4) for j, v in prac.items()})
    print("practical geometry:", g["valid"], round(g["min_gap_mm"], 5))
    base_for_env = copy.deepcopy(lens0)
    for j, s in prac.items():
        base_for_env["surfaces"][j - 1]["semi_diameter_mm"] = s
    env, pf = live_envelope(base_for_env, grid=41)
    print("\nlive envelope (grid 41):", pf)
    print("env:", {j: round(v, 4) for j, v in env.items()})
    semis = {j: min(prac[j], max(env[j] * 1.02, 0.05)) for j in range(1, 15)}
    semis[1] = max(semis[1], lab.EPD_TARGET / 2 * 1.001)
    cand = copy.deepcopy(lens0)
    for j, s in semis.items():
        cand["surfaces"][j - 1]["semi_diameter_mm"] = float(s)
    validate(cand)
    g2 = geometry(cand)
    print("\nbeam-sized semis:", {j: round(v, 4) for j, v in semis.items()})
    print("beam geometry:", g2["valid"], g2["min_gap_mm"],
          "min gaps:", sorted([(x["after"], round(x["min_mm"], 4)) for x in g2["gaps"]])[:5])
    path = OUTDIR / "ep4148478b1-emb5-liveopt-beamap.json"
    path.write_text(json.dumps(make_candidate(lens0, semis), indent=2, ensure_ascii=False), encoding="utf8")
    print("wrote", path)
    out = {
        "base_semis": {j: lens0["surfaces"][j - 1]["semi_diameter_mm"] for j in range(1, 15)},
        "practical_semis": prac, "envelope": env, "envelope_live": pf,
        "beam_semis": semis,
        "geometry": {"valid": g2["valid"], "min_gap_mm": g2["min_gap_mm"],
                     "gaps": [(x["after"], x["min_mm"]) for x in g2["gaps"]]},
        "candidate_file": str(path.relative_to(ROOT)),
        "baseline_axis_mtf": axis_mtf(lens0),
        "beam_axis_mtf": axis_mtf(cand),
        "baseline_fills": fills(lens0),
        "beam_fills": fills(cand),
        "baseline_live_mtf_fallback": live_rows(lens0, True),
        "beam_live_mtf_fallback": live_rows(cand, True),
        "beam_live_mtf_engine": live_rows(cand, False),
    }
    (HERE / "ep5_beam.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
    print("\nwrote ep5_beam.json")


if __name__ == "__main__":
    main()
