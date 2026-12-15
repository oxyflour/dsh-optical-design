"""Robust-aiming / robust-intersection live-pupil evaluation of the Sunny Emb2 IR.

Usage: python evaluate_sunny.py <lens.json> [label]

The standard EvenAsphere Newton intersection can report false NaNs for this
strongly-aspheric prescription; we install the optimizer-local first-root
bracket fallback (only inside this process) before tracing.  Metrics:
  * live = finite image intersection and intensity>0 at a 32-ring hexapolar
    (or 32x32 uniform) pupil;
  * MTF125 = effective-pupil MTF at 125 lp/mm with intensity-weighted Zernike
    fit, reference strategy centroid (chief_ray also reported when available);
  * fill/NA_eff are for the uniform 32x32 grid, so they are not full-NA target
    MTF and must be read with the fill caveat.
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "experiments" / "optimizer"))
sys.path.insert(0, str(ROOT / "experiments" / "modeling"))

import live_mtf  # noqa: E402
from robust_intersection import install_robust_distance  # noqa: E402


def make_optic(lens, wavelength=0.588, pupil_grid=32):
    settings = {
        "device": "cpu",
        "pixel_pitch_um": 1.0,
        "wavelength_um": wavelength,
        "pupil_grid": pupil_grid,
        "curve": False,
        "ray_aiming": "robust",
    }
    o = live_mtf.build_optic(lens, settings)
    install_robust_distance(o)
    o.ray_tracer.set_aiming("robust")
    return o


def live_metrics(o, lens, field, wavelength, num_rays=32):
    o.trace(0.0, field, wavelength, num_rays)
    img = len(lens["surfaces"]) + 1
    x = np.asarray(o.surfaces.x[img]).ravel()
    y = np.asarray(o.surfaces.y[img]).ravel()
    inten = np.asarray(o.surfaces.intensity[img]).ravel()
    live = np.isfinite(x) & np.isfinite(y) & (inten > 0)
    out = {
        "field": field,
        "rays": int(len(x)),
        "live": int(live.sum()),
        "hex_live_fraction": round(float(live.sum()) / max(1, len(x)), 4),
    }
    if live.any():
        xm = x[live] - x[live].mean()
        ym = y[live] - y[live].mean()
        out["rms_live_um"] = round(1000 * float(np.sqrt(np.mean(xm * xm + ym * ym))), 3)
        out["centroid_mm"] = [round(float(x[live].mean()), 4), round(float(y[live].mean()), 4)]
    return out


def mtf(o, field, wavelength, freq=125.0, strategy="centroid", num_rays=32):
    try:
        row = live_mtf.live_mtf_field(o, field=field, wavelength_um=wavelength,
                                      frequency_lp_mm=freq, num_rays=num_rays,
                                      strategy=strategy)
        return row
    except Exception as exc:  # noqa: BLE001
        return {"field": field, "wavelength_um": wavelength, "strategy": strategy,
                "error": f"{type(exc).__name__}: {exc}"}


def evaluate(path, label, wavelengths=(0.55, 0.555, 0.588, 0.486, 0.656),
             fields=(0.3, 0.5, 0.8, 1.0)):
    lens = json.loads(pathlib.Path(path).read_text(encoding="utf8"))
    out = {
        "label": label,
        "file": str(pathlib.Path(path).resolve()),
        "name": lens["name"],
        "epd_mm": lens["epd_mm"],
        "pupil_grid": 32,
        "frequency_lp_mm": 125.0,
        "method": "robust aiming + robust even-asphere first-root fallback; live-pupil MTF (centroid); uniform-grid fill/NA_eff",
        "rows": [],
    }
    # Build separate optics per wavelength so that the primary wavelength and
    # any internal wavelength matching are consistent.
    per_wl = {}
    for wl in wavelengths:
        o = make_optic(lens, wavelength=wl)
        per_wl[wl] = o
        out["rows"].append({"field": 0.0, "wavelength_um": wl, **{
            k: v for k, v in live_metrics(o, lens, 0.0, wl).items() if k not in ("field",)
        }})
        for strat in ("centroid", "chief_ray"):
            out["rows"].append(mtf(o, 0.0, wl, strategy=strat))
    for wl in (0.55, 0.588):
        o = per_wl[wl]
        for f in fields:
            out["rows"].append({"field": f, "wavelength_um": wl, **{
                k: v for k, v in live_metrics(o, lens, f, wl).items() if k not in ("field",)
            }})
            for strat in ("centroid", "chief_ray"):
                out["rows"].append(mtf(o, f, wl, strategy=strat))
    return out


def compact(res):
    print(f"===== {res['label']}  EPD={res['epd_mm']}  ({res['file']})")
    for r in res["rows"]:
        if r.get("strategy") == "centroid" and "mtf_live_sagittal" in r:
            print(f"  wl={r['wavelength_um']:.3f} f={r['field']:.2f} centroid: "
                  f"fill={r.get('pupil_fill'):.3f} NAeff={r.get('na_effective'):.3f} "
                  f"live={r.get('live_samples')}/{r.get('total_samples')} "
                  f"S/T={r['mtf_live_sagittal']:.3f}/{r['mtf_live_tangential']:.3f} "
                  f"diffS/T={r['mtf_live_diffraction_sagittal']:.3f}/{r['mtf_live_diffraction_tangential']:.3f}")
        elif r.get("strategy") == "chief_ray" and "error" in r:
            print(f"  wl={r['wavelength_um']:.3f} f={r['field']:.2f} chief_ray ERROR: {r['error'][:80]}")
        elif "hex_live_fraction" in r:
            print(f"  wl={r['wavelength_um']:.3f} f={r['field']:.2f} hex live={r['live']}/{r['rays']} "
                  f"rms={r.get('rms_live_um')} um")


def main():
    path = sys.argv[1]
    label = sys.argv[2] if len(sys.argv) > 2 else pathlib.Path(path).stem
    res = evaluate(path, label)
    out = pathlib.Path(path).with_suffix(".live.json")
    out.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf8")
    compact(res)
    print("wrote", out)


if __name__ == "__main__":
    main()
