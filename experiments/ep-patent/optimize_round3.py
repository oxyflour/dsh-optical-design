"""Round-3 bounded optimization for Emb2 anchor/opt2.

Objective (all evaluated on the engine-compatible 7P IR):
  * axis MTF at 0.55 um and 0.588 um, 125 lp/mm (32 rays, SampledMTF);
  * live-ray/valid-pupil metrics at normalized fields 0.3/0.5/0.8 at 0.55 um
    (5-ring hexapolar, robust ray aiming; finite & intensity>0);
  * no off-axis SampledMTF is used.  A 0.588 um floor protects the d-line.
Variables: curvatures S3/S7/S11/S13, thicknesses S4/S8/S12/S14 (image gap),
conics S2/S8/S12/S14, A6 on S2/S12.  Curvature/thickness moves are followed by
a uniform renormalization to EFL=5.52 mm at 0.588 um; the EPD and F/# are kept
at the target.  Geometry (<0.02 mm gap), TTL<=7.0 and S1 clear semi>=EPD/2 are
hard constraints.  Budget is 120 candidate evaluations per start.
"""
import copy
import json
import math
import os
import pathlib
import sys
import time

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent.parent / "engine"))
import ir_lab  # noqa: E402
from model import validate, geometry  # noqa: E402

TARGET_EFL = 5.52
TARGET_EPD = TARGET_EFL / 1.85
NORM_WL = 0.588
LIVE_WL = 0.55
FREQ = 125.0
FIELDS = [0.3, 0.5, 0.8]
BUDGET = int(os.environ.get("ROUND3_BUDGET", "120"))

VAR_TEMPLATE = [
    {"surface": 3, "parameter": "curvature", "rel": 0.15, "min_abs": 0.005},
    {"surface": 7, "parameter": "curvature", "rel": 0.15, "min_abs": 0.005},
    {"surface": 11, "parameter": "curvature", "rel": 0.15, "min_abs": 0.005},
    {"surface": 13, "parameter": "curvature", "rel": 0.15, "min_abs": 0.005},
    {"surface": 4, "parameter": "thickness_mm", "rel": 0.10, "min_abs": 0.01},
    {"surface": 8, "parameter": "thickness_mm", "rel": 0.10, "min_abs": 0.01},
    {"surface": 12, "parameter": "thickness_mm", "rel": 0.10, "min_abs": 0.01},
    {"surface": 14, "parameter": "thickness_mm", "rel": 0.10, "min_abs": 0.01},
    {"surface": 2, "parameter": "conic", "rel": 0.10, "min_abs": 0.05},
    {"surface": 8, "parameter": "conic", "rel": 0.10, "min_abs": 0.05},
    {"surface": 12, "parameter": "conic", "rel": 0.10, "min_abs": 0.05},
    {"surface": 14, "parameter": "conic", "rel": 0.10, "min_abs": 0.05},
    {"surface": 2, "parameter": "A6", "rel": 0.40, "min_abs": 1e-4},
    {"surface": 12, "parameter": "A6", "rel": 0.40, "min_abs": 1e-4},
]


def get_param(surf, key):
    if key in ("curvature", "thickness_mm", "conic"):
        return surf[key]
    idx = (int(key[1:]) - 4) // 2
    return surf["asphere"][idx]


def set_param(surf, key, value):
    if key in ("curvature", "thickness_mm", "conic"):
        surf[key] = value
    else:
        idx = (int(key[1:]) - 4) // 2
        surf["asphere"][idx] = value


def scale_lens(lens, q):
    l = copy.deepcopy(lens)
    for s in l["surfaces"]:
        s["curvature"] = s["curvature"] / q
        s["thickness_mm"] = s["thickness_mm"] * q
        s["semi_diameter_mm"] = s["semi_diameter_mm"] * q
        for i in range(len(s["asphere"])):
            n = 4 + 2 * i
            s["asphere"][i] = s["asphere"][i] / q ** (n - 1)
    l["epd_mm"] = TARGET_EPD
    return l


def paraxial_efl(lens, wavelength=NORM_WL):
    o = ir_lab.lens_to_optic(lens, wavelength)
    return float(o.paraxial.f2())


def normalize(lens):
    efl = paraxial_efl(lens, NORM_WL)
    if not math.isfinite(efl) or efl <= 0:
        return None
    q = TARGET_EFL / efl
    return scale_lens(lens, q), q, efl


def axis_mtf(lens, wavelength, num_rays=32):
    from optiland.mtf import SampledMTF
    o = ir_lab.lens_to_optic(lens, wavelength)
    o.set_ray_aiming("robust")
    m = SampledMTF(o, field=(0.0, 0.0), wavelength="primary", num_rays=num_rays)
    vals = m.calculate_mtf([(FREQ, 0.0), (0.0, FREQ)])
    return float(np.asarray(vals[0])), float(np.asarray(vals[1]))


