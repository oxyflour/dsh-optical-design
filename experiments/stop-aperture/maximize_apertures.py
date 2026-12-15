"""Greedily enlarge clear semi-diameters subject to the engine's validate() and
geometry() constraints (real asphere sag + no surface intersection), then
measure 0.8F/0.3F/0.5F live pupil with and without the robust-intersection
fallback.

This answers: how much of the 0.8F beam can physically be covered once the
asphere-domain and edge-thickness/geometry guards are enforced?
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


def feasible(lens):
    try:
        validate(lens)
        return geometry(lens)["valid"]
    except Exception:  # noqa: BLE001
        return False


def enlarge(lens, cap=6.5, passes=3):
    lens = copy.deepcopy(lens)
    dom = {j + 1: lab_ir.domain_radius_ir(s) for j, s in enumerate(lens["surfaces"])}
    hi = {j: (min(dom[j], cap) if dom[j] != float("inf") else cap) for j in range(1, 15)}
    # current semis
    cur = {j: lens["surfaces"][j - 1]["semi_diameter_mm"] for j in range(1, 15)}
    # order: prioritize surfaces that appear to limit 0.8F (L1, L2f, L3f, L4f,
    # L6f, L6b, L7f, L7b), then the rest
    order = [1, 3, 5, 4, 2, 7, 8, 11, 12, 13, 14, 6, 9, 10]
    log = []
    for p in range(passes):
        changed = False
        for j in order:
            target = lens["surfaces"][j - 1]["semi_diameter_mm"] = cur[j]
            lo, high = cur[j], max(cur[j], hi[j])
            if high <= lo + 1e-9:
                continue
            # binary search largest feasible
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
                log.append({"surface": j, "from": cur[j], "to": best})
                cur[j] = best
                changed = True
            else:
                lens["surfaces"][j - 1]["semi_diameter_mm"] = cur[j]
        if not changed:
            break
    g = geometry(lens)
    return lens, cur, g, log


def measure(lens, fallback, fields=(0.0, 0.3, 0.5, 0.8), grid=21):
    out = {}
    for fb in fallback:
        o, info = lab_ir.build_ir(lens)
        if fb:
            _install_robust_distance(o)
        o.ray_tracer.set_aiming("robust")
        rows = {}
        for f in fields:
            m = lab.trace_metrics(o, f, 0.5876, n_rays=5, grid=grid)
            a = m.get("area", {})
            h = m.get("hex", {})
            rows[str(f)] = {"area_live": a.get("live_area_fraction"),
                            "live": a.get("live"), "n": a.get("n"),
                            "rms_um": a.get("live_rms_um"),
                            "na_eff": a.get("na_effective"),
                            "hex_live": h.get("live"), "hex_finite": h.get("finite"),
                            "strict": m.get("strict_full_pupil")}
        out["fallback" if fb else "engine"] = rows
    return out


def main():
    import optiland.backend as be
    be.set_backend("numpy")
    out = {}
    for name in ("ep4148478b1-emb2-anchor.json", "ep4148478b1-emb2-opt2.json"):
        lens = lab_ir.load_candidate(name)
        anchor_semis = {j + 1: s["semi_diameter_mm"] for j, s in enumerate(lens["surfaces"])}
        lens2, cur, g, log = enlarge(lens)
        print(f"\n===== {name} =====")
        print(" anchor semis:", {j: round(v, 4) for j, v in anchor_semis.items()})
        print(" enlarged    :", {j: round(v, 4) for j, v in cur.items()})
        print(" geometry valid:", g["valid"], "min_gap:", round(g["min_gap_mm"], 5))
        print(" log:", [(x["surface"], round(x["to"], 4)) for x in log])
        res = measure(lens2, (False, True))
        for mode, rows in res.items():
            print(f" {mode}:")
            for f, r in rows.items():
                print(f"   f={f}: fill={r['area_live']} live={r['live']}/{r['n']} rms={r['rms_um']} "
                      f"hex_live={r['hex_live']}/{r['hex_finite']} strict={r['strict']}")
        out[name] = {"anchor_semis": anchor_semis, "enlarged_semis": cur,
                     "geometry": {"valid": g["valid"], "min_gap_mm": g["min_gap_mm"]},
                     "log": log, "metrics": res}
    (HERE / "maximized_apertures.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
    print("\nwrote maximized_apertures.json")


if __name__ == "__main__":
    main()
