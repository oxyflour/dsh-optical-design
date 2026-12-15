"""Exact engine-style (no fallback) check of 0.8F limits after enlarging semis;
plus validate/geometry of the enlarged-aperture candidate IR."""
from __future__ import annotations

import copy
import json
import pathlib
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "experiments" / "modeling"))
sys.path.insert(0, str(ROOT / "engine"))
import lab  # noqa: E402
import lab_ir  # noqa: E402


def name_map(info):
    names = {}
    # records are z-sorted; the first is a stop plane when stop_mode=plane.
    for idx, r in enumerate(info["records"], start=1):
        names[idx] = r["name"]
    return names


def domain_capped(lens, cap=6.5):
    out = {}
    for j, s in enumerate(lens["surfaces"], start=1):
        d = lab_ir.domain_radius_ir(s)
        out[j] = min(d, cap) if d != float("inf") else cap
    return out


def main():
    import optiland.backend as be
    be.set_backend("numpy")
    opt2 = lab_ir.load_candidate("ep4148478b1-emb2-opt2.json")
    anchor = lab_ir.load_candidate("ep4148478b1-emb2-anchor.json")
    out = {}
    variants = [
        ("opt2 anchor semis", opt2, None),
        ("opt2 L1=1.90 only", opt2, {**{j: s["semi_diameter_mm"] for j, s in enumerate(opt2["surfaces"], 1)}, **{1: 1.90}}),
        ("opt2 all semis x1.2", opt2, {j: s["semi_diameter_mm"] * 1.2 for j, s in enumerate(opt2["surfaces"], 1)}),
        ("opt2 semis domain-capped", opt2, domain_capped(opt2)),
    ]
    for label, lens, semis in variants:
        o, info = lab_ir.build_ir(lens, semis=semis)
        o.ray_tracer.set_aiming("robust")
        names = name_map(info)
        cm = lab.clipping_map(o, 0.8, 0.5876, grid=21, names=names)
        m = lab.trace_metrics(o, 0.8, 0.5876, n_rays=5, grid=21)
        a = m.get("area", {})
        h = m.get("hex", {})
        print(f"\n=== {label} (no fallback) ===")
        print(f" 0.8F: area_live={a.get('live_area_fraction')} live={a.get('live')}/{a.get('n')} "
              f"hex_live={h.get('live')}/{h.get('n')} hex_finite={h.get('finite')}")
        print(" first_clip:", cm["first_clip"])
        print(" first_nan:", cm["first_nan"])
        out[label] = {"area": a, "hex": h, "first_clip": cm["first_clip"], "first_nan": cm["first_nan"]}
    # geometry of engineered candidate
    from model import geometry, validate
    for label, lens, semis in variants[2:]:
        cand = copy.deepcopy(lens)
        for j, semi in semis.items():
            cand["surfaces"][j - 1]["semi_diameter_mm"] = float(semi)
        try:
            validate(cand)
            g = geometry(cand)
            print(f"\nGEOMETRY {label}: valid={g['valid']} min_gap={g['min_gap_mm']:.5f} ttl={g['ttl_mm']:.5f}")
            for gi in g["gaps"]:
                if gi["min_mm"] < 0.05:
                    print("   tight:", gi)
            out["geometry_" + label] = {"valid": g["valid"], "min_gap_mm": g["min_gap_mm"],
                                        "gaps": [g2 for g2 in g["gaps"] if g2["min_mm"] < 0.1]}
        except Exception as exc:  # noqa: BLE001
            print(f"GEOMETRY {label}: FAILED {exc}")
            out["geometry_" + label] = {"error": str(exc)}
    (HERE / "engine_limit.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
    print("\nwrote engine_limit.json")


if __name__ == "__main__":
    main()
