"""Regenerate the EP5 beamap candidate JSON with the accurate description."""
from __future__ import annotations

import json
import pathlib
import sys
import warnings

warnings.filterwarnings("ignore")
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "experiments" / "modeling"))
sys.path.insert(0, str(ROOT / "engine"))
import ep5_beam as eb  # noqa: E402
import lab_ir  # noqa: E402
from model import validate, geometry  # noqa: E402


def main():
    lens = lab_ir.load_candidate("ep4148478b1-emb5-liveopt.json")
    data = json.loads((HERE / "ep5_beam.json").read_text(encoding="utf8"))
    semis = {int(k): float(v) for k, v in data["beam_semis"].items()}
    cand = eb.make_candidate(lens, semis)
    validate(cand)
    g = geometry(cand)
    print("geometry valid:", g["valid"], "min_gap:", g["min_gap_mm"])
    path = eb.OUTDIR / "ep4148478b1-emb5-liveopt-beamap.json"
    path.write_text(json.dumps(cand, indent=2, ensure_ascii=False), encoding="utf8")
    print("wrote", path)


if __name__ == "__main__":
    main()
