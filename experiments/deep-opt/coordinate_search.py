"""Coordinate search on the deep-opt 550 nm chief-ray objective.

The finite-difference least-squares runs with curvature/thickness variables
sometimes took a huge rejected trial step (see the deep-opt logs).  This script
keeps the same target-comparable residual but uses a bounded, small-step
coordinate search, so each accepted move is evaluated directly and the best
point is never lost.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "experiments" / "optimizer"))
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "experiments" / "modeling"))

import optimize_live_mtf as M  # noqa: E402
import optimize_seed as O  # noqa: E402
from model import validate, geometry  # noqa: E402

WEIGHTS = {"efl": 0.02, "fno": 0.015, "ttl": 0.01, "focus": 0.02, "ih": 0.10,
           "geo": 0.003, "mtf": 0.02, "fill": 0.015}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--varset", default="deep_curv_thick_conic")
    ap.add_argument("--mtf-grid", type=int, default=12)
    ap.add_argument("--axis-grid", type=int, default=16)
    ap.add_argument("--steps", default="0.10,0.03")
    ap.add_argument("--sweeps", type=int, default=4)
    ap.add_argument("--name", default="coordinate-search")
    args = ap.parse_args()
    seed = M.C.load_seed(args.seed)
    variables = O.build_variables(seed, args.varset)
    fields = (0.0, 0.3, 0.5, 0.8)
    residuals, evals, names = M.build_residual(
        seed, variables, fields, 0.55, args.mtf_grid, WEIGHTS, 20.0,
        log_every=False, axis_grid=args.axis_grid, axis_margin=0.002,
        strategy="chief_ray")
    bounds = np.array([[v["zmin"], v["zmax"]] for v in variables])

    def merit(z):
        r = residuals(z)
        return float(np.sum(r * r))

    z = np.zeros(len(variables))
    best = merit(z)
    print(f"coordinate search: {len(variables)} vars, seed merit {best:.6f}", flush=True)
    history = [{"eval": evals["n"], "merit": best, "accepted": False, "sweep": 0}]
    t0 = time.perf_counter()
    for sweep, step_s in enumerate(args.steps.split(",")):
        step = float(step_s)
        improved = False
        for j, v in enumerate(variables):
            for sign in (1.0, -1.0):
                z2 = z.copy()
                z2[j] = min(bounds[j, 1], max(bounds[j, 0], z2[j] + sign * step))
                if z2[j] == z[j]:
                    continue
                val = merit(z2)
                if val < best - 1e-8:
                    z, best = z2, val
                    improved = True
                    history.append({"eval": evals["n"], "merit": best, "accepted": True,
                                    "sweep": sweep, "variable": j, "sign": sign, "step": step})
                    print(f"  sweep {sweep} accept var {j} ({v['surface']}:{v['parameter']}) "
                          f"step {sign*step:+.2f} -> merit {best:.6f} (elapsed {time.perf_counter()-t0:.0f}s)",
                          flush=True)
                    break
        if not improved:
            print(f"  sweep {sweep} step {step}: no improvement", flush=True)
        if evals["n"] > 5000:
            print("evaluation cap reached", flush=True)
            break

    final = O.z_to_raw(seed, variables, z)
    final["name"] = f"7P coordinate-search candidate · {args.name}"
    final.setdefault("source", {})
    final["source"].update({
        "description": (
            f"Bounded coordinate search from {pathlib.Path(args.seed).stem}; varset {args.varset}; "
            f"550 nm; chief_ray; fields 0/0.3/0.5/0.8; robust aimer + robust even-asphere intersection; "
            f"clear apertures/EPD/stop unchanged. Best scalar target residual {best:.6f}. "
            "Research seed only; not target-qualified."),
        "varset": args.varset,
        "strategy": "chief_ray",
        "wavelength_optimized_um": 0.55,
        "optimizer": "bounded coordinate search",
    })
    validate(final)
    g = geometry(final)
    outdir = HERE / "candidates"
    logdir = HERE / "logs"
    outdir.mkdir(exist_ok=True)
    logdir.mkdir(exist_ok=True)
    cpath = outdir / f"{args.name}.json"
    cpath.write_text(json.dumps(final, indent=2, ensure_ascii=False), encoding="utf8")
    final_eval = {}
    for wl in (0.55, 0.588):
        final_eval[f"{wl}"] = M.eval_live_mtf(final, wl, fields, grid=32, strategy="chief_ray")
    log = {
        "seed": args.seed,
        "varset": args.varset,
        "n_variables": len(variables),
        "mtf_grid": args.mtf_grid,
        "axis_grid": args.axis_grid,
        "steps": args.steps,
        "sweeps": args.sweeps,
        "evals": evals["n"],
        "merit": best,
        "z": z.tolist(),
        "history": history,
        "geometry": {k: g[k] for k in ("ttl_mm", "min_gap_mm", "valid")},
        "final_live_mtf": final_eval,
        "elapsed_s": time.perf_counter() - t0,
    }
    lpath = logdir / f"{args.name}.log.json"
    lpath.write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf8")
    print("candidate", cpath, "best merit", best, flush=True)
    print("log", lpath, "evals", evals["n"], "elapsed", log["elapsed_s"], flush=True)
    for wl in ("0.55", "0.588"):
        print("MTF", wl, [(r.get("field"), round(r.get("mtf_live_sagittal", -1), 3)
                           if "mtf_live_sagittal" in r else None,
                           round(r.get("mtf_live_tangential", -1), 3)
                           if "mtf_live_tangential" in r else None,
                           round(r.get("pupil_fill", 0), 3)) for r in final_eval[wl]])
    print("wrote", cpath, lpath, flush=True)


if __name__ == "__main__":
    main()
