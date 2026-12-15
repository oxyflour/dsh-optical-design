"""Back-focus-only first-order polish (diagnostic for the first-order merit trap)."""
from __future__ import annotations

import json
import pathlib

import us_patent_lib as L
from optimize import optimize

HERE = pathlib.Path(__file__).resolve().parent
RESULTS = HERE / "results"
CAND = HERE / "candidates"
RESULTS.mkdir(exist_ok=True)
CAND.mkdir(exist_ok=True)


def main():
    lens, info = L.scaled_lens(L.example(3), ca_scheme="field08")
    cur = lens["surfaces"][13]["thickness_mm"]
    variables = [{"surface": 14, "parameter": "thickness_mm",
                  "min": cur - 0.05, "max": cur + 0.05}]
    new, result = optimize(lens, L.TARGET, "optiland", L.SETTINGS,
                           "first_order", variables, 20)
    new["name"] = "US11635587B2 Ex3 field08 first-order back-focus polished"
    new["source"]["description"] += (
        " First-order bounded coordinate polish of S14 thickness (back focus), "
        "budget 20; image plane moved to paraxial focus.")
    (CAND / "ex3-field08-bfpolish.json").write_text(
        json.dumps(new, indent=2, ensure_ascii=False), encoding="utf8")
    ev = L.evaluate(new, do_engine=False, do_custom=True, do_mtf=True)
    (RESULTS / "ex3-field08-bfpolish-eval.json").write_text(
        json.dumps({"optimization": result, "evaluation": ev}, indent=2,
                   ensure_ascii=False), encoding="utf8")
    print("merit", result["initial_merit"], "->", result["best_merit"],
          "evals", result["evaluations"])
    print("last thickness", cur, "->", new["surfaces"][13]["thickness_mm"])
    print(json.dumps(L.compact_eval(ev), ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