def live_metrics(lens, field, wavelength, num_rays=5):
    o = ir_lab.lens_to_optic(lens, wavelength)
    o.set_ray_aiming("robust")
    o.trace(0.0, field, wavelength, num_rays, "hexapolar")
    im = len(lens["surfaces"]) + 1
    x = np.asarray(o.surfaces.x[im, :], dtype=float).ravel()
    y = np.asarray(o.surfaces.y[im, :], dtype=float).ravel()
    it = np.asarray(o.surfaces.intensity[im, :], dtype=float).ravel()
    finite = np.isfinite(x) & np.isfinite(y)
    live = finite & (it > 0)
    out = {"total": int(x.size), "finite": int(finite.sum()), "live": int(live.sum()),
           "live_fraction": float(live.sum() / x.size)}
    if live.any():
        xv, yv = x[live], y[live]
        out["rms_um"] = float(1000 * np.sqrt(((xv - xv.mean()) ** 2 + (yv - yv.mean()) ** 2).mean()))
        out["centroid_y_mm"] = float(yv.mean())
    return out


def evaluate(lens, floor588):
    norm = normalize(lens)
    if norm is None:
        return None
    l, q, efl_raw = norm
    try:
        validate(l)
        g = geometry(l)
    except Exception:
        return None
    if not g["valid"] or g["min_gap_mm"] < 0.02:
        return None
    ttl = sum(s["thickness_mm"] for s in l["surfaces"])
    if ttl > 7.0:
        return None
    if l["surfaces"][0]["semi_diameter_mm"] < TARGET_EPD / 2 - 1e-9:
        return None
    try:
        mtf55_s, mtf55_t = axis_mtf(l, 0.55, 32)
        mtf588_s, mtf588_t = axis_mtf(l, 0.588, 32)
        live = {f"{f}": live_metrics(l, f, LIVE_WL, 5) for f in FIELDS}
    except Exception:
        return None
    if not (math.isfinite(mtf55_s) and math.isfinite(mtf588_s)):
        return None
    for f in FIELDS:
        if "rms_um" not in live[f"{f}"]:
            return None
    mtf55 = min(mtf55_s, mtf55_t)
    mtf588 = min(mtf588_s, mtf588_t)
    r03, r05, r08 = (live["0.3"]["rms_um"], live["0.5"]["rms_um"], live["0.8"]["rms_um"])
    c03, c05, c08 = (live["0.3"]["live_fraction"], live["0.5"]["live_fraction"],
                     live["0.8"]["live_fraction"])
    axis_pen = 2.0 * (max(0.0, 0.83 - mtf55) / 0.01) ** 2
    axis_pen += 3.0 * (max(0.0, floor588 - mtf588) / 0.01) ** 2
    score = axis_pen - 0.20 * mtf55
    score += 0.02 * (r03 ** 2 + r05 ** 2 + 0.5 * r08 ** 2)
    score += 0.15 * ((1 - c03) ** 2 + (1 - c05) ** 2 + 0.5 * (1 - c08) ** 2)
    metrics = {
        "score": score, "mtf_axis_0.55": mtf55, "mtf_axis_0.588": mtf588,
        "axis_0.55_raw": {"s": mtf55_s, "t": mtf55_t},
        "axis_0.588_raw": {"s": mtf588_s, "t": mtf588_t},
        "live": live, "efl_mm": float(paraxial_efl(l, 0.588)),
        "f_number": float(paraxial_efl(l, 0.588)) / TARGET_EPD,
        "ttl_mm": ttl, "min_gap_mm": g["min_gap_mm"],
        "normalization_q": q, "efl_before_normalize_mm": efl_raw,
    }
    return {"lens": l, "metrics": metrics}


