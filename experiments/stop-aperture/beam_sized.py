"""Size clear semi-diameters to the actual live-beam envelope at 0/0.3/0.5/0.8F.

Start from the geometry-margin-aware maximal set (practical_apertures.json),
trace the live rays (with the robust fallback) and shrink each clear semi to
1.02x the maximum radius reached by live rays over those fields, never below
the practical set's value (so the live set is preserved).  Then verify geometry
and measure fill with/without fallback.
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

WL = 0.5876
FIELDS = (0.0, 0.3, 0.5, 0.8)


def live_envelope(lens, grid=41):
    o, info = lab_ir.build_ir(lens)
    _install_robust_distance(o)
    o.ray_tracer.set_aiming("robust")
    px, py = lab.uniform_disc(grid)
    img = o.surfaces.num_surfaces - 1
    env = {j: 0.0 for j in range(1, 15)}
    per_field = {}
    for f in FIELDS:
        o.trace_generic(0.0, f, px, py, WL)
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


def measure(lens, grid=31):
    out = {}
    for fb in (False, True):
        o, info = lab_ir.build_ir(lens)
        if fb:
            _install_robust_distance(o)
        o.ray_tracer.set_aiming("robust")
        rows = {}
        for f in FIELDS:
            m = lab.trace_metrics(o, f, WL, n_rays=5, grid=grid)
            a = m.get("area", {})
            h = m.get("hex", {})
            rows[str(f)] = {"area_live": a.get("live_area_fraction"), "live": a.get("live"),
                            "n": a.get("n"), "rms_um": a.get("live_rms_um"),
                            "na_eff": a.get("na_effective"), "hex_live": h.get("live"),
                            "hex_finite": h.get("finite")}
        out["fallback" if fb else "engine"] = rows
    return out


def main():
    import optiland.backend as be
    be.set_backend("numpy")
    practical = json.loads((HERE / "practical_apertures.json").read_text(encoding="utf8"))
    opt2 = lab_ir.load_candidate("ep4148478b1-emb2-opt2.json")
    anchor = lab_ir.load_candidate("ep4148478b1-emb2-anchor.json")
    out = {}
    for name, lens in (("opt2", opt2), ("anchor", anchor)):
        key = name + ".json"
        # practical_apertures.json keys are file names
        fname = "ep4148478b1-emb2-opt2.json" if name == "opt2" else "ep4148478b1-emb2-anchor.json"
        prac = {int(k): float(v) for k, v in practical[fname]["semis"].items()}
        base = copy.deepcopy(lens)
        for j, s in prac.items():
            base["surfaces"][j - 1]["semi_diameter_mm"] = s
        env, pf = live_envelope(base, grid=41)
        semis = {}
        for j in range(1, 15):
            semis[j] = min(prac[j], max(env[j] * 1.02, 0.05))
        # keep front clear aperture at least the EPD radius
        semis[1] = max(semis[1], lab.EPD_TARGET / 2 * 1.001)
        cand = copy.deepcopy(base)
        for j, s in semis.items():
            cand["surfaces"][j - 1]["semi_diameter_mm"] = float(s)
        ok = True
        try:
            validate(cand)
            g = geometry(cand)
        except Exception as exc:  # noqa: BLE001
            ok = False
            g = {"valid": False, "min_gap_mm": None, "error": str(exc)}
        print(f"\n=== {name}: live envelope (grid 41) {pf} ===")
        print(" env:", {j: round(v, 3) for j, v in env.items()})
        print(" practical:", {j: round(v, 3) for j, v in prac.items()})
        print(" beam-sized:", {j: round(v, 3) for j, v in semis.items()})
        print(" geometry:", g.get("valid"), g.get("min_gap_mm"), g.get("error", ""))
        if ok and g.get("valid") and g.get("min_gap_mm", 0) >= 0:
            res = measure(cand)
            for mode, rows in res.items():
                for f, r in rows.items():
                    print(f" {mode} f={f}: fill={r['area_live']} live={r['live']}/{r['n']} rms={r['rms_um']}")
            out[name] = {"semis": semis, "envelope": env, "per_field_live": pf,
                         "geometry": {"valid": g["valid"], "min_gap_mm": g["min_gap_mm"]},
                         "metrics": res}
    (HERE / "beam_sized.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
    print("\nwrote beam_sized.json")


if __name__ == "__main__":
    main()
