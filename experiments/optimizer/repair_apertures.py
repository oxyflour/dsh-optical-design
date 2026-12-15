"""Enlarge clear semi-diameters to cover the real ray footprint, and repair
air-gap geometry by adding only the necessary thickness (within TTL budget).

This is an explicit, auditable preprocessing step for seeds whose clear
semi-diameters were estimated from on-axis ray heights.  It does not change
curvatures, conics, aspheres or the target.  The output JSON is a new seed file
under experiments/optimizer/; examples/ seeds are never modified.
"""
from __future__ import annotations

import argparse
import copy
import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "engine"))

import opt_core as C  # noqa: E402
from model import validate, geometry  # noqa: E402


def footprints(lens, fields, distributions):
    o = C.build_optic(lens)
    n = len(lens["surfaces"])
    maxr = np.zeros(n)
    meta = {}
    for kind, num in distributions:
        for f in fields:
            dist = C._distribution(kind, num)
            tr = C.trace_field(o, f, dist, 0.588, lens)
            if "error" in tr:
                meta[f"{kind}{num}@{f}"] = tr["error"]
                continue
            xs, ys = tr["x"], tr["y"]
            for si in range(n):
                finite = np.isfinite(xs[si]) & np.isfinite(ys[si])
                if finite.any():
                    r = np.sqrt(xs[si, finite] ** 2 + ys[si, finite] ** 2)
                    maxr[si] = max(maxr[si], float(r.max()))
            meta[f"{kind}{num}@{f}"] = {
                "trace_valid_frac": tr["coverage_trace"],
                "clear_valid_frac": tr["coverage_clear"],
            }
    return maxr, meta


def repair(lens, fields, distributions, margin=1.02, geometry_margin=0.02, ttl_cap=7.0):
    new = copy.deepcopy(lens)
    maxr, meta = footprints(new, fields, distributions)
    n = len(new["surfaces"])
    for i, s in enumerate(new["surfaces"]):
        need = margin * maxr[i]
        s["semi_diameter_mm"] = float(max(s["semi_diameter_mm"], need))
    # S1 is the stop: clear aperture must at least cover EPD/2 (validate does this
    # already). Keep its existing semi-diameter.
    fixes = []
    for _ in range(30):
        validate(new)
        g = geometry(new)
        bad = [gap for gap in g["gaps"] if gap["min_mm"] < geometry_margin]
        if not bad:
            break
        for gap in bad:
            sid = gap["after"]
            idx = int(sid[1:]) - 1
            add = float(geometry_margin - gap["min_mm"] + 1e-4)
            new["surfaces"][idx]["thickness_mm"] += add
            fixes.append({"surface": sid, "thickness_added_mm": add,
                          "old_min_gap": float(gap["min_mm"])})
    validate(new)
    g = geometry(new)
    return new, {
        "maxr": maxr.tolist(), "footprints": meta, "geometry_fixes": fixes,
        "geometry": {k: g[k] for k in ("ttl_mm", "min_gap_mm", "valid")},
        "ttl_cap": ttl_cap, "within_ttl_cap": bool(g["ttl_mm"] <= ttl_cap + 1e-9),
    }


def repair_selective(lens, fields, distributions, margin=1.02, geometry_margin=0.02,
                     passes=12):
    """Aperture-only repair that never changes thicknesses.

    Desired semi-diameters come from the ray footprint.  Each semi-diameter is
    increased only as far as the sampled geometry still has min gap >=
    geometry_margin.  Any shortfall is reported and simply leaves some rays
    (physically) vignetted.  Because thicknesses, curvatures, conics and
    aspheres are untouched, first-order and focal properties are exactly those
    of the parent seed.
    """
    new = copy.deepcopy(lens)
    maxr, meta = footprints(new, fields, distributions)
    desired = [max(s["semi_diameter_mm"], margin * float(maxr[i]))
               for i, s in enumerate(new["surfaces"])]
    n = len(new["surfaces"])
    original = [s["semi_diameter_mm"] for s in new["surfaces"]]

    def feasible(trial):
        try:
            validate(trial)
            g = geometry(trial)
            return bool(g["valid"] and g["min_gap_mm"] >= geometry_margin), g
        except Exception:
            return False, None

    for _ in range(passes):
        changed = False
        for i in range(n):
            cur = new["surfaces"][i]["semi_diameter_mm"]
            target = max(cur, desired[i])
            if target <= cur + 1e-12:
                continue
            trial = copy.deepcopy(new)
            trial["surfaces"][i]["semi_diameter_mm"] = target
            ok, _ = feasible(trial)
            if ok:
                new = trial
                changed = True
                continue
            lo, hi = cur, target
            for _ in range(40):
                mid = 0.5 * (lo + hi)
                trial = copy.deepcopy(new)
                trial["surfaces"][i]["semi_diameter_mm"] = mid
                ok, _ = feasible(trial)
                if ok:
                    lo = mid
                else:
                    hi = mid
            if lo > cur + 1e-12:
                new["surfaces"][i]["semi_diameter_mm"] = lo
                changed = True
        if not changed:
            break
    validate(new)
    g = geometry(new)
    achieved = [s["semi_diameter_mm"] for s in new["surfaces"]]
    shortfall = [{"surface": f"S{i+1}", "seed_semi": original[i],
                  "desired_semi": desired[i], "achieved_semi": achieved[i],
                  "fraction_of_desired": (achieved[i] / desired[i]) if desired[i] else 1.0}
                 for i in range(n) if achieved[i] < desired[i] * (1 - 1e-6)]
    return new, {
        "maxr": maxr.tolist(), "footprints": meta, "desired_semi": desired,
        "achieved_semi": achieved, "shortfall": shortfall,
        "geometry": {k: g[k] for k in ("ttl_mm", "min_gap_mm", "valid")},
        "method": "aperture-only, feasibility-capped; no thickness or shape changes",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("seed")
    ap.add_argument("--out", required=True)
    ap.add_argument("--fields", default="0,0.3,0.5,0.7,0.8,0.9")
    ap.add_argument("--margin", type=float, default=1.02)
    ap.add_argument("--geometry-margin", type=float, default=0.02)
    args = ap.parse_args()
    seed = C.load_seed(args.seed)
    fields = tuple(float(x) for x in args.fields.split(","))
    new, info = repair(seed, fields, [("hexapolar", 5), ("uniform", 32)],
                       margin=args.margin, geometry_margin=args.geometry_margin)
    new["name"] = seed.get("name", "seed") + " · aperture-repaired"
    new.setdefault("source", {})
    new["source"] = {
        "kind": "aperture-repaired-seed",
        "description": "Clear semi-diameters enlarged to cover the sampled real-ray footprint "
                       "(hexapolar 5 + uniform 32, fields " + str(fields) + ") times margin "
                       + str(args.margin) + "; air-gap thickness increased only where needed "
                       "to keep sampled geometry gap >= " + str(args.geometry_margin) + " mm. "
                       "Curvatures, conics, aspheres and the target are unchanged.",
        "parent_seed": str(args.seed),
        "repair": info,
    }
    path = pathlib.Path(args.out)
    C.dump_lens(new, path)
    print("wrote", path)
    print("geometry", info["geometry"], "fixes", info["geometry_fixes"],
          "within_ttl_cap", info["within_ttl_cap"])
    print("maxr", [round(x, 3) for x in info["maxr"]])
    print("semis", [round(s["semi_diameter_mm"], 3) for s in new["surfaces"]])


if __name__ == "__main__":
    main()
