"""Baseline adaptation/evaluation of all six US11635587B2 examples.

Writes seeds/*.json and results/*.json, prints a compact table.  Shared
files are read only.
"""
from __future__ import annotations

import json
import pathlib

import us_patent_lib as L

HERE = pathlib.Path(__file__).resolve().parent
SEEDS = HERE / "seeds"
RESULTS = HERE / "results"
SEEDS.mkdir(exist_ok=True)
RESULTS.mkdir(exist_ok=True)

SCHEMES = ["onaxis", "field08", "safe"]


def main():
    rows = []
    for ex in L.EXAMPLES:
        for scheme in SCHEMES:
            lens, info = L.scaled_lens(ex, ca_scheme=scheme)
            res = L.evaluate(lens, do_engine=True, do_custom=True, do_mtf=True)
            name = f"ex{ex['index']}-{scheme}"
            (SEEDS / f"{name}.json").write_text(
                json.dumps(lens, indent=2, ensure_ascii=False), encoding="utf8")
            (RESULTS / f"{name}.json").write_text(
                json.dumps({"info": info, "evaluation": res}, indent=2, ensure_ascii=False),
                encoding="utf8")
            c = L.compact_eval(res)
            row = {"example": ex["index"], "scheme": scheme, **c}
            rows.append(row)
            print(name, json.dumps(c, ensure_ascii=False, default=str))
    (RESULTS / "baseline-summary.json").write_text(
        json.dumps(rows, indent=2, ensure_ascii=False, default=str), encoding="utf8")


if __name__ == "__main__":
    main()
