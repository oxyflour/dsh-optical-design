"""Bounded shape-only optimization using the modeling team's live-pupil MTF.

Merit (all at 550 nm unless noted):
  * live-pupil MTF at normalized fields 0, 0.3, 0.5 (32x32 uniform pupil,
    chief-ray strategy, robust aiming), both sagittal and tangential, against
    the target minima 0.83 / 0.79 / 0.72;
  * a 588 nm axis-MTF floor at the starting value (no d-line regression);
  * 0.8F is NOT scored (needs the stop-aperture work).
Constraints: clear semi-diameters and EPD are held fixed (shape-only changes);
ontology is renormalized to EFL=5.52 mm at 0.588 by scaling optical surfaces
(curvatures, thicknesses, asphere terms) only; geometry >=0.02 mm; TTL<=7.0;
pupil fill at 0.3/0.5 must stay within 0.01 of the starting value.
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
WORKSPACE = ROOT.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "modeling"))
sys.path.insert(0, str(WORKSPACE / "engine"))
import ir_lab  # noqa: E402
import live_mtf  # noqa: E402
from model import validate, geometry  # noqa: E402
from optiland.materials.abbe import AbbeMaterial  # noqa: E402

TARGET_EFL = 5.52
TARGET_EPD = TARGET_EFL / 1.85
NORM_WL = 0.588
LIVE_WL = 0.55
FREQ = 125.0
SCORED_FIELDS = [0.0, 0.3, 0.5]
NOT_SCORED_FIELDS = [0.8]
TARGETS = {0.0: 0.83, 0.3: 0.79, 0.5: 0.72}
BUDGET = int(os.environ.get("LIVEOPT_BUDGET", "80"))
HARD_FLOOR = os.environ.get("LIVEOPT_HARD_FLOOR", "0") == "1"

VAR_TEMPLATE = [
    {"surface": 3, "parameter": "curvature", "rel": 0.20, "min_abs": 0.005},
    {"surface": 7, "parameter": "curvature", "rel": 0.20, "min_abs": 0.005},
    {"surface": 11, "parameter": "curvature", "rel": 0.20, "min_abs": 0.005},
    {"surface": 13, "parameter": "curvature", "rel": 0.20, "min_abs": 0.005},
    {"surface": 4, "parameter": "thickness_mm", "rel": 0.15, "min_abs": 0.01},
    {"surface": 8, "parameter": "thickness_mm", "rel": 0.15, "min_abs": 0.01},
    {"surface": 12, "parameter": "thickness_mm", "rel": 0.15, "min_abs": 0.01},
    {"surface": 14, "parameter": "thickness_mm", "rel": 0.15, "min_abs": 0.01},
    {"surface": 2, "parameter": "conic", "rel": 0.15, "min_abs": 0.05},
    {"surface": 8, "parameter": "conic", "rel": 0.15, "min_abs": 0.05},
    {"surface": 12, "parameter": "conic", "rel": 0.15, "min_abs": 0.05},
    {"surface": 14, "parameter": "conic", "rel": 0.15, "min_abs": 0.05},
    {"surface": 2, "parameter": "A6", "rel": 0.50, "min_abs": 1e-4},
    {"surface": 12, "parameter": "A6", "rel": 0.50, "min_abs": 1e-4},
]

STARTS = {
    "ep2_opt2": ROOT / "candidates" / "ep4148478b1-emb2-opt2.json",
    "ep5_opt2": ROOT / "candidates" / "ep4148478b1-emb5-opt2.json",
    "ep2_anchor": ROOT / "candidates" / "ep4148478b1-emb2-anchor.json",
}
OUTPUTS = {
    "ep2_opt2": ("ep4148478b1-emb2-liveopt.json", "7P EP4148478B1 Emb2 live-MTF opt",
                 "search-ep-emb2-liveopt"),
    "ep5_opt2": ("ep4148478b1-emb5-liveopt.json", "7P EP4148478B1 Emb5 live-MTF opt",
                 "search-ep-emb5-liveopt"),
    "ep2_anchor": ("ep4148478b1-emb2-anchor-liveopt.json", "7P EP4148478B1 Emb2 anchor live-MTF opt",
                   "search-ep-emb2-anchor-liveopt"),
}
_material_cache = {}


def get_param(surf, key):
    if key in ("curvature", "thickness_mm", "conic"):
        return surf[key]
    return surf["asphere"][(int(key[1:]) - 4) // 2]


def set_param(surf, key, value):
    if key in ("curvature", "thickness_mm", "conic"):
        surf[key] = value
    else:
        surf["asphere"][(int(key[1:]) - 4) // 2] = value


def _index(mat, wavelength=NORM_WL):
    if mat == "AIR":
        return 1.0
    key = (round(float(mat["nd"]), 6), round(float(mat["vd"]), 6))
    if key not in _material_cache:
        _material_cache[key] = float(np.asarray(
            AbbeMaterial(mat["nd"], mat["vd"]).n(wavelength)).ravel()[0])
    return _material_cache[key]


def fast_efl(lens, wavelength=NORM_WL):
    A, B, C, D = 1.0, 0.0, 0.0, 1.0
    n = 1.0
    for s in lens["surfaces"]:
        n2 = 1.0 if s["material_after"] == "AIR" else _index(s["material_after"], wavelength)
        p = (n2 - n) * s["curvature"]
        C, D = C - p * A, D - p * B
        t = s["thickness_mm"] / n2
        A, B = A + t * C, B + t * D
        n = n2
    return float(np.asarray(-1.0 / C).ravel()[0])


def scale_optics(lens, q):
    """Uniformly scale optical surfaces only; semis and EPD stay fixed."""
    l = copy.deepcopy(lens)
    for s in l["surfaces"]:
        s["curvature"] = s["curvature"] / q
        s["thickness_mm"] = s["thickness_mm"] * q
        for i in range(len(s["asphere"])):
            n = 4 + 2 * i
            s["asphere"][i] = s["asphere"][i] / q ** (n - 1)
    return l


def normalize(lens):
    efl = fast_efl(lens, NORM_WL)
    if not math.isfinite(efl) or efl <= 0:
        return None
    q = TARGET_EFL / efl
    return scale_optics(lens, q), q, efl


def axis_mtf(lens, wavelength, num_rays=32):
    from optiland.mtf import SampledMTF
    o = ir_lab.lens_to_optic(lens, wavelength)
    o.set_ray_aiming("robust")
    m = SampledMTF(o, field=(0.0, 0.0), wavelength="primary", num_rays=num_rays)
    v = m.calculate_mtf([(FREQ, 0.0), (0.0, FREQ)])
    return float(np.asarray(v[0])), float(np.asarray(v[1]))


def live_fields(lens):
    optic = live_mtf.build_optic(lens)
    optic.ray_tracer.set_aiming("robust")
    out = {}
    for f in (0.3, 0.5):
        row = live_mtf.live_mtf_field(
            optic, field=f, wavelength_um=LIVE_WL, frequency_lp_mm=FREQ,
            num_rays=32, strategy="chief_ray")
        if row.get("error") or not row.get("pupil_fill"):
            return None, row
        out[f"{f}"] = {
            "sagittal": float(row["mtf_live_sagittal"]),
            "tangential": float(row["mtf_live_tangential"]),
            "fill": float(row["pupil_fill"]),
            "live": int(row["live_samples"]),
            "total": int(row["total_samples"]),
            "strategy": row.get("strategy"),
            "na_effective": row.get("na_effective"),
        }
    return out, None


def evaluate(lens, floor588, fill_min):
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
        m55_s, m55_t = axis_mtf(l, 0.55, 32)
        m588_s, m588_t = axis_mtf(l, 0.588, 32)
        live, err = live_fields(l)
    except Exception:
        return None
    if live is None or not (math.isfinite(m55_s) and math.isfinite(m588_s)):
        return None
    if floor588 is not None and HARD_FLOOR and min(m588_s, m588_t) < floor588 - 1e-6:
        return None
    if live["0.3"]["fill"] < fill_min["0.3"] or live["0.5"]["fill"] < fill_min["0.5"]:
        return None
    deficits = 0.0
    for f in SCORED_FIELDS:
        tgt = TARGETS[f]
        if f == 0.0:
            s = t_ = min(m55_s, m55_t)
        else:
            s = live[f"{f}"]["sagittal"]
            t_ = live[f"{f}"]["tangential"]
        deficits += (max(0.0, tgt - s) / 0.01) ** 2
        deficits += (max(0.0, tgt - t_) / 0.01) ** 2
    floor_pen = 0.0
    if floor588 is not None:
        floor_pen = 1.0 * (max(0.0, floor588 - min(m588_s, m588_t)) / 0.01) ** 2
    score = deficits + floor_pen
    metrics = {
        "score": float(score), "target_deficit": float(deficits),
        "dline_floor_penalty": float(floor_pen),
        "axis_0.55": {"s": m55_s, "t": m55_t},
        "axis_0.588": {"s": m588_s, "t": m588_t},
        "live_0.3_0.55": live["0.3"], "live_0.5_0.55": live["0.5"],
        "efl_mm": fast_efl(l, NORM_WL), "f_number": TARGET_EFL / TARGET_EPD,
        "ttl_mm": ttl, "min_gap_mm": g["min_gap_mm"],
        "normalization_q": q, "efl_before_normalize": efl_raw,
    }
    return {"lens": l, "metrics": metrics}


def main():
    starts = sys.argv[1:] or ["ep2_opt2", "ep5_opt2"]
    aggregate = []
    for start in starts:
        if start not in STARTS:
            print("unknown start", start)
            continue
        path = STARTS[start]
        lens0 = json.loads(path.read_text(encoding="utf8"))
        norm0 = normalize(lens0)
        if norm0 is None:
            print("normalization failed", start)
            continue
        lens0, q0, efl0 = norm0
        specs = []
        for v in VAR_TEMPLATE:
            surf = lens0["surfaces"][v["surface"] - 1]
            cur = get_param(surf, v["parameter"])
            rng = max(v["rel"] * abs(cur), v["min_abs"])
            specs.append({**v, "initial": cur, "min": cur - rng, "max": cur + rng})
        # Initial metrics without the d-line floor; then set floor and fill minima.
        base = evaluate(lens0, None, {"0.3": 0.0, "0.5": 0.0})
        if base is None:
            print("base evaluation failed", start)
            continue
        floor588 = base["metrics"]["axis_0.588"]["s"]
        fill_min = {"0.3": max(0.0, base["metrics"]["live_0.3_0.55"]["fill"] - 0.01),
                    "0.5": max(0.0, base["metrics"]["live_0.5_0.55"]["fill"] - 0.01)}
        best = lens0
        best_eval = evaluate(lens0, floor588, fill_min)
        if best_eval is None:
            print("base evaluation with constraints failed", start)
            continue
        best_m = best_eval["metrics"]
        best_score = best_m["score"]
        history = [{"evaluation": 1, "start": start, "best_score": best_score,
                    "metrics": best_m}]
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
                    value = max(v["min"], min(v["max"],
                                             cur + direction * scale * (v["max"] - v["min"])))
                    if abs(value - cur) < 1e-15:
                        continue
                    evals += 1
                    cand = copy.deepcopy(best)
                    set_param(cand["surfaces"][v["surface"] - 1], v["parameter"], value)
                    res = evaluate(cand, floor588, fill_min)
                    rec = {"evaluation": evals, "surface": v["surface"],
                           "parameter": v["parameter"], "from": cur, "to": value,
                           "accepted": False}
                    if res is not None:
                        in_bounds = True
                        for w in specs:
                            val = get_param(res["lens"]["surfaces"][w["surface"] - 1],
                                            w["parameter"])
                            if val < w["min"] - 1e-9 or val > w["max"] + 1e-9:
                                in_bounds = False
                                break
                        rec["metrics"] = res["metrics"]
                        rec["in_bounds"] = in_bounds
                        if in_bounds and res["metrics"]["score"] < best_score - 1e-9:
                            best = res["lens"]
                            best_eval = res
                            best_m = res["metrics"]
                            best_score = res["metrics"]["score"]
                            rec["accepted"] = True
                            improved = True
                    history.append(rec)
                if evals >= BUDGET:
                    break
            if not improved:
                scale *= 0.5
        elapsed = time.time() - t0
        outname, outname_long, outtag = OUTPUTS[start]
        if HARD_FLOOR:
            outname = outname.replace(".json", "-hf.json")
            outname_long += " (hard 588nm axis floor)"
            outtag += "-hf"
        best = copy.deepcopy(best)
        best["name"] = outname_long
        best["tag"] = outtag
        desc = best.get("source", {}).get("description", "")
        desc += (
            " Live-pupil MTF optimization round (550 nm; fields 0, 0.3, 0.5 scored; "
            "0.8F NOT scored because the current stop/aperture fill is 0 and is being "
            "handled separately). Merit uses the modeling team's live_mtf.py "
            "(32x32 uniform pupil, robust aiming, chief-ray strategy, both sagittal "
            "and tangential) against target minima 0.83/0.79/0.72, plus a 588 nm axis "
            "floor. Clear semi-diameters and EPD were held fixed; optical surfaces "
            "were renormalized to EFL 5.52 mm at 0.588 um. Budget 80 evaluations per "
            "start. This is NOT a strict full-field/MTF pass; the 0.8F field is not "
            "scored; seed candidate only."
        )
        if HARD_FLOOR:
            desc += " Additional hard constraint in this run: 588 nm axis MTF may not go below its starting value."
        best["source"] = {**best.get("source", {}), "description": desc}
        outpath = ROOT / "candidates" / outname
        outpath.write_text(json.dumps(best, indent=2, ensure_ascii=False), encoding="utf8")
        result = {
            "start": start, "source": path.name, "output": outpath.name,
            "budget": BUDGET, "evaluations": evals,
            "algorithm": "bounded coordinate search, shape-only, fixed semis/EPD, "
                         "optical-surface EFL renormalization",
            "variables": specs, "targets_550nm": TARGETS,
            "scored_fields": SCORED_FIELDS, "not_scored_fields": NOT_SCORED_FIELDS,
            "floor_axis588": floor588, "fill_min": fill_min,
            "initial_metrics": base["metrics"], "best_metrics": best_m,
            "elapsed_s": elapsed,
            "accepted_moves": [h for h in history if h.get("accepted")],
            "history": history,
            "note": "Live-pupil MTF is effective-pupil MTF; compare with pupil_fill. "
                    "0.8F is not scored. No strict target qualification claimed.",
        }
        suffix = "-hf" if HARD_FLOOR else ""
        (ROOT / f"optimization_livemtf_{start}{suffix}.json").write_text(
            json.dumps(result, indent=2), encoding="utf8")
        aggregate.append(result)
        print(json.dumps({
            "start": start, "evaluations": evals,
            "initial_axis055": base["metrics"]["axis_0.55"]["s"],
            "best_axis055": best_m["axis_0.55"]["s"],
            "initial_axis0588": base["metrics"]["axis_0.588"]["s"],
            "best_axis0588": best_m["axis_0.588"]["s"],
            "initial_live03": base["metrics"]["live_0.3_0.55"],
            "best_live03": best_m["live_0.3_0.55"],
            "initial_live05": base["metrics"]["live_0.5_0.55"],
            "best_live05": best_m["live_0.5_0.55"],
            "accepted": len(result["accepted_moves"]),
        }, ensure_ascii=False))
    agg_name = "optimization_livemtf_hf.json" if HARD_FLOOR else "optimization_livemtf.json"
    (ROOT / agg_name).write_text(
        json.dumps(aggregate, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
