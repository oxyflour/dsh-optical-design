"""Baseline EP5 liveopt fills in the same engine/fallback models (for comparison)."""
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


def main():
    import optiland.backend as be
    be.set_backend("numpy")
    lens = lab_ir.load_candidate("ep4148478b1-emb5-liveopt.json")
    fills = eb.fills(lens)
    print("baseline engine fills:", {f: r["area_live"] for f, r in fills["engine"].items()})
    print("baseline fallback fills:", {f: r["area_live"] for f, r in fills["fallback"].items()})
    out = {"baseline_fills": fills,
           "baseline_axis_mtf": eb.axis_mtf(lens)}
    print("baseline axis:", out["baseline_axis_mtf"])
    (HERE / "ep5_base_check.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
    print("wrote ep5_base_check.json")


if __name__ == "__main__":
    main()
