"""Validate a candidate at 550 nm and 588 nm with the standalone evaluator and
with the engine backend.

Standalone metrics use the stop-surface aimer and report, separately:
  * live-ray spot/MTF (trace-valid AND inside clear semi-diameters AND final
    intensity > 0),
  * strict no-NaN trace status,
  * finite-all spot (including aperture-clipped rays; diagnostic only),
  * coverage fractions, OPD RMS live vs no-NaN.
The engine path is the unmodified plugin path (paraxial aimer, standard
asphere solver).  None of these results is silently substituted for another.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "engine"))

import opt_core as C  # noqa: E402
from model import validate, geometry  # noqa: E402


def engine_eval(lens, wavelength):
    from backends import analyze, settings_normalize
    settings = settings_normalize({"device": "cpu", "pixel_pitch_um": 1.0,
                                   "wavelength_um": float(wavelength), "pupil_grid": 32,
                                   "curve": False})
    out = {}
    for mode, mtf_fields in (("first_order", None), ("spot", None), ("mtf", [0, .3, .5, .8])):
        try:
            m = analyze(lens, "optiland", settings, mode, mtf_fields)
            if mode == "first_order":
                out[mode] = {k: m[k] for k in ("efl_mm", "f_number", "ttl_mm", "paraxial_focus_offset_mm")}
            elif mode == "spot":
                out[mode] = {"image_height_real_mm": m["image_height_real_mm"],
                             "spot_um": [{k: r[k] for k in ("field", "rms_um")} for r in m["spot_um"]]}
            else:
                out[mode] = {"image_height_real_mm": m["image_height_real_mm"],
                             "mtf": [{k: r[k] for k in ("field", "frequency_lp_mm", "sagittal", "tangential")}
                                     for r in m["mtf"]]}
        except Exception as exc:
            out[mode] = {"error": f"{type(exc).__name__}: {exc}"}
    return out


def engine_aimer_diagnostic(lens, wavelength):
    """Per-field finite/live counts with the engine's default paraxial aimer."""
    o = C.build_optic(lens, wavelengths=(float(wavelength),), stop_aimer=False)
    o.ray_tracer.set_aiming("paraxial")
    res = []
    for fld in (0.0, 0.3, 0.5, 0.7, 0.8, 1.0):
        tr = C.trace_field(o, fld, C._distribution("hexapolar", 5), float(wavelength), lens)
        if "error" in tr:
            res.append({"field": fld, "error": tr["error"]})
        else:
            res.append({"field": fld, "trace_valid": tr["n_trace_valid"],
                        "live": tr["n_live"], "rays": tr["n_rays"],
                        "clear_valid": tr["n_clear_valid"],
                        "first_nan_surface": tr.get("first_trace_fail_surface"),
                        "failure": tr["failure"]})
    return res


def standalone_eval(lens, wavelength):
    return C.evaluate(lens, with_mtf=True, mtf_grid=32,
                      mtf_fields=(0.0, 0.3, 0.5, 0.8), wavelength=float(wavelength))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("candidate")
    ap.add_argument("--out", default=None)
    ap.add_argument("--wavelengths", default="0.55,0.588")
    ap.add_argument("--robust-asphere", action="store_true",
                    help="use robust even-asphere intersection for the standalone evaluator")
    ap.add_argument("--standard-also", action="store_true",
                    help="also report standalone standard-solver result")
    args = ap.parse_args()
    lens = json.loads(pathlib.Path(args.candidate).read_text(encoding="utf8"))
    validate(lens)
    wls = [float(x) for x in args.wavelengths.split(",")]
    summary = {
        "candidate": str(args.candidate),
        "name": lens.get("name"),
        "geometry": {k: geometry(lens)[k] for k in ("ttl_mm", "min_gap_mm", "valid")},
        "wavelengths": wls,
        "standalone_by_wavelength": {},
        "engine_by_wavelength": {},
        "engine_paraxial_aimer_fields_by_wavelength": {},
    }
    for wl in wls:
        C.DEFAULT_ROBUST_ASPHERE = bool(args.robust_asphere)
        robust = standalone_eval(lens, wl) if args.robust_asphere else None
        standard = None
        if args.standard_also or not args.robust_asphere:
            C.DEFAULT_ROBUST_ASPHERE = False
            standard = standalone_eval(lens, wl)
        summary["standalone_by_wavelength"][f"{wl}"] = {"robust": robust, "standard": standard}
        summary["standalone"] = robust if robust is not None else standard
        summary["engine_by_wavelength"][f"{wl}"] = engine_eval(lens, wl)
        summary["engine_paraxial_aimer_fields_by_wavelength"][f"{wl}"] = engine_aimer_diagnostic(lens, wl)
    if args.out:
        pathlib.Path(args.out).write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf8")
    print("candidate:", summary["name"])
    print("geometry:", summary["geometry"])
    for wl in wls:
        sw = summary["standalone_by_wavelength"][f"{wl}"]
        st = sw["robust"] if sw["robust"] is not None else sw["standard"]
        print(f"===== wavelength {wl} =====")
        print("first_order:", st["first_order"])
        print("IH:", st["image_height"])
        print("spot:", [(s.get("field"), None if s.get("rms_um") is None else round(s["rms_um"], 2),
                         s.get("strict_no_nan"), round(s.get("coverage_live", 0), 3),
                         s.get("strict")) for s in st["spot"]])
        print("mtf:", [(m.get("field"), None if m.get("sagittal") is None else round(m["sagittal"], 3),
                        None if m.get("tangential") is None else round(m["tangential"], 3),
                        round(m.get("coverage_live", 0), 3), m.get("strict")) for m in st["mtf"]])
        print("engine:", {k: (v.get("error") if isinstance(v, dict) and "error" in v else "ok")
                          for k, v in summary["engine_by_wavelength"][f"{wl}"].items()})
        print("engine paraxial fields:", [(r.get("field"), r.get("trace_valid"), r.get("live"),
                                           r.get("failure")) for r in
                                          summary["engine_paraxial_aimer_fields_by_wavelength"][f"{wl}"]])


if __name__ == "__main__":
    main()
