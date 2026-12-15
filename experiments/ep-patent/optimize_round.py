"""One bounded coordinate-search optimization round for the best EP4148478B1
anchor candidates (Emb2 and Emb5).

Phase A (first-order): the anchor candidate already meets EFL 5.52 mm and
F/1.85 (within 0.1%); no curvature/thickness change is needed to pass the
target first-order box.  We record that check.

Phase B (MTF): vary A4 of the six lens rear surfaces (IR S2,S4,S6,S8,S10,S12)
within +/-20% of the patent value.  Aspheric coefficients do not change the
paraxial EFL/F-number/lengths, so the target first-order stays fixed.  Merit is
the axis MTF at 125 lp/mm (d-line) minus a small penalty on the live-ray RMS
spots at 0.3 and 0.5 normalized fields (engine-style IR model, vignetted rays
filtered by intensity).  Geometry is rejected below a 0.02 mm gap.

Budget 80 evaluations per candidate, coordinate search with step halving.
All numbers/results go to optimization_results.json.
"""
import copy
import json
import math
import pathlib
import sys
import time

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent.parent / "engine"))

import ir_lab  # noqa: E402
from model import validate, geometry  # noqa: E402

CANDIDATES = {2: "ep4148478b1-emb2-anchor.json",
              3: "ep4148478b1-emb3-anchor.json",
              5: "ep4148478b1-emb5-anchor.json"}
TARGET_MTF = 0.83
FREQ = 125.0
WL = 0.5876
BUDGET = 80
SURFACES = [2, 4, 6, 8, 10, 12]  # IR lens rear surfaces


def mtf_axis(lens, num_rays=16):
    from optiland.mtf import SampledMTF
    o = ir_lab.lens_to_optic(lens, WL)
    m = SampledMTF(o, field=(0.0, 0.0), wavelength="primary", num_rays=num_rays)
    vals = m.calculate_mtf([(FREQ, 0.0), (0.0, FREQ)])
    s = float(np.asarray(vals[0]))
    t = float(np.asarray(vals[1]))
    return s, t


def live_spot(lens, field, num_rays=12, distribution="hexapolar"):
    o = ir_lab.lens_to_optic(lens, WL)
    o.trace(0.0, field, WL, num_rays, distribution)
    im = len(lens["surfaces"]) + 1
    x = np.asarray(o.surfaces.x[im, :], dtype=float).ravel()
    y = np.asarray(o.surfaces.y[im, :], dtype=float).ravel()
    it = np.asarray(o.surfaces.intensity[im, :], dtype=float).ravel()
    live = np.isfinite(x) & np.isfinite(y) & (it > 0)
    if live.sum() < 5:
        return None, int(live.sum())
    xv, yv = x[live], y[live]
    cx, cy = xv.mean(), yv.mean()
    return float(1000 * np.sqrt(((xv - cx) ** 2 + (yv - cy) ** 2).mean())), int(live.sum())


def evaluate(lens):
    try:
        validate(lens)
        g = geometry(lens)
        if not g["valid"] or g["min_gap_mm"] < 0.02:
            return None
        o = ir_lab.lens_to_optic(lens, WL)
        efl = float(o.paraxial.f2())
        fno = float(o.paraxial.FNO())
        ttl = sum(s["thickness_mm"] for s in lens["surfaces"])
        s, t = mtf_axis(lens)
        if not (math.isfinite(s) and math.isfinite(t)):
            return None
        rms03, n03 = live_spot(lens, 0.3)
        rms05, n05 = live_spot(lens, 0.5)
        if rms03 is None or rms05 is None:
            return None
        mtf = min(s, t)
        score = -mtf + 0.0015 * (rms03 ** 2 + rms05 ** 2)
        return {"score": score, "mtf_axis_s": s, "mtf_axis_t": t,
                "rms_03_um": rms03, "live_03": n03,
                "rms_05_um": rms05, "live_05": n05,
                "efl_mm": efl, "f_number": fno, "ttl_mm": ttl,
                "min_gap_mm": g["min_gap_mm"]}
    except Exception:
        return None


