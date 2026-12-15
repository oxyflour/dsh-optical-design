"""First-order optimization round(s) using the engine's bounded coordinate search.

This is a diagnostic: engine.optimize in first_order mode cannot see MTF, so the
resulting curvature polish is evaluated afterwards with the custom real-ray
harness.  Engines are read-only imports; nothing is written to shared files.
"""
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


def run(example_index, scheme="field08", surfaces=(1, 3, 5, 7, 9, 11, 13),
        half_range=0.08, budget=50):
    ex = L.example(example_index)
    lens, info = L.scaled_lens(ex, ca_scheme=scheme)
    variables = []
    for i in surfaces:
        c = lens["surfaces"][i - 1]["curvature"]
        lo = c - half_range
        hi = c + half_range
        variables.append({"surface": i, "parameter": "curvature",
                          "min": lo, "max": hi})
    new, result = optimize(lens, L.TARGET, "optiland", L.SETTINGS, "first_order",
                           variables, budget)
    new["name"] = f"US11635587B2 Ex{example_index} {scheme} first-order polished"
    new["source"]["description"] += (
        f" First-order bounded coordinate polish ({len(variables)} front curvatures, "
        f"budget {budget}); image plane fixed.")
    path = CAND / f"ex{example_index}-{scheme}-firstorder.json"
    path.write_text(json.dumps(new, indent=2, ensure_ascii=False), encoding="utf8")
    ev = L.evaluate(new, do_engine=True, do_custom=True, do_mtf=True)
    (RESULTS / f"ex{example_index}-{scheme}-firstorder-eval.json").write_text(
        json.dumps({"optimization": result, "evaluation": ev}, indent=2,
                   ensure_ascii=False), encoding="utf8")
    print("example", example_index, "initial merit", result["initial_merit"],
          "best merit", result["best_merit"], "evals", result["evaluations"])
    print("metrics", json.dumps({
        k: ev["first_order"].get(k) for k in
        ("efl_mm", "f_number", "ttl_mm", "paraxial_focus_offset_mm")}))
    print("compact", json.dumps(L.compact_eval(ev), ensure_ascii=False, default=str))
    return new, result, ev


if __name__ == "__main__":
    run(3)
