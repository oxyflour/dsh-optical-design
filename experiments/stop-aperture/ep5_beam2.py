"""Streamlined EP5 liveopt beam-sized aperture run (unbuffered, reduced MTF set)."""
from __future__ import annotations

import copy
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
import lab  # noqa: E402
import lab_ir  # noqa: E402
from model import validate, geometry  # noqa: E402


def main():
    import optiland.backend as be
    be.set_backend("numpy")
    lens0 = lab_ir.load_candidate("ep4148478b1-emb5-liveopt.json")
    print("loaded EP5 liveopt", flush=True)
    practical, prac, g = eb.enlarge(lens0)
    print("practical semis:", {j: round(v, 4) for j, v in prac.items()}, flush=True)
    print("practical geometry:", g["valid"], round(g["min_gap_mm"], 5), flush=True)
    base_for_env = copy.deepcopy(lens0)
    for j, s in prac.items():
        base_for_env["surfaces"][j - 1]["semi_diameter_mm"] = s
    env, pf = eb.live_envelope(base_for_env, grid=41)
    print("envelope live:", pf, flush=True)
    print("env:", {j: round(v, 4) for j, v in env.items()}, flush=True)
    semis = {j: min(prac[j], max(env[j] * 1.02, 0.05)) for j in range(1, 15)}
    semis[1] = max(semis[1], lab.EPD_TARGET / 2 * 1.001)
    cand = copy.deepcopy(lens0)
    for j, s in semis.items():
        cand["surfaces"][j - 1]["semi_diameter_mm"] = float(s)
    validate(cand)
    g2 = geometry(cand)
    print("beam semis:", {j: round(v, 4) for j, v in semis.items()}, flush=True)
    print("beam geometry:", g2["valid"], g2["min_gap_mm"], flush=True)
    path = eb.OUTDIR / "ep4148478b1-emb5-liveopt-beamap.json"
    path.write_text(json.dumps(eb.make_candidate(lens0, semis), indent=2, ensure_ascii=False), encoding="utf8")
    print("wrote", path, flush=True)
    out = {
        "base_semis": {j: lens0["surfaces"][j - 1]["semi_diameter_mm"] for j in range(1, 15)},
        "practical_semis": prac, "envelope": env, "envelope_live": pf,
        "beam_semis": semis,
        "geometry": {"valid": g2["valid"], "min_gap_mm": g2["min_gap_mm"],
                     "gaps": [(x["after"], x["min_mm"]) for x in g2["gaps"]]},
        "candidate_file": str(path.relative_to(ROOT)),
    }
    out["beam_axis_mtf"] = eb.axis_mtf(cand)
    print("axis:", out["beam_axis_mtf"], flush=True)
    out["beam_fills"] = eb.fills(cand)
    print("fills engine:", {f: r["area_live"] for f, r in out["beam_fills"]["engine"].items()}, flush=True)
    print("fills fallback:", {f: r["area_live"] for f, r in out["beam_fills"]["fallback"].items()}, flush=True)
    out["beam_live_mtf_fallback"] = eb.live_rows(cand, True)
    (HERE / "ep5_beam.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
    print("wrote ep5_beam.json", flush=True)


if __name__ == "__main__":
    main()
