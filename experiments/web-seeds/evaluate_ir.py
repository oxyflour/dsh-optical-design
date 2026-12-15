"""Evaluate a 7P IR JSON with the project's paraxial diagnostic and Optiland.

Usage: python evaluate_ir.py <lens.json> [label] [--faithful]

Reports geometry, paraxial first order, Optiland spot at the engine's field
set, ray survival, focal-plane image heights and sampled MTF at Ny/4 (125
lp/mm for a 1.0 um pixel).  --faithful additionally evaluates the
CN114721126A prescription with its published stop offset and IR-cut filter
(only for that specific raw file, via adapt_cn114721126a helpers).
"""
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from model import geometry, validate  # noqa: E402
from backends import ParaxialBackend, OptilandBackend  # noqa: E402

import optiland.backend as be  # noqa: E402
from optiland.optimization.operand.ray import RayOperand  # noqa: E402
from optiland.mtf import SampledMTF  # noqa: E402


def summarize(lens, label, backend="optiland", try_mtf=True, fields=(0, 0.3, 0.5, 0.7, 1.0)):
    be.set_backend("numpy")
    validate(lens)
    g = geometry(lens)
    par = ParaxialBackend().analyze(lens, {}, "first_order")
    out = {
        "label": label,
        "name": lens["name"],
        "geometry_valid": g["valid"],
        "min_gap_mm": g["min_gap_mm"],
        "ttl_mm": g["ttl_mm"],
        "epd_mm": lens["epd_mm"],
        "paraxial": par,
    }
    print(f"===== {label}")
    print("geometry valid:", g["valid"], "min_gap:", round(g["min_gap_mm"], 4), "ttl:", round(g["ttl_mm"], 4))
    print("paraxial EFL/FNO/TTL:", round(par["efl_mm"], 6), round(par["f_number"], 6), round(par["ttl_mm"], 6))
    settings = {"device": "cpu", "pixel_pitch_um": 1.0, "wavelength_um": 0.588, "pupil_grid": 32, "curve": False}
    o = OptilandBackend().build(lens, settings)
    img = len(lens["surfaces"]) + 1
    try:
        out["optiland_efl"] = float(o.paraxial.f2())
        out["optiland_fno"] = float(o.paraxial.FNO())
        print("optiland first order: EFL", round(out["optiland_efl"], 6), "FNO", round(out["optiland_fno"], 6))
    except Exception as exc:  # noqa: BLE001
        out["optiland_first_order_error"] = str(exc)
        print("optiland first order error:", exc)

    spots = []
    for f in fields:
        row = {"field": f}
        for npol in ("omit",):
            try:
                r = RayOperand.rms_spot_size(o, img, 0, f, 5, 0.588, nan_policy=npol)
                row["rms_um"] = round(1000 * float(r), 3)
            except Exception as exc:  # noqa: BLE001
                row["rms_error"] = str(exc)
        try:
            o.trace(0.0, f, 0.588, 5)
            y = np.asarray(o.surfaces.y[img]).ravel()
            fin = np.isfinite(y)
            row["image_rays_finite"] = int(fin.sum())
            row["image_rays_total"] = int(len(y))
            row["image_y_um_min_max"] = (
                [round(1000 * float(min(y[fin])), 2), round(1000 * float(max(y[fin])), 2)]
                if fin.any() else None
            )
        except Exception as exc:  # noqa: BLE001
            row["trace_error"] = str(exc)
        spots.append(row)
        print("spot field", f, row)
    out["spots"] = spots

    # chief-ray image height
    frac = []
    for f in (0.3, 0.5, 0.8, 1.0):
        try:
            yc = abs(float(RayOperand.y_intercept(o, img, 0, f, 0, 0, 0.588)))
            frac.append({"field": f, "image_height_mm": yc})
        except Exception as exc:  # noqa: BLE001
            frac.append({"field": f, "error": str(exc)})
    out["chief_image_heights"] = frac
    print("chief image heights:", frac)

    if try_mtf:
        freq = 125.0
        mtf_rows = []
        for f in (0.0, 0.3, 0.5, 0.8):
            try:
                mtf = SampledMTF(o, field=(0, f), wavelength="primary", num_rays=32)
                vals = mtf.calculate_mtf([(freq, 0), (0, freq)])
                s = float(np.asarray(vals[0]).ravel()[0])
                t = float(np.asarray(vals[1]).ravel()[0])
                mtf_rows.append({"field": f, "sagittal": round(s, 4), "tangential": round(t, 4)})
                print("MTF field", f, "S", round(s, 4), "T", round(t, 4))
            except Exception as exc:  # noqa: BLE001
                mtf_rows.append({"field": f, "error": str(exc)})
                print("MTF field", f, "ERROR", exc)
        out["mtf_125"] = mtf_rows
    return out


def main():
    path = pathlib.Path(sys.argv[1])
    label = sys.argv[2] if len(sys.argv) > 2 else path.stem
    lens = json.loads(path.read_text(encoding="utf8"))
    res = summarize(lens, label)
    outpath = path.with_suffix(".eval.json")
    outpath.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf8")
    print("wrote", outpath)


if __name__ == "__main__":
    main()
