"""Standalone bounded seed optimizer for the 7P problem.

Algorithm: trust-region least squares (scipy.optimize.least_squares, finite
differences) on a residual vector derived ONLY from the fixed target
(examples/7p-target.json) plus geometry/ray-validity constraints.  No file in
engine/, examples/ or ui/ is touched.

The ray evaluator in opt_core.py replaces Optiland's paraxial ray aimer with a
direct stop-surface aimer, checks clear semi-diameters explicitly, and reports
strict (all sampled rays trace-valid and inside clear apertures) and tolerant
(valid subset, with coverage) metrics separately.

Variable parameterization
-------------------------
Every optimizer coordinate z is normalized: raw = raw0 + z*scale, where scale
is chosen from the seed (curvature: 30% of |c| or 0.02 mm^-1, thickness:
25% of thickness or 0.05 mm, conic: 1, asphere A(2k): 0.05 mm of sag at the
clear semi-diameter for A4-A10, 0.02 mm for A12-A30).  Bounds are on z.
A4..A30 are raw even-asphere coefficients in the IR; z=0 leaves the seed
unchanged.  This keeps finite differences and the trust region well-scaled.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import pathlib
import sys
import time
import traceback

import numpy as np
from scipy.optimize import least_squares

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "engine"))

import opt_core as C  # noqa: E402
from model import validate, geometry  # noqa: E402

TARGET = C.load_target()
ASP_KEYS = [f"A{4 + 2 * j}" for j in range(14)]


def _clamp(x, lo, hi):
    return max(lo, min(hi, x))


def build_variables(lens, varset):
    """Return list of variable dicts with raw initial value and normalization."""
    n = len(lens["surfaces"])
    vs = []

    def curv(i, zbound=2.0):
        s = lens["surfaces"][i]
        c0 = s["curvature"]
        scale = max(0.02, 0.30 * abs(c0))
        vs.append({"surface": i + 1, "parameter": "curvature", "raw0": c0, "scale": scale,
                   "zmin": -zbound, "zmax": zbound})

    def thick(i, zbound=1.5):
        s = lens["surfaces"][i]
        t0 = s["thickness_mm"]
        scale = max(0.05, 0.25 * t0)
        vs.append({"surface": i + 1, "parameter": "thickness_mm", "raw0": t0, "scale": scale,
                   "zmin": -zbound, "zmax": zbound})

    def conic(i, zbound=2.5):
        s = lens["surfaces"][i]
        k0 = s["conic"]
        vs.append({"surface": i + 1, "parameter": "conic", "raw0": k0, "scale": 1.0,
                   "zmin": -zbound, "zmax": zbound})

    def asp(i, j, zbound=3.0):
        s = lens["surfaces"][i]
        key = ASP_KEYS[j]
        r = s["semi_diameter_mm"]
        raw0 = float(s["asphere"][j]) if j < len(s["asphere"]) else 0.0
        sag_span = 0.05 if j <= 3 else 0.02
        scale = sag_span / (r ** (4 + 2 * j))
        vs.append({"surface": i + 1, "parameter": key, "raw0": raw0, "scale": scale,
                   "zmin": -zbound, "zmax": zbound})

    if varset == "curv":
        for i in range(n):
            curv(i)
    elif varset == "curv2":
        for i in range(n):
            curv(i, zbound=1.0)
    elif varset == "thick":
        for i in range(n):
            thick(i)
    elif varset == "conic":
        for i in range(n):
            conic(i)
    elif varset == "curv_conic":
        for i in range(n):
            curv(i)
            conic(i)
    elif varset == "curv_thick":
        for i in range(n):
            curv(i)
            thick(i)
    elif varset == "curv_a4":
        for i in range(n):
            curv(i)
            asp(i, 0)
    elif varset == "a4":
        for i in range(n):
            asp(i, 0)
    elif varset == "a46":
        for i in range(n):
            asp(i, 0)
            asp(i, 1)
    elif varset == "curv_a46":
        # Keep the plugin's 40-variable spirit: 14 curv + 7x(A4,A6) on the
        # strongest-power half of the system.
        for i in range(n):
            curv(i)
        for i in range(0, n, 2):
            asp(i, 0)
            asp(i, 1)
    elif varset == "curv_a4_a6_sel":
        for i in range(n):
            curv(i)
        for i in range(0, 7):
            asp(i, 0)
            asp(i, 1)
    elif varset == "asphere16":
        # A4..A16 on 5 surfaces = 35 variables
        for i in [0, 1, 6, 7, 13]:
            for j in range(7):
                asp(i, j)
    elif varset == "a468_sel":
        # A4/A6/A8 on the five surfaces that gave the best on-axis MTF
        # improvement in the earlier EP experiments (15 variables).
        for i in [0, 1, 6, 7, 13]:
            for j in range(3):
                asp(i, j, zbound=1.5)
    elif varset == "asphere_high":
        # A18..A30 on 4 surfaces = 28 variables
        for i in [0, 1, 6, 13]:
            for j in range(7, 14):
                asp(i, j)
    elif varset == "curv_asphere16":
        # 14 curv + A4..A10 on 3 surfaces (21) = 35 variables
        for i in range(n):
            curv(i)
        for i in [0, 6, 13]:
            for j in range(4):
                asp(i, j)
    elif varset == "deep_curv_thick_asphere":
        # 14 curvature + 4 selected thicknesses + A4/A6/A8 on 5 surfaces.
        for i in range(n):
            curv(i)
        for i in [3, 7, 11, 13]:
            thick(i)
        for i in [0, 1, 6, 7, 13]:
            for j in range(3):
                asp(i, j, zbound=1.5)
    elif varset == "deep_curv_thick_conic":
        # 14 curvature + 4 thicknesses + 4 conics + A6 on 2 surfaces.
        for i in range(n):
            curv(i)
        for i in [3, 7, 11, 13]:
            thick(i)
        for i in [1, 7, 11, 13]:
            conic(i)
        for i in [1, 11]:
            asp(i, 1, zbound=1.5)
    else:
        raise ValueError("unknown varset " + varset)
    return vs


def z_to_raw(lens, variables, z):
    new = copy.deepcopy(lens)
    for v, zi in zip(variables, z):
        raw = v["raw0"] + float(zi) * v["scale"]
        s = new["surfaces"][v["surface"] - 1]
        key = v["parameter"]
        if key.startswith("A"):
            j = (int(key[1:]) - 4) // 2
            arr = (list(s["asphere"]) + [0.0] * 14)[:14]
            arr[j] = raw
            s["asphere"] = arr
        else:
            s[key] = raw
    return new


def build_residual_function(lens0, variables, mode, spot_fields, mtf_fields, mtf_grid,
                            weights, run_state, log_every=True, wavelength=0.588,
                            onaxis_weight=1.0):
    """Return residual(x) and cached evaluator; residual is target-only + constraints."""
    target = TARGET
    t_efl, t_fno = target["efl_mm"], target["f_number"]
    t_ttl, t_ih = target["ttl_mm"], target["image_height_mm"]
    freq = 125.0 / target["pixel_pitch_um"]
    mtf_targets = {float(t["field"]): float(t["minimum"]) for t in target["mtf"]}

    names = ["efl", "fno", "ttl", "focus", "ih", "geo"]
    if mode == "spot":
        for f in spot_fields:
            names += [f"spot[{f}]", f"cov[{f}]", f"apx[{f}]"]
    else:
        for f in mtf_fields:
            names += [f"mtf_sag[{f}]", f"mtf_tan[{f}]", f"mtf_cov[{f}]", f"mtf_apx[{f}]"]
    n_res = len(names)
    cache = {}
    evals = {"n": 0, "invalid": 0, "t0": time.perf_counter(), "best": None, "best_merit": None,
             "history": [], "best_history": []}

    def residuals(z):
        z = np.asarray(z, dtype=float)
        key = z.tobytes()
        if key in cache:
            return cache[key]
        evals["n"] += 1
        lens = z_to_raw(lens0, variables, z)
        res = np.full(n_res, 10.0, dtype=float)
        metrics = None
        try:
            validate(lens)
            g = geometry(lens)
            o = C.build_optic(lens, wavelengths=(wavelength,), fields=(0.0, 0.3, 0.5, 0.7, 1.0))
            fo = C.first_order(lens, o)
            ih = C.image_height_real(o, lens, wavelength)
            spot = C.spot_metrics(o, lens, spot_fields, 5, wavelength) if mode == "spot" else []
            mtf = C.mtf_metrics(o, lens, mtf_fields, mtf_grid, freq, wavelength) if mode == "mtf" else []
            k = 0
            res[k] = (fo["efl_mm"] - t_efl) / weights["efl"]; k += 1
            res[k] = (fo["f_number"] - t_fno) / weights["fno"]; k += 1
            res[k] = max(0.0, fo["ttl_mm"] - t_ttl) / weights["ttl"]; k += 1
            res[k] = fo["paraxial_focus_offset_mm"] / weights["focus"]; k += 1
            res[k] = ((ih["image_height_real_mm"] - t_ih) / weights["ih"]
                      if ih.get("image_height_real_mm") is not None else 50.0); k += 1
            res[k] = max(0.0, 0.02 - g["min_gap_mm"]) / weights["geo"] if g["valid"] else 100.0; k += 1
            for s in spot:
                if s.get("rms_um") is None:
                    res[k] = 100.0
                    res[k + 1] = 10.0
                    res[k + 2] = 10.0
                else:
                    res[k] = s["rms_um"] / weights["spot"]
                    res[k + 1] = max(0.0, 1.0 - s.get("coverage", 0.0)) / weights["coverage"]
                    # Cap the excess so a single wild ray (e.g. radius 300 mm on a
                    # nearly-failed evaluation) cannot dominate the whole merit.
                    # Aperture failure is additionally represented by coverage.
                    excess = min(max(0.0, s.get("max_relative_excess") or 0.0), 0.5)
                    ap_frac = max(0.0, 1.0 - s.get("coverage_clear", 0.0))
                    res[k + 2] = (excess + ap_frac) / weights["aperture"]
                k += 3
            for m in mtf:
                tf = float(m["field"])
                tmin = mtf_targets.get(tf)
                if m.get("sagittal") is None or m.get("tangential") is None:
                    res[k] = 100.0; res[k + 1] = 100.0
                    res[k + 2] = 10.0; res[k + 3] = 10.0
                else:
                    if tmin is None:
                        res[k] = 0.0; res[k + 1] = 0.0
                    else:
                        fw = onaxis_weight if tf == 0.0 else 1.0
                        res[k] = fw * max(0.0, tmin - m["sagittal"]) / weights["mtf"]
                        res[k + 1] = fw * max(0.0, tmin - m["tangential"]) / weights["mtf"]
                    res[k + 2] = max(0.0, 1.0 - m.get("coverage", 0.0)) / weights["coverage"]
                    res[k + 3] = 0.0
                k += 4
            metrics = {"lens": lens, "first_order": fo, "image_height": ih, "spot": spot,
                       "mtf": mtf, "geometry": {k2: g[k2] for k2 in ("ttl_mm", "min_gap_mm", "valid")}}
        except Exception as exc:
            evals["invalid"] += 1
            res[:] = 50.0
            res[0] = 100.0
            metrics = {"error": f"{type(exc).__name__}: {exc}", "lens": lens}
        merit = float(np.sum(res * res))
        res.setflags(write=False)
        cache[key] = res
        if evals["best_merit"] is None or merit < evals["best_merit"]:
            evals["best_merit"] = merit
            evals["best"] = (z.copy(), res.copy(), metrics)
            evals["best_history"].append({
                "eval": evals["n"], "merit": merit, "z": z.copy(),
                "lens": copy.deepcopy(metrics.get("lens", lens)) if metrics else lens,
            })
        evals["history"].append({"eval": evals["n"], "merit": merit, "best_merit": evals["best_merit"]})
        if log_every and (evals["n"] <= 3 or evals["n"] % 10 == 0):
            best = evals["best_merit"]
            print(f"eval {evals['n']:4d} merit {merit:12.4f} best {best:12.4f} "
                  f"invalid {evals['invalid']} elapsed {time.perf_counter()-evals['t0']:.1f}s", flush=True)
        return res

    return residuals, evals, names


def full_metrics(lens, with_mtf=True, mtf_grid=32, wavelength=0.588):
    return C.evaluate(lens, with_mtf=with_mtf, mtf_grid=mtf_grid, wavelength=wavelength)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", default="7p-seed")
    ap.add_argument("--varset", default="curv")
    ap.add_argument("--mode", choices=["spot", "mtf"], default="spot")
    ap.add_argument("--spot-fields", default="0,0.3,0.5,0.7,0.8,1")
    ap.add_argument("--mtf-fields", default="0,0.3,0.5,0.8")
    ap.add_argument("--mtf-grid", type=int, default=16)
    ap.add_argument("--max-nfev", type=int, default=150)
    ap.add_argument("--name", default=None)
    ap.add_argument("--outdir", default=str(HERE / "candidates"))
    ap.add_argument("--logdir", default=str(HERE / "logs"))
    ap.add_argument("--print-verbose", action="store_true")
    ap.add_argument("--no-save-intermediate", action="store_true")
    ap.add_argument("--robust-asphere", action="store_true",
                    help="use vectorized robust even-asphere intersection fallback")
    ap.add_argument("--wavelength", default="0.588",
                    help="primary optimization wavelength in micrometres; final report always covers 0.55 and 0.588")
    ap.add_argument("--onaxis-weight", type=float, default=1.0,
                    help="extra multiplier on field-0 MTF residuals in MTF mode")
    args = ap.parse_args()

    if args.robust_asphere:
        C.DEFAULT_ROBUST_ASPHERE = True
    wl = float(args.wavelength)

    seed = C.load_seed(args.seed)
    seed_label = args.seed if args.seed in C.SEED_PATHS else pathlib.Path(args.seed).stem
    name = args.name or f"{seed_label}-{args.varset}-{args.mode}"
    spot_fields = tuple(float(x) for x in args.spot_fields.split(","))
    mtf_fields = tuple(float(x) for x in args.mtf_fields.split(","))
    variables = build_variables(seed, args.varset)
    ndim = len(variables)
    weights = {"efl": 0.02, "fno": 0.015, "ttl": 0.01, "focus": 0.02, "ih": 0.10,
               "geo": 0.003, "spot": 10.0, "coverage": 0.05, "aperture": 0.10, "mtf": 0.03}
    if args.mode == "mtf":
        # MTF residuals are otherwise tiny (<=0.2) compared with first-order
        # residuals; use a tighter scale for the target MTF gaps.
        weights["mtf"] = 0.02
    z0 = np.zeros(ndim)
    zmin = np.array([v["zmin"] for v in variables])
    zmax = np.array([v["zmax"] for v in variables])
    residuals, evals, res_names = build_residual_function(
        seed, variables, args.mode, spot_fields, mtf_fields, args.mtf_grid, weights, None,
        wavelength=wl, onaxis_weight=args.onaxis_weight)
    print(f"variableset {args.varset}: {ndim} variables; mode {args.mode}; "
          f"wavelength {wl} um; spot fields {spot_fields}; mtf fields {mtf_fields}", flush=True)

    initial_res = residuals(z0)
    initial_merit = float(np.sum(initial_res ** 2))
    initial_metrics = evals["best"][2] if evals["best_merit"] == initial_merit else None
    print("initial merit", initial_merit, flush=True)

    # Track intermediate bests independently (least_squares has its own logging).
    best_snapshot = {"merit": initial_merit, "z": z0.copy(), "lens": seed, "metrics": initial_metrics}
    outdir = pathlib.Path(args.outdir)
    logdir = pathlib.Path(args.logdir)
    outdir.mkdir(parents=True, exist_ok=True)
    logdir.mkdir(parents=True, exist_ok=True)

    def track(z, res):
        pass

    t0 = time.perf_counter()
    result = None
    try:
        with np.errstate(all="ignore"):
            result = least_squares(
                residuals, z0, bounds=(zmin, zmax), method="trf",
                diff_step=1e-5, x_scale="jac", max_nfev=args.max_nfev,
                ftol=1e-9, xtol=1e-9, gtol=1e-9, tr_solver="exact",
                verbose=2 if args.print_verbose else 0,
            )
    except Exception:
        traceback.print_exc()
    elapsed = time.perf_counter() - t0
    print(f"done: nfev={evals['n']} invalid={evals['invalid']} elapsed={elapsed:.1f}s", flush=True)

    # Choose best candidate seen (least-squares result typically equals it).
    best_z, best_res, best_metrics = evals["best"]
    if result is not None:
        z_res = result.x
        res_res = residuals(z_res)
        if float(np.sum(res_res ** 2)) <= float(np.sum(best_res ** 2)):
            if np.allclose(z_res, best_z, rtol=0, atol=0):
                best_metrics = evals["best"][2]
            else:
                # Re-evaluate metadata for the result point; cache was filled
                # by the call above, so fetch the matching metrics.
                best_metrics = None
            best_z, best_res = z_res, res_res
    best_merit = float(np.sum(best_res ** 2))
    final_lens = z_to_raw(seed, variables, best_z)
    final_lens["name"] = f"7P optimizer candidate · {name}"
    final_lens.setdefault("source", {})
    final_lens["source"] = {
        "kind": "optimizer-candidate",
        "description": f"Standalone optimizer {name}; seed {seed_label}; varset {args.varset}; "
                       f"mode {args.mode}; merit {best_merit:.6g}; strict/tolerant metrics in report.",
        "seed": seed_label,
        "variableset": args.varset,
        "wavelength_optimized_um": wl,
        "wavelength_report_um": [0.55, 0.588],
        "optimizer": "scipy.optimize.least_squares(trf, finite-difference)",
        "seed_target_unchanged": True,
    }
    validate(final_lens)
    # Full final evaluation, including MTF on the engine grid (32) at both
    # wavelengths requested by the lead (550 nm demo primary and 588 nm d-line).
    final_eval = full_metrics(final_lens, with_mtf=True, mtf_grid=32, wavelength=wl)
    final_eval_055 = (final_eval if abs(wl - 0.55) < 1e-12
                      else full_metrics(final_lens, with_mtf=True, mtf_grid=32, wavelength=0.55))
    final_eval_0588 = (final_eval if abs(wl - 0.588) < 1e-12
                       else full_metrics(final_lens, with_mtf=True, mtf_grid=32, wavelength=0.588))
    initial_full = full_metrics(seed, with_mtf=True, mtf_grid=32, wavelength=wl)

    candidate_path = outdir / f"{name}.json"
    C.dump_lens(final_lens, candidate_path)
    # Save a few intermediate bests (equally spaced in evaluation count) so the
    # run is inspectable even if the final point is not the most interesting.
    best_hist = evals["best_history"]
    if best_hist and not args.no_save_intermediate:
        idxs = sorted(set([0, len(best_hist) // 4, len(best_hist) // 2,
                           3 * len(best_hist) // 4, len(best_hist) - 1]))
        for n, idx in enumerate(idxs):
            snap = best_hist[idx]
            lsnap = copy.deepcopy(snap["lens"])
            if not lsnap.get("name"):
                lsnap["name"] = name
            lsnap["name"] = f"{name} · intermediate {snap['eval']} (merit {snap['merit']:.4g})"
            lsnap.setdefault("source", {})["intermediate_eval"] = snap["eval"]
            try:
                validate(lsnap)
                C.dump_lens(lsnap, outdir / f"{name}.stage{n}.json")
            except Exception:
                pass
    eval_path = outdir / f"{name}.eval.json"
    C.dump_lens(final_eval, eval_path) if False else eval_path.write_text(
        json.dumps(final_eval, indent=2, ensure_ascii=False), encoding="utf8")

    log = {
        "name": name, "seed": seed_label, "seed_path": str(C.SEED_PATHS.get(args.seed, args.seed)),
        "varset": args.varset, "mode": args.mode, "n_variables": ndim,
        "wavelength_optimized": wl,
        "onaxis_weight": args.onaxis_weight,
        "spot_fields": spot_fields, "mtf_fields": mtf_fields, "mtf_grid": args.mtf_grid,
        "max_nfev": args.max_nfev, "max_nfev_effective": args.max_nfev, "weights": weights,
        "residual_names": res_names,
        "variables": variables,
        "initial_merit": initial_merit, "best_merit": best_merit,
        "initial_eval": initial_full, "final_eval": final_eval,
        "final_eval_055": final_eval_055, "final_eval_0588": final_eval_0588,
        "scipy": None if result is None else {
            "status": int(result.status), "message": str(result.message),
            "nfev": int(result.nfev), "njev": None if result.jac is None else None,
            "fun_norm_sq": float(np.sum(result.fun ** 2)),
            "optimality": float(getattr(result, "optimality", float("nan"))),
            "x": result.x.tolist(), "success": bool(result.success),
        },
        "evaluations": evals["n"], "invalid": evals["invalid"],
        "robust_asphere": bool(args.robust_asphere),
        "elapsed_s": elapsed,
        "best_z": best_z.tolist(),
        "candidate_path": str(candidate_path),
        "history_summary": evals["history"][:: max(1, len(evals["history"]) // 200)][:400],
        "note": "No claim of reaching the target; strict and tolerant metrics are reported separately.",
    }
    log_path = logdir / f"{name}.log.json"
    log_path.write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf8")
    print("candidate", candidate_path)
    print("log", log_path)
    print("initial/final merit", initial_merit, best_merit)
    print("wavelength optimized", wl)
    print("final first_order", final_eval["first_order"])
    print("final spots", [(s["field"], s["rms_um"], s["strict"], round(s.get("coverage", 0), 3))
                           for s in final_eval["spot"]])
    print("final mtf", [(m["field"], m.get("sagittal"), m.get("tangential"), m.get("strict"))
                        for m in final_eval["mtf"]])


if __name__ == "__main__":
    main()
