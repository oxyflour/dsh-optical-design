"""Robust-aiming, live-ray evaluation of a 7P IR (spot fill, live RMS, MTF).

Usage: python evaluate_live.py <lens.json> [label]

Optiland's RadialAperture.clip() zeroes ray intensity but leaves the ray
propagating, and the project's RayOperand RMS does not filter on intensity.
This script therefore uses robust ray aiming and reports live-ray fill, live
RMS and MTF only where the live pupil fill is high enough to trust it.
"""
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from backends import OptilandBackend  # noqa: E402

import optiland.backend as be  # noqa: E402
from optiland.mtf import SampledMTF  # noqa: E402


def build(lens, wavelength_um):
    settings = {
        "device": "cpu",
        "pixel_pitch_um": 1.0,
        "wavelength_um": wavelength_um,
        "pupil_grid": 32,
        "curve": False,
    }
    be.set_backend("numpy")
    o = OptilandBackend().build(lens, settings)
    o.ray_tracer.set_aiming("robust")
    return o


def live_metrics(o, img, field, wavelength_um, num_rays=32):
    o.trace(0.0, field, wavelength_um, num_rays)
    x = np.asarray(o.surfaces.x[img]).ravel()
    y = np.asarray(o.surfaces.y[img]).ravel()
    inten = np.asarray(o.surfaces.intensity[img]).ravel()
    live = np.isfinite(x) & np.isfinite(y) & (inten > 0)
    out = {"field": field, "rays": int(len(x)), "live": int(live.sum()),
           "fill": round(float(live.sum()) / len(x), 4)}
    if live.any():
        xm = x[live] - x[live].mean()
        ym = y[live] - y[live].mean()
        out["rms_um"] = round(1000 * float(np.sqrt(np.mean(xm * xm + ym * ym))), 3)
        out["centroid_mm"] = [round(float(x[live].mean()), 4), round(float(y[live].mean()), 4)]
    return out


def mtf_at(o, field, freq=125.0, num_rays=32):
    try:
        mtf = SampledMTF(o, field=(0, field), wavelength="primary", num_rays=num_rays)
        vals = mtf.calculate_mtf([(freq, 0.0), (0.0, freq)])
        s = float(np.asarray(vals[0]).ravel()[0])
        t = float(np.asarray(vals[1]).ravel()[0])
        opd = np.asarray(mtf.opd_waves)
        return {"field": field, "frequency": freq, "sagittal": round(s, 4),
                "tangential": round(t, 4),
                "opd_rms_waves": round(float(np.sqrt(np.mean(opd ** 2))), 4)}
    except Exception as exc:  # noqa: BLE001
        return {"field": field, "frequency": freq, "error": str(exc)}


def evaluate(path, label):
    lens = json.loads(pathlib.Path(path).read_text(encoding="utf8"))
    img = len(lens["surfaces"]) + 1
    result = {"label": label, "name": lens["name"], "epd_mm": lens["epd_mm"],
              "wavelengths": {}, "note": "live = finite intersection and intensity > 0 after all apertures"}
    print(f"===== {label}  ({path})")
    for wl in (0.55, 0.555, 0.588):
        o = build(lens, wl)
        on = live_metrics(o, img, 0.0, wl)
        m = mtf_at(o, 0.0)
        result["wavelengths"][str(wl)] = {"on_axis": on, "on_axis_mtf_125": m}
        print(f"wl {wl}: on-axis live {on['live']}/{on['rays']} fill={on['fill']} rms={on.get('rms_um')} um; MTF125 S/T={m.get('sagittal')}/{m.get('tangential')} opd_rms={m.get('opd_rms_waves')}")
    # off-axis at 0.588
    o = build(lens, 0.588)
    off = []
    for f in (0.3, 0.5, 0.8, 0.9, 1.0):
        lm = live_metrics(o, img, f, 0.588)
        m = mtf_at(o, f)
        lm["mtf_125"] = m
        off.append(lm)
        print(f"off-axis field {f}: live {lm['live']}/{lm['rays']} fill={lm['fill']} rms={lm.get('rms_um')} um; MTF125={m.get('sagittal')}/{m.get('tangential')} {m.get('error','')}")
    result["off_axis_0588"] = off
    # robust-aiming on-axis MTF curve at 0.588
    try:
        mtf = SampledMTF(o, field=(0.0, 0.0), wavelength="primary", num_rays=32)
        freqs = [0.0, 62.5, 125.0, 250.0]
        vals = mtf.calculate_mtf([(f, 0) for f in freqs] + [(0, f) for f in freqs])
        result["on_axis_mtf_curve_0588"] = [
            {"frequency": f, "sagittal": round(float(np.asarray(vals[i]).ravel()[0]), 4),
             "tangential": round(float(np.asarray(vals[i + len(freqs)]).ravel()[0]), 4)}
            for i, f in enumerate(freqs)
        ]
    except Exception as exc:  # noqa: BLE001
        result["on_axis_mtf_curve_0588_error"] = str(exc)
    src = pathlib.Path(path)
    try:
        src.resolve().relative_to((ROOT / "experiments" / "web-seeds").resolve())
        out = src.with_suffix(".live.json")
    except ValueError:
        out = pathlib.Path(__file__).resolve().parent / "results" / f"{src.stem}.live.json"
        out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf8")
    print("wrote", out)


if __name__ == "__main__":
    path = sys.argv[1]
    label = sys.argv[2] if len(sys.argv) > 2 else pathlib.Path(path).stem
    evaluate(path, label)
