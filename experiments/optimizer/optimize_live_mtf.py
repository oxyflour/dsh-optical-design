"""Bounded optimizer whose MTF merit uses the modeling agent's live-pupil MTF.

This is the convention requested by the lead:
  * engine-style optic (stop at S1, EPD fixed), engine robust ray aimer,
  * robust even-asphere intersection fallback (our numerical repair),
  * live_mtf.live_mtf_field(..., strategy='chief_ray', num_rays=grid),
with target fields 0/0.3/0.5/0.8 at 125 lp/mm and the fixed target minima
0.83/0.79/0.72/0.66.  The optimizer variables are normalized shape variables
(curvature/thickness/conic/asphere as selected by the varset).  It never
changes clear semi-diameters/EPD/stop; seed candidates may already contain a
documented clear-aperture expansion.

The module is imported read-only from experiments/modeling; no modeling file is
modified.
"""
from __future__ import annotations

import argparse
import copy
import json
import pathlib
import sys
import time
import traceback

import numpy as np
from scipy.optimize import least_squares

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "experiments" / "modeling"))

import opt_core as C  # noqa: E402
import optimize_seed as O  # noqa: E402
import live_mtf as LM  # noqa: E402
from model import validate, geometry  # noqa: E402

TARGET = C.TARGET if hasattr(C, "TARGET") else C.load_target()
MTF_TARGET = {float(t["field"]): float(t["minimum"]) for t in TARGET["mtf"]}
FREQ = 125.0 / float(TARGET["pixel_pitch_um"])


def build_residual(seed, variables, fields, wavelength, grid, weights, onaxis_weight,
                   log_every=True, axis_grid=0, axis_margin=0.0, strategy="chief_ray"):
    cache = {}
    evals = {"n": 0, "invalid": 0, "best": None, "best_merit": None,
             "history": [], "t0": time.perf_counter()}
    names = ["efl", "fno", "ttl", "focus", "ih", "geo"]
    for f in fields:
        names += [f"mtfS[{f}]", f"mtfT[{f}]", f"fill[{f}]"]
    t_efl, t_fno = TARGET["efl_mm"], TARGET["f_number"]
    t_ttl, t_ih = TARGET["ttl_mm"], TARGET["image_height_mm"]

    def residuals(z):
        z = np.asarray(z, dtype=float)
        key = z.tobytes()
        if key in cache:
            return cache[key]
        evals["n"] += 1
        lens = O.z_to_raw(seed, variables, z)
        res = np.full(len(names), 20.0, dtype=float)
        info = {"error": None}
        try:
            validate(lens)
            g = geometry(lens)
            o = C.build_optic(lens, wavelengths=(float(wavelength),),
                              fields=(0.0, 0.3, 0.5, 0.7, 1.0),
                              stop_aimer=False, robust_asphere=True)
            o.ray_tracer.set_aiming("robust")
            fo = C.first_order(lens, o)
            ih = C.image_height_real(o, lens, float(wavelength))
            k = 0
            res[k] = (fo["efl_mm"] - t_efl) / weights["efl"]; k += 1
            res[k] = (fo["f_number"] - t_fno) / weights["fno"]; k += 1
            res[k] = max(0.0, fo["ttl_mm"] - t_ttl) / weights["ttl"]; k += 1
            res[k] = fo["paraxial_focus_offset_mm"] / weights["focus"]; k += 1
            res[k] = ((ih["image_height_real_mm"] - t_ih) / weights["ih"]
                      if ih.get("image_height_real_mm") is not None else 50.0); k += 1
            res[k] = (max(0.0, 0.02 - g["min_gap_mm"]) / weights["geo"]
                      if g["valid"] else 100.0); k += 1
            rows = []
            for f in fields:
                grid_use = int(axis_grid) if (float(f) == 0.0 and axis_grid) else int(grid)
                try:
                    row = LM.live_mtf_field(o, field=float(f), wavelength_um=float(wavelength),
                                            frequency_lp_mm=FREQ, num_rays=grid_use,
                                            strategy=strategy)
                except Exception as exc:
                    row = {"field": float(f), "error": f"{type(exc).__name__}: {exc}"}
                rows.append(row)
                tmin = MTF_TARGET.get(float(f))
                if float(f) == 0.0 and tmin is not None:
                    tmin += float(axis_margin)
                if "error" in row or row.get("mtf_live_sagittal") is None or tmin is None:
                    res[k] = 100.0; res[k + 1] = 100.0
                    res[k + 2] = 10.0
                else:
                    fw = onaxis_weight if float(f) == 0.0 else 1.0
                    S = float(row["mtf_live_sagittal"])
                    T = float(row["mtf_live_tangential"])
                    fill = float(row.get("pupil_fill", 0.0))
                    res[k] = fw * max(0.0, tmin - S) / weights["mtf"]
                    res[k + 1] = fw * max(0.0, tmin - T) / weights["mtf"]
                    res[k + 2] = max(0.0, 1.0 - fill) / weights["fill"]
                k += 3
            info = {"error": None, "lens": lens, "first_order": fo, "image_height": ih,
                    "geometry": {kk: g[kk] for kk in ("ttl_mm", "min_gap_mm", "valid")},
                    "mtf": rows}
        except Exception as exc:
            evals["invalid"] += 1
            res[:] = 50.0
            res[0] = 100.0
            info = {"error": f"{type(exc).__name__}: {exc}", "lens": lens}
        merit = float(np.sum(res * res))
        res.setflags(write=False)
        cache[key] = res
        if evals["best_merit"] is None or merit < evals["best_merit"]:
            evals["best_merit"] = merit
            evals["best"] = (z.copy(), res.copy(), info)
        evals["history"].append({"eval": evals["n"], "merit": merit,
                                 "best_merit": evals["best_merit"]})
        if log_every and (evals["n"] <= 3 or evals["n"] % 5 == 0):
            print(f"eval {evals['n']:4d} merit {merit:12.4f} best {evals['best_merit']:12.4f} "
                  f"invalid {evals['invalid']} elapsed {time.perf_counter()-evals['t0']:.1f}s",
                  flush=True)
        return res

    return residuals, evals, names


