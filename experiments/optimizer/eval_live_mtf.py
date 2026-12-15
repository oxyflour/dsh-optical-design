"""Evaluate lenses with the modeling agent's valid-pupil MTF module, using
this optimizer's stop-surface aimer and robust asphere intersection.

The modeling module is imported read-only.  For each lens and wavelength we
build the optic with our aimer + robust intersection and pass it to
live_mtf.live_mtf_field().  We also run the unmodified modeling entry point on
the same JSON for comparison (engine aimer + standard solver), so the effect of
the numerical fixes is visible.  No file under experiments/modeling is changed.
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
sys.path.insert(0, str(ROOT / "experiments" / "modeling"))

import opt_core as C  # noqa: E402
from model import validate, geometry  # noqa: E402


def eval_with_our_optic(lens, wavelength, fields=(0.0, 0.3, 0.5, 0.8),
                        strategies=("chief_ray", "centroid"), num_rays=32,
                        aimer="stop_surface", robust_solver=True):
    import live_mtf as LM
    C.DEFAULT_ROBUST_ASPHERE = bool(robust_solver)
    optic = C.build_optic(lens, wavelengths=(float(wavelength),),
                          fields=(0.0, 0.3, 0.5, 0.7, 1.0),
                          stop_aimer=(aimer == "stop_surface"),
                          robust_asphere=bool(robust_solver))
    if aimer == "engine_robust":
        optic.ray_tracer.set_aiming("robust")
    rows = []
    for strat in strategies:
        for f in fields:
            row = LM.live_mtf_field(optic, field=float(f), wavelength_um=float(wavelength),
                                    frequency_lp_mm=125.0, num_rays=int(num_rays), strategy=strat)
            rows.append(row)
    return rows


def eval_standard_module(path, fields=(0.0, 0.3, 0.5, 0.8), wavelength=0.55):
    import live_mtf as LM
    lens = json.loads(pathlib.Path(path).read_text(encoding="utf8"))
    optic = LM.build_optic(lens)
    optic.ray_tracer.set_aiming("robust")
    rows = []
    for f in fields:
        rows.append(LM.live_mtf_field(optic, field=float(f), wavelength_um=float(wavelength),
                                      frequency_lp_mm=125.0, num_rays=32, strategy="chief_ray"))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lenses", nargs="+")
    ap.add_argument("--out", default=str(HERE / "logs" / "live_mtf_validation.json"))
    ap.add_argument("--fields", default="0,0.3,0.5,0.8")
    ap.add_argument("--standard-module", action="store_true")
    ap.add_argument("--strategies", default="chief_ray,centroid")
    ap.add_argument("--aimer", choices=["stop_surface", "engine_robust"], default="stop_surface")
    ap.add_argument("--solver", choices=["robust", "standard"], default="robust")
    args = ap.parse_args()
    fields = tuple(float(x) for x in args.fields.split(","))
    strategies = tuple(x for x in args.strategies.split(",") if x)
    out = []
    for p in args.lenses:
        lens = json.loads(pathlib.Path(p).read_text(encoding="utf8"))
        validate(lens)
        g = geometry(lens)
        rec = {"path": p, "name": lens.get("name"),
               "geometry": {k: g[k] for k in ("ttl_mm", "min_gap_mm", "valid")},
               "our_optic": {}, "standard_module": {}}
        print("=" * 100)
        print(pathlib.Path(p).name, "|", lens.get("name"))
        for wl in (0.55, 0.588):
            rows = eval_with_our_optic(lens, wl, fields, strategies=strategies,
                                       aimer=args.aimer, robust_solver=(args.solver == "robust"))
            rec["our_optic"][f"{wl}"] = rows
            print(f" W={wl} (our optic: stop aimer + robust intersection, strategy rows)")
            for r in rows:
                if r.get("strategy") != "chief_ray":
                    continue
                if "error" in r and not r.get("pupil_fill", 0) > 0:
                    print(f"  f={r.get('field')} chief error: {r['error']}")
                elif "error" in r:
                    print(f"  f={r.get('field')} chief fill={r.get('pupil_fill'):.3f} error={r['error']}")
                else:
                    print(f"  f={r['field']}: fill={r['pupil_fill']:.3f} live={r['live_samples']}/{r['total_samples']} "
                          f"S/T={r['mtf_live_sagittal']:.3f}/{r['mtf_live_tangential']:.3f} "
                          f"diffS/T={r['mtf_live_diffraction_sagittal']:.3f}/{r['mtf_live_diffraction_tangential']:.3f} "
                          f"terms={r.get('zernike_terms')}")
            if args.standard_module:
                rows_std = eval_standard_module(p, fields, wl)
                rec["standard_module"][f"{wl}"] = rows_std
                print(f" W={wl} (modeling module entry point: engine robust aimer + standard solver, chief_ray)")
                for r in rows_std:
                    if "error" in r and not r.get("pupil_fill", 0) > 0:
                        print(f"  f={r.get('field')} error: {r['error']}")
                    elif "error" in r:
                        print(f"  f={r.get('field')} fill={r.get('pupil_fill'):.3f} error={r['error']}")
                    else:
                        print(f"  f={r['field']}: fill={r['pupil_fill']:.3f} "
                              f"S/T={r['mtf_live_sagittal']:.3f}/{r['mtf_live_tangential']:.3f}")
        out.append(rec)
    pathlib.Path(args.out).write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
    print("wrote", args.out)


if __name__ == "__main__":
    main()
