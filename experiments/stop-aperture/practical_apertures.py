"""Geometry-margin-aware aperture enlargement (mechanical cap + min-gap margin).

Same greedy as maximize_apertures.py but requires engine geometry min_gap >=
MARGIN (default 0.02 mm) and caps semis at CAP (default 4.5 mm), then measures
0.8F/0.3F/0.5F live pupil with and without the robust-intersection fallback.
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

MARGIN = 0.02
CAP = 4.5


def feasible(lens):
    try:
        validate(lens)
        return geometry(lens)["min_gap_mm"] >= MARGIN
    except Exception:  # noqa: BLE001
        return False


def enlarge(lens):
    lens = copy.deepcopy(lens)
    dom = {j + 1: lab_ir.domain_radius_ir(s) for j, s in enumerate(lens["surfaces"])}
    hi = {j: (min(dom[j], CAP) if dom[j] != float("inf") else CAP) for j in range(1, 15)}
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


def measure(lens, fields=(0.0, 0.3, 0.5, 0.8), grid=21):
    out = {}
    for fb in (False, True):
        o, info = lab_ir.build_ir(lens)
        if fb:
            _install_robust_distance(o)
        o.ray_tracer.set_aiming("robust")
        rows = {}
        for f in fields:
            m = lab.trace_metrics(o, f, 0.5876, n_rays=5, grid=grid)
            a = m.get("area", {})
            h = m.get("hex", {})
            rows[str(f)] = {"area_live": a.get("live_area_fraction"), "live": a.get("live"),
                            "n": a.get("n"), "rms_um": a.get("live_rms_um"),
                            "na_eff": a.get("na_effective"), "hex_live": h.get("live"),
                            "hex_finite": h.get("finite"), "strict": m.get("strict_full_pupil")}
        out["fallback" if fb else "engine"] = rows
    return out


def main():
    import optiland.backend as be
    be.set_backend("numpy")
    out = {}
    for name in ("ep4148478b1-emb2-anchor.json", "ep4148478b1-emb2-opt2.json"):
        lens = lab_ir.load_candidate(name)
        l2, cur, g = enlarge(lens)
        print(f"\n=== {name} cap={CAP} margin={MARGIN} ===")
        print(" semis:", {j: round(v, 4) for j, v in cur.items()})
        print(" geometry valid:", g["valid"], "min_gap:", g["min_gap_mm"])
        res = measure(l2)
        for mode, rows in res.items():
            for f, r in rows.items():
                print(f" {mode} f={f}: fill={r['area_live']} live={r['live']}/{r['n']} rms={r['rms_um']}")
        out[name] = {"semis": cur, "geometry": {"valid": g["valid"], "min_gap_mm": g["min_gap_mm"]},
                     "metrics": res}
    (HERE / "practical_apertures.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
    print("\nwrote practical_apertures.json")


if __name__ == "__main__":
    main()