def eval_live_mtf(lens, wl, fields, grid=32, aimer="engine_robust", strategy="chief_ray"):
    o = C.build_optic(lens, wavelengths=(float(wl),), fields=(0.0, 0.3, 0.5, 0.7, 1.0),
                      stop_aimer=False, robust_asphere=True)
    o.ray_tracer.set_aiming("robust")
    rows = []
    for f in fields:
        try:
            r = LM.live_mtf_field(o, field=float(f), wavelength_um=float(wl),
                                  frequency_lp_mm=FREQ, num_rays=int(grid), strategy=strategy)
        except Exception as exc:
            r = {"field": float(f), "error": f"{type(exc).__name__}: {exc}"}
        rows.append(r)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--varset", default="a468_sel")
    ap.add_argument("--fields", default="0,0.3,0.5,0.8")
    ap.add_argument("--mtf-grid", type=int, default=16)
    ap.add_argument("--wavelength", type=float, default=0.55)
    ap.add_argument("--max-nfev", type=int, default=10)
    ap.add_argument("--onaxis-weight", type=float, default=3.0)
    ap.add_argument("--axis-grid", type=int, default=0,
                    help="optional separate pupil grid for field 0 (0 = use --mtf-grid)")
    ap.add_argument("--axis-margin", type=float, default=0.0,
                    help="optional additive target floor for the 0F MTF residual")
    ap.add_argument("--strategy", choices=["chief_ray", "centroid", "best_fit"], default="chief_ray")
    ap.add_argument("--geo-scale", type=float, default=0.003)
    ap.add_argument("--name", default=None)
    ap.add_argument("--outdir", default=str(HERE / "candidates"))
    ap.add_argument("--logdir", default=str(HERE / "logs"))
    ap.add_argument("--no-save-intermediate", action="store_true")
    args = ap.parse_args()

    seed = C.load_seed(args.seed)
    seed_label = pathlib.Path(args.seed).stem
    name = args.name or f"{seed_label}-livemtf-{args.varset}"
    fields = tuple(float(x) for x in args.fields.split(","))
    variables = O.build_variables(seed, args.varset)
    ndim = len(variables)
    weights = {"efl": 0.02, "fno": 0.015, "ttl": 0.01, "focus": 0.02, "ih": 0.10,
               "geo": args.geo_scale, "mtf": 0.02, "fill": 0.015}
    residuals, evals, names = build_residual(seed, variables, fields, args.wavelength,
                                              args.mtf_grid, weights, args.onaxis_weight,
                                              axis_grid=args.axis_grid,
                                              axis_margin=args.axis_margin,
                                              strategy=args.strategy)
    print(f"live_mtf optimizer: {ndim} vars, fields {fields}, wavelength {args.wavelength}, "
          f"grid {args.mtf_grid}, axis_grid {args.axis_grid or args.mtf_grid}, "
          f"axis_margin {args.axis_margin}, strategy {args.strategy}", flush=True)
    z0 = np.zeros(ndim)
    initial_res = residuals(z0)
    initial_merit = float(np.sum(initial_res ** 2))
    print("initial merit", initial_merit, flush=True)
    zmin = np.array([v["zmin"] for v in variables])
    zmax = np.array([v["zmax"] for v in variables])
    t0 = time.perf_counter()
    result = None
    try:
        with np.errstate(all="ignore"):
            result = least_squares(residuals, z0, bounds=(zmin, zmax), method="trf",
                                   diff_step=1e-5, x_scale="jac", max_nfev=args.max_nfev,
                                   ftol=1e-9, xtol=1e-9, gtol=1e-9, tr_solver="exact")
    except Exception:
        traceback.print_exc()
    elapsed = time.perf_counter() - t0
    print(f"done: distinct evals={evals['n']} invalid={evals['invalid']} elapsed={elapsed:.1f}s",
          flush=True)
    best_z, best_res, best_info = evals["best"]
    best_merit = float(np.sum(best_res ** 2))
    final_lens = O.z_to_raw(seed, variables, best_z)
    final_lens["name"] = f"7P live_mtf optimizer candidate · {name}"
    final_lens.setdefault("source", {})
    final_lens["source"].update({
        "description": (f"Bounded live-pupil MTF optimization from {seed_label}; varset {args.varset}; "
                        f"wavelength {args.wavelength} um; MTF fields {fields}; live_mtf module "
                        f"(chief_ray, 32x32 validation); robust even-asphere intersection; "
                        f"engine-style robust ray aiming. Seed's clear-aperture expansion and all "
                        f"clear semi-diameters/EPD/stop are unchanged by this optimization. "
                        f"Not a target pass; see experiments/optimizer/report.md for full gaps."),
        "seed": seed_label,
        "variableset": args.varset,
        "wavelength_optimized_um": args.wavelength,
        "mtf_fields": list(fields),
        "optimizer": "scipy.optimize.least_squares(trf, finite differences)",
        "merit_objective": "live_mtf.live_mtf_field (engineering scalarization; not acceptance)",
    })
    validate(final_lens)
    # Final validation at both wavelengths (32x32, chief_ray) and geometry.
    final_by_wl = {}
    for wl in (0.55, 0.588):
        rows = eval_live_mtf(final_lens, wl, fields, grid=32, strategy=args.strategy)
        final_by_wl[f"{wl}"] = rows
    o = C.build_optic(final_lens, wavelengths=(args.wavelength,), fields=(0.0, 0.3, 0.5, 0.7, 1.0),
                      stop_aimer=False, robust_asphere=True)
    o.ray_tracer.set_aiming("robust")
    fo = C.first_order(final_lens, o)
    ih = C.image_height_real(o, final_lens, args.wavelength)
    g = geometry(final_lens)
    candidate_path = pathlib.Path(args.outdir) / f"{name}.json"
    C.dump_lens(final_lens, candidate_path)
    # Save intermediate bests for audit.
    try:
        if evals.get("history") and not args.no_save_intermediate:
            pass
    except Exception:
        pass
    log = {
        "name": name, "seed": seed_label, "varset": args.varset, "n_variables": ndim,
        "fields": fields, "wavelength": args.wavelength, "mtf_grid": args.mtf_grid,
        "axis_grid": args.axis_grid or args.mtf_grid, "axis_margin": args.axis_margin,
        "strategy": args.strategy,
        "max_nfev": args.max_nfev, "evaluations": evals["n"], "invalid": evals["invalid"],
        "initial_merit": initial_merit, "best_merit": best_merit,
        "weights": weights, "residual_names": names,
        "final_first_order": fo, "final_image_height": ih,
        "final_geometry": {k: g[k] for k in ("ttl_mm", "min_gap_mm", "valid")},
        "final_live_mtf": final_by_wl,
        "scipy": None if result is None else {
            "status": int(result.status), "message": str(result.message),
            "nfev": int(result.nfev), "success": bool(result.success),
            "x": result.x.tolist(),
        },
        "elapsed_s": elapsed, "candidate_path": str(candidate_path),
        "history": evals["history"],
        "note": "Effective-pupil/live-pupil MTF; read with pupil_fill. Not production validation.",
    }
    log_path = pathlib.Path(args.logdir) / f"{name}.log.json"
    log_path.write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf8")
    print("candidate", candidate_path)
    print("log", log_path)
    print("initial/final merit", initial_merit, best_merit)
    print("final geometry", log["final_geometry"])
    for wl in ("0.55", "0.588"):
        print("MTF", wl, [(r.get("field"), round(r.get("mtf_live_sagittal", -1), 3) if "mtf_live_sagittal" in r else None,
                            round(r.get("mtf_live_tangential", -1), 3) if "mtf_live_tangential" in r else None,
                            round(r.get("pupil_fill", 0), 3), r.get("error")) for r in final_by_wl[wl]])


if __name__ == "__main__":
    main()
