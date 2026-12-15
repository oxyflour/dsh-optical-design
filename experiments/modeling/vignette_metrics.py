"""Vignetting-aware spot / effective-NA diagnostics.

Run:
  python experiments/modeling/vignette_metrics.py

Compares, for the existing EP/US seeds and (optionally) the independent
faithful models:
  * engine-style RMS spot: all finite image-plane rays, intensity ignored
  * live-ray RMS spot: only rays with intensity > 0 at the image surface
  * live area fraction and effective NA (nominal NA * sqrt(live area fraction))
  * default paraxial aiming vs robust aiming

The point is to show why a single "RMS spot" number is not a screening metric
when clear apertures / internal stops vignette the pupil.
"""
from __future__ import annotations

import json
import math
import pathlib
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "experiments" / "modeling"))

from backends import OptilandBackend  # noqa: E402
import ep_model as em  # noqa: E402
import us_model as um  # noqa: E402
from robust_trace import _install_robust_distance  # noqa: E402

WAVELENGTH = 0.5876


def load_seed(name):
    path = ROOT / "examples" / name
    lens = json.loads(path.read_text(encoding="utf8"))
    o = OptilandBackend().build(
        lens, {"device": "cpu", "pixel_pitch_um": 1.0, "wavelength_um": WAVELENGTH,
               "pupil_grid": 32, "curve": False})
    return o, len(lens["surfaces"]) + 1


def rms(x, y, mask):
    if mask.sum() == 0:
        return None
    xx = x[mask] - x[mask].mean()
    yy = y[mask] - y[mask].mean()
    return float(np.sqrt(np.mean(xx**2 + yy**2)) * 1000.0)


def uniform_disc(radius=1.0, n=41):
    xs = np.linspace(-radius, radius, n)
    X, Y = np.meshgrid(xs, xs)
    m = (X**2 + Y**2) <= radius**2
    return X[m].ravel(), Y[m].ravel()


def measure(o, image_index, fields=(0, 0.3, 0.5, 0.8, 1.0), n_rings=5,
            aimer=None, robust=False):
    if robust:
        _install_robust_distance(o)
    if aimer is not None:
        o.ray_tracer.set_aiming(aimer)
    out = {}
    px, py = uniform_disc(1.0, 21)
    nominal_na = 0.5 / float(o.paraxial.FNO())
    for f in fields:
        rec = {}
        try:
            o.trace(0.0, f, WAVELENGTH, num_rays=n_rings)
            x = np.asarray(o.surfaces.x[image_index]).ravel()
            y = np.asarray(o.surfaces.y[image_index]).ravel()
            i = np.asarray(o.surfaces.intensity[image_index]).ravel()
            finite = np.isfinite(x) & np.isfinite(y)
            live = finite & (i > 0)
            rec["n_launched"] = int(x.size)
            rec["n_finite"] = int(finite.sum())
            rec["n_live"] = int(live.sum())
            rec["live_fraction_hex"] = float(live.sum() / max(1, finite.sum()))
            rec["rms_all_um"] = rms(x, y, finite)
            rec["rms_live_um"] = rms(x, y, live)
            rec["live_image_y_mean"] = float(y[live].mean()) if live.any() else None
            rec["live_image_y_max"] = float(y[live].max()) if live.any() else None
        except Exception as exc:  # noqa: BLE001
            rec["trace_error"] = f"{type(exc).__name__}: {exc}"
        # uniform-pupil live-area fraction (area-weighted)
        try:
            o.trace_generic(0.0, f, px, py, WAVELENGTH)
            xx = np.asarray(o.surfaces.x[image_index]).ravel()
            yy = np.asarray(o.surfaces.y[image_index]).ravel()
            ii = np.asarray(o.surfaces.intensity[image_index]).ravel()
            fin = np.isfinite(xx) & np.isfinite(yy)
            live = fin & (ii > 0)
            # count unique launch points; trace_generic with arrays launches len(px) rays
            rec["pupil_area_fraction"] = float(live.sum() / len(px))
            rec["na_nominal"] = nominal_na
            rec["na_effective_area"] = float(nominal_na * math.sqrt(max(0.0, live.sum() / len(px))))
        except Exception as exc:  # noqa: BLE001
            rec["pupil_error"] = f"{type(exc).__name__}: {exc}"
        out[f] = rec
    return out


def report(name, res):
    print(f"\n=== {name} ===")
    for f, r in res.items():
        if "trace_error" in r:
            print(f" f={f}: {r['trace_error']}")
            continue
        print(f" f={f}: launched={r.get('n_launched')} finite={r.get('n_finite')} "
              f"live={r.get('n_live')} live_frac(hex)={r.get('live_fraction_hex', 0):.3f} "
              f"rms_all={r.get('rms_all_um')} um  rms_live={r.get('rms_live_um')} um  "
              f"area_frac={r.get('pupil_area_fraction')} NAeff={r.get('na_effective_area')}")


def main():
    for seed_name, label in [
        ("7p-ep4148478b1-emb2-seed.json", "EP seed (stop@L1, target EPD, seed clear apertures)"),
        ("7p-us11635587b2-ex1-seed.json", "US seed (stop@L1, target EPD, seed clear apertures)"),
    ]:
        o, img = load_seed(seed_name)
        for aimer in ("paraxial", "robust"):
            res = measure(o, img, n_rings=5, aimer=aimer)
            report(f"{label} aiming={aimer}", res)

    # Faithful EP model: front ST plane, internal stops, filter, no lens clear apertures.
    o, info = em.build_optic(scale=5.52 / 5.47, fno=1.85, front_stop="plane",
                             internal_stops=True, lens_apertures=None)
    for aimer in ("paraxial", "robust"):
        o2, _ = em.build_optic(scale=5.52 / 5.47, fno=1.85, front_stop="plane",
                               internal_stops=True, lens_apertures=None)
        res = measure(o2, info["image_index"], n_rings=5, aimer=aimer, robust=True)
        report(f"EP faithful (ST plane, S1/S2, filter; no lens apertures; robust intersection) aiming={aimer}", res)

    # Faithful US model.
    o, info = um.build_optic(front_stop="plane", lens_apertures=None)
    for aimer in ("paraxial", "robust"):
        o2, _ = um.build_optic(front_stop="plane", lens_apertures=None)
        res = measure(o2, info["image_index"], n_rings=5, aimer=aimer, robust=True)
        report(f"US faithful (ST plane, filter; no lens apertures; robust intersection) aiming={aimer}", res)


if __name__ == "__main__":
    main()