def main():
    selected = list(CANDIDATES)
    if len(sys.argv) > 1:
        selected = [int(a) for a in sys.argv[1:]]
    out = []
    for emb in selected:
        fname = CANDIDATES[emb]
        lens0 = json.loads((ROOT / "candidates" / fname).read_text(encoding="utf8"))
        base = evaluate(lens0)
        if base is None:
            print(f"Emb{emb}: base candidate not evaluable")
            continue
        # Phase A: first-order check
        phase_a = {"efl_mm": base["efl_mm"], "f_number": base["f_number"],
                   "ttl_mm": base["ttl_mm"],
                   "first_order_within_target":
                       abs(base["efl_mm"] - 5.52) <= 0.02 and abs(base["f_number"] - 1.85) <= 0.01}
        best = copy.deepcopy(lens0)
        best_m = base
        best_score = base["score"]
        variables = []
        for s in SURFACES:
            cur = best["surfaces"][s - 1]["asphere"][0]  # A4
            lo = cur - max(0.2 * abs(cur), 1e-5)
            hi = cur + max(0.2 * abs(cur), 1e-5)
            variables.append({"surface": s, "parameter": "A4", "min": lo, "max": hi,
                              "initial": cur})
        history = [{"evaluation": 1, "best_score": best_score, "metrics": base}]
        evals = 1
        scale = 0.25
        t0 = time.time()
        while evals < BUDGET and scale > 1e-3:
            improved = False
            for v in variables:
                for direction in (-1, 1):
                    if evals >= BUDGET:
                        break
                    cur = best["surfaces"][v["surface"] - 1]["asphere"][0]
                    value = max(v["min"], min(v["max"], cur + direction * scale * (v["max"] - v["min"])))
                    if abs(value - cur) < 1e-14:
                        continue
                    evals += 1
                    cand = copy.deepcopy(best)
                    cand["surfaces"][v["surface"] - 1]["asphere"][0] = value
                    m = evaluate(cand)
                    rec = {"evaluation": evals, "surface": v["surface"],
                           "parameter": "A4", "from": cur, "to": value,
                           "accepted": False, "metrics": m}
                    if m is not None and m["score"] < best_score - 1e-9:
                        best, best_m, best_score = cand, m, m["score"]
                        rec["accepted"] = True
                        improved = True
                    history.append(rec)
                if evals >= BUDGET:
                    break
            if not improved:
                scale *= 0.5
        elapsed = time.time() - t0
        outpath = ROOT / "candidates" / f"ep4148478b1-emb{emb}-optimized.json"
        outpath.write_text(json.dumps(best, indent=2, ensure_ascii=False), encoding="utf8")
        result = {"embodiment": emb, "source": fname, "output": outpath.name,
                  "phase_a_first_order": phase_a,
                  "algorithm": "bounded coordinate search on A4 (6 lens rear surfaces)",
                  "budget": BUDGET, "evaluations": evals,
                  "variables": variables,
                  "initial_metrics": base, "best_metrics": best_m,
                  "elapsed_s": elapsed,
                  "accepted_moves": [h for h in history if h.get("accepted")],
                  "note": "Off-axis MTF not used as a merit because the current SampledMTF is "
                          "contaminated by zero-intensity (vignetted) rays; live spots are "
                          "the off-axis proxy. No claim of convergence."}
        (ROOT / f"optimization_emb{emb}.json").write_text(
            json.dumps(result, indent=2), encoding="utf8")
        out.append(result)
        print(json.dumps({"embodiment": emb, "evaluations": evals,
                          "initial": base, "best": best_m,
                          "accepted": len(result["accepted_moves"])}, ensure_ascii=False))
    agg_path = ROOT / "optimization_results.json"
    merged = {}
    if agg_path.exists() and len(sys.argv) > 1:
        try:
            for r in json.loads(agg_path.read_text(encoding="utf8")):
                merged[r["embodiment"]] = r
        except Exception:
            merged = {}
    for r in out:
        merged[r["embodiment"]] = r
    agg_path.write_text(json.dumps(list(merged.values()), indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
