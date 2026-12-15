"""Evaluate a list of lens IRs at 550 and 588 nm with the live-ray / strict
dual metric and print a compact table plus a JSON record.

Run with the robust even-asphere intersection fallback by default because the
engine's standard Newton seed is known to produce numerical NaNs; pass
--standard-solver to compare.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "engine"))

import opt_core as C  # noqa: E402
from model import validate, geometry  # noqa: E402


def row_for(lens, wl, robust=True, grid=32):
    C.DEFAULT_ROBUST_ASPHERE = robust
    r = C.evaluate(lens, with_mtf=True, mtf_grid=grid, wavelength=wl)
    fo = r.get("first_order", {})
    ih = r.get("image_height", {})
    spots = {str(s["field"]): s for s in r.get("spot", [])}
    mtfs = {str(m["field"]): m for m in r.get("mtf", [])}
    out = {
        "wavelength_um": wl,
        "robust_solver": robust,
        "first_order": fo,
        "image_height": ih,
        "error": r.get("error"),
        "spot": [],
        "mtf": [],
    }
    for f in (0.0, 0.3, 0.5, 0.7, 0.8, 1.0):
        s = spots.get(str(f))
        if s:
            out["spot"].append({
                "field": f, "live_rms_um": s.get("rms_um"),
                "finite_all_rms_um": s.get("rms_um_finite_all"),
                "coverage_live": s.get("coverage_live"),
                "coverage_trace": s.get("coverage_trace"),
                "coverage_clear": s.get("coverage_clear"),
                "strict": s.get("strict"), "strict_no_nan": s.get("strict_no_nan"),
                "live_all": s.get("live_all"), "failure": s.get("failure"),
                "max_relative_excess": s.get("max_relative_excess"),
            })
    for f in (0.0, 0.3, 0.5, 0.8):
        m = mtfs.get(str(f))
        if m:
            out["mtf"].append({
                "field": f, "sagittal": m.get("sagittal"), "tangential": m.get("tangential"),
                "coverage_live": m.get("coverage_live"), "coverage_trace": m.get("coverage_trace"),
                "strict": m.get("strict"), "strict_no_nan": m.get("strict_no_nan"),
                "live_all": m.get("live_all"), "failure": m.get("failure"),
                "opd_rms_waves_live": m.get("opd_rms_waves_live"),
                "opd_rms_waves_no_nan": m.get("opd_rms_waves_no_nan"),
                "opd_pv_waves_live": m.get("opd_pv_waves_live"),
                "mtf_error": m.get("mtf_error"),
            })
    return out


def fmt(x, n=3):
    return "None" if x is None else f"{x:.{n}f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "logs" / "summary.json"))
    ap.add_argument("--standard-solver", action="store_true")
    ap.add_argument("--grid", type=int, default=32)
    ap.add_argument("lenses", nargs="*")
    args = ap.parse_args()
    default = [
        "examples/7p-seed.json",
        "experiments/ep-patent/candidates/ep4148478b1-emb2-anchor.json",
        "experiments/ep-patent/candidates/ep4148478b1-emb5-anchor.json",
        "experiments/ep-patent/candidates/ep4148478b1-emb2-opt2.json",
        "experiments/ep-patent/candidates/ep4148478b1-emb2-round3-opt2.json",
        "experiments/us-patent/seeds/ex3-field08.json",
        "experiments/optimizer/candidates/emb5-mtf0-asp16.json",
        "experiments/optimizer/candidates/emb5-mtf0-curvasp.json",
        "experiments/optimizer/candidates/usex3-mtf0-asp16.json",
    ]
    paths = args.lenses or default
    records = []
    for p in paths:
        if not pathlib.Path(p).exists():
            print("MISSING", p)
            continue
        lens = json.loads(pathlib.Path(p).read_text(encoding="utf8"))
        validate(lens)
        g = geometry(lens)
        print("=" * 100)
        print(pathlib.Path(p).name, "|", lens.get("name"), "| geom valid", g["valid"],
              "TTL", round(g["ttl_mm"], 3), "min_gap", round(g["min_gap_mm"], 3))
        rec = {"path": p, "name": lens.get("name"), "geometry": {k: g[k] for k in ("ttl_mm", "min_gap_mm", "valid")},
               "by_wavelength": {}}
        for wl in (0.55, 0.588):
            r = row_for(lens, wl, robust=not args.standard_solver, grid=args.grid)
            rec["by_wavelength"][f"{wl}"] = r
            print(f" W={wl}: EFL {fmt(r['first_order'].get('efl_mm'), 4)} "
                  f"F# {fmt(r['first_order'].get('f_number'), 4)} "
                  f"IH {fmt(r['image_height'].get('image_height_real_mm'), 4)}")
            print("  spot live:", " ".join(
                f"{s['field']}:{fmt(s['live_rms_um'], 2)}/{fmt(s['coverage_live'], 2)}" for s in r["spot"]))
            print("  mtf live :", " ".join(
                f"{m['field']}:{fmt(m['sagittal'], 3)}/{fmt(m['tangential'], 3)} cov{fmt(m['coverage_live'], 2)}"
                for m in r["mtf"]))
            print("  mtf strict:", [m["strict"] for m in r["mtf"]],
                  " spot strict:", [s["strict"] for s in r["spot"]])
        records.append(rec)
    pathlib.Path(args.out).write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf8")
    print("wrote", args.out)


if __name__ == "__main__":
    main()
