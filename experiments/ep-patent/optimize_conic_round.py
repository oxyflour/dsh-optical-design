"""Second bounded optimization round: vary conic constants of the six lens rear
surfaces (IR S2,S4,S6,S8,S10,S12), starting from the A4-optimized candidates.

Conic does not change the paraxial EFL/F-number/lengths.  Same merit, geometry
guard and budget (80 evaluations) as the first round; live-ray spots are the
off-axis proxy.  A +/-10% window around each current conic is used (minimum
window +/-0.05).
"""
import copy
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import optimize_round as opt  # noqa: E402

BUDGET = 80


def main():
    selected = [int(a) for a in sys.argv[1:]] if len(sys.argv) > 1 else [2, 5]
    agg_path = ROOT / "optimization_conic_results.json"
    merged = {}
    if agg_path.exists():
        try:
            for r in json.loads(agg_path.read_text(encoding="utf8")):
                merged[r["embodiment"]] = r
        except Exception:
            merged = {}
    for emb in selected:
        base_file = ROOT / "candidates" / f"ep4148478b1-emb{emb}-optimized.json"
        if not base_file.exists():
            base_file = ROOT / "candidates" / f"ep4148478b1-emb{emb}-anchor.json"
        lens0 = json.loads(base_file.read_text(encoding="utf8"))
        base = opt.evaluate(lens0)
        if base is None:
            print(f"Emb{emb}: base not evaluable")
            continue
        best = copy.deepcopy(lens0)
        best_m = base
        best_score = base["score"]
        variables = []
        for s in opt.SURFACES:
            cur = best["surfaces"][s - 1]["conic"]
            rng = max(0.10 * abs(cur), 0.05)
            variables.append({"surface": s, "parameter": "conic", "min": cur - rng,
                              "max": cur + rng, "initial": cur})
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
                    cur = best["surfaces"][v["surface"] - 1]["conic"]
                    value = max(v["min"], min(v["max"], cur + direction * scale * (v["max"] - v["min"])))
                    if abs(value - cur) < 1e-14:
                        continue
                    evals += 1
                    cand = copy.deepcopy(best)
                    cand["surfaces"][v["surface"] - 1]["conic"] = value
                    m = opt.evaluate(cand)
                    rec = {"evaluation": evals, "surface": v["surface"], "parameter": "conic",
                           "from": cur, "to": value, "accepted": False, "metrics": m}
                    if m is not None and m["score"] < best_score - 1e-9:
                        best, best_m, best_score = cand, m, m["score"]
                        rec["accepted"] = True
                        improved = True
                    history.append(rec)
                if evals >= BUDGET:
                    break
            if not improved:
                scale *= 0.5
        outpath = ROOT / "candidates" / f"ep4148478b1-emb{emb}-opt2.json"
        outpath.write_text(json.dumps(best, indent=2, ensure_ascii=False), encoding="utf8")
        result = {"embodiment": emb, "source": base_file.name, "output": outpath.name,
                  "algorithm": "bounded coordinate search on conic (6 lens rear surfaces)",
                  "budget": BUDGET, "evaluations": evals, "variables": variables,
                  "initial_metrics": base, "best_metrics": best_m,
                  "elapsed_s": time.time() - t0,
                  "accepted_moves": [h for h in history if h.get("accepted")],
                  "note": "Second round; conic leaves paraxial EFL/F-number unchanged. "
                          "Off-axis MTF remains unreliable; live-ray spots used as proxy."}
        (ROOT / f"optimization_conic_emb{emb}.json").write_text(
            json.dumps(result, indent=2), encoding="utf8")
        merged[emb] = result
        print(json.dumps({"embodiment": emb, "evaluations": evals, "initial": base,
                          "best": best_m, "accepted": len(result["accepted_moves"])},
                         ensure_ascii=False))
    agg_path.write_text(json.dumps(list(merged.values()), indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