def main():
    starts = sys.argv[1:] or ["anchor", "opt2"]
    aggregate = []
    for start in starts:
        path = ROOT / "candidates" / f"ep4148478b1-emb2-{start}.json"
        lens0 = json.loads(path.read_text(encoding="utf8"))
        norm0 = normalize(lens0)
        if norm0 is None:
            print("normalization failed for", start)
            continue
        lens0, q0, efl0 = norm0
        specs = []
        for v in VAR_TEMPLATE:
            surf = lens0["surfaces"][v["surface"] - 1]
            cur = get_param(surf, v["parameter"])
            rng = max(v["rel"] * abs(cur), v["min_abs"])
            specs.append({**v, "initial": cur, "min": cur - rng, "max": cur + rng})
        # Determine the d-line floor from the starting candidate's metrics.
        base_eval = evaluate(lens0, -1e9)
        if base_eval is None:
            print("base evaluation failed for", start)
            continue
        floor588 = base_eval["metrics"]["mtf_axis_0.588"]
        best = lens0
        best_eval = evaluate(lens0, floor588)
        if best_eval is None:
            print("base evaluation with floor failed for", start)
            continue
        best_m = best_eval["metrics"]
        best_score = best_m["score"]
        history = [{"evaluation": 1, "start": start, "best_score": best_score,
                    "metrics": best_m, "normalization_q": q0, "efl_before": efl0}]
        evals = 1
        scale = 0.20
        t0 = time.time()
        while evals < BUDGET and scale > 1e-3:
            improved = False
            for v in specs:
                for direction in (-1, 1):
                    if evals >= BUDGET:
                        break
                    surf = best["surfaces"][v["surface"] - 1]
                    cur = get_param(surf, v["parameter"])
                    value = max(v["min"], min(v["max"], cur + direction * scale * (v["max"] - v["min"])))
                    if abs(value - cur) < 1e-15:
                        continue
                    evals += 1
                    cand = copy.deepcopy(best)
                    set_param(cand["surfaces"][v["surface"] - 1], v["parameter"], value)
                    res = evaluate(cand, floor588)
                    rec = {"evaluation": evals, "surface": v["surface"],
                           "parameter": v["parameter"], "from": cur, "to": value,
                           "accepted": False}
                    if res is not None:
                        m = res["metrics"]
                        # Enforce the variable envelope after uniform normalization.
                        in_bounds = True
                        for w in specs:
                            val = get_param(res["lens"]["surfaces"][w["surface"] - 1], w["parameter"])
                            if val < w["min"] - 1e-9 or val > w["max"] + 1e-9:
                                in_bounds = False
                                break
                        rec["metrics"] = m
                        rec["in_bounds"] = in_bounds
                        if in_bounds and m["score"] < best_score - 1e-9:
                            best = res["lens"]
                            best_eval = res
                            best_m = m
                            best_score = m["score"]
                            rec["accepted"] = True
                            improved = True
                    history.append(rec)
                if evals >= BUDGET:
                    break
            if not improved:
                scale *= 0.5
        elapsed = time.time() - t0
        # Final descriptive metadata.
        best = copy.deepcopy(best)
        best["name"] = f"7P EP4148478B1 Emb2 round3 ({start} start)"
        best["tag"] = f"search-ep-emb2-round3-{start}"
        desc = best.get("source", {}).get("description", "")
        desc += (" Round-3 bounded optimization (seed candidate): variables "
                 "[S3/S7/S11/S13 curvature, S4/S8/S12/S14 thickness, S2/S8/S12/S14 conic, "
                 "A6 S2/S12]; budget 120; uniform EFL renormalization to 5.52 mm at 0.588 um; "
                 "objective 0.55 um axis MTF + live-ray/valid-pupil metrics at 0.3/0.5/0.8 "
                 "(5-ring, robust aiming; no off-axis SampledMTF). This is NOT a strict "
                 "full-field/MTF pass; heavy vignetting at 0.8 remains; seed candidate only.")
        best["source"] = {**best.get("source", {}), "description": desc}
        outpath = ROOT / "candidates" / f"ep4148478b1-emb2-round3-{start}.json"
        outpath.write_text(json.dumps(best, indent=2, ensure_ascii=False), encoding="utf8")
        result = {"start": start, "source": path.name, "output": outpath.name,
                  "budget": BUDGET, "evaluations": evals,
                  "algorithm": "bounded coordinate search with uniform EFL renormalization",
                  "variables": specs, "floor_mtf588": floor588,
                  "initial_metrics": base_eval["metrics"], "best_metrics": best_m,
                  "elapsed_s": elapsed,
                  "accepted_moves": [h for h in history if h.get("accepted")],
                  "history": history,
                  "weights": {"axis55_penalty": 2.0, "axis588_floor_penalty": 3.0,
                              "axis55_reward": 0.20, "live_rms": 0.02,
                              "live_coverage": 0.15},
                  "note": "Heuristic merit; no claim of convergence or strict qualification."}
        (ROOT / f"optimization_round3_{start}.json").write_text(
            json.dumps(result, indent=2), encoding="utf8")
        aggregate.append(result)
        print(json.dumps({"start": start, "evaluations": evals,
                          "initial_mtf55": base_eval["metrics"]["mtf_axis_0.55"],
                          "initial_mtf588": base_eval["metrics"]["mtf_axis_0.588"],
                          "best_mtf55": best_m["mtf_axis_0.55"],
                          "best_mtf588": best_m["mtf_axis_0.588"],
                          "initial_rms": [base_eval["metrics"]["live"][f"{f}"]["rms_um"] for f in FIELDS],
                          "best_rms": [best_m["live"][f"{f}"]["rms_um"] for f in FIELDS],
                          "accepted": len(result["accepted_moves"])}, ensure_ascii=False))
    (ROOT / "optimization_round3.json").write_text(
        json.dumps(aggregate, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
