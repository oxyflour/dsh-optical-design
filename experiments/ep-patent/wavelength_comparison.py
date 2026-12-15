"""Systematic axis-MTF comparison at 0.55 and 0.588 um for the Emb2/Emb5
anchor and opt2 candidates, plus live-ray/valid-pupil metrics and a
through-focus axis scan to explain the wavelength dependence.

No shared files are touched.  Results -> wavelength_comparison.json,
wavelength_tables.md.
"""
import copy
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import ir_lab  # noqa: E402

CANDIDATES = [
    ("emb2_anchor", 2, "anchor"),
    ("emb2_opt2", 2, "opt2"),
    ("emb5_anchor", 5, "anchor"),
    ("emb5_opt2", 5, "opt2"),
]
WAVELENGTHS = [0.486, 0.55, 0.5876, 0.588, 0.656]
FIELDS = [0.3, 0.5, 0.8]


def load(emb, variant):
    return json.loads((ROOT / "candidates" /
                       f"ep4148478b1-emb{emb}-{variant}.json").read_text(encoding="utf8"))


def axis_mtf(lens, wavelength, num_rays=32, image_offset_mm=0.0):
    l = copy.deepcopy(lens)
    if image_offset_mm:
        l["surfaces"][-1]["thickness_mm"] += image_offset_mm
    o = ir_lab.lens_to_optic(l, wavelength)
    o.set_ray_aiming("robust")
    from optiland.mtf import SampledMTF
    m = SampledMTF(o, field=(0.0, 0.0), wavelength="primary", num_rays=num_rays)
    vals = m.calculate_mtf([(125.0, 0.0), (0.0, 125.0)])
    return float(np.asarray(vals[0])), o


def live_metrics(lens, field, wavelength, num_rays=5):
    o = ir_lab.lens_to_optic(lens, wavelength)
    o.set_ray_aiming("robust")
    o.trace(0.0, field, wavelength, num_rays, "hexapolar")
    im = len(lens["surfaces"]) + 1
    x = np.asarray(o.surfaces.x[im, :], dtype=float).ravel()
    y = np.asarray(o.surfaces.y[im, :], dtype=float).ravel()
    it = np.asarray(o.surfaces.intensity[im, :], dtype=float).ravel()
    finite = np.isfinite(x) & np.isfinite(y)
    live = finite & (it > 0)
    out = {"total": int(x.size), "finite": int(finite.sum()), "live": int(live.sum()),
           "live_fraction": float(live.sum() / x.size)}
    if live.any():
        xv, yv = x[live], y[live]
        out["rms_um"] = float(1000 * np.sqrt(((xv - xv.mean()) ** 2 + (yv - yv.mean()) ** 2).mean()))
        out["centroid_y_mm"] = float(yv.mean())
    return out


def main():
    results = []
    for name, emb, variant in CANDIDATES:
        lens = load(emb, variant)
        entry = {"name": name, "embodiment": emb, "variant": variant, "wavelengths": {},
                 "live": {}}
        for wl in WAVELENGTHS:
            vals = {}
            for nr in ((16, 32, 64) if wl in (0.55, 0.588) else (32,)):
                try:
                    s, o = axis_mtf(lens, wl, nr)
                    vals[f"mtf_{nr}"] = s
                    if nr == 32:
                        vals["efl_mm"] = float(o.paraxial.f2())
                        vals["f_number"] = float(o.paraxial.FNO())
                        vals["F2_mm"] = float(o.paraxial.F2())
                except Exception as e:  # noqa: BLE001
                    vals[f"mtf_{nr}"] = {"error": f"{type(e).__name__}: {e}"}
            entry["wavelengths"][f"{wl}"] = vals
        for wl in (0.55, 0.588):
            entry["live"][f"{wl}"] = {f"{f}": live_metrics(lens, f, wl, 5) for f in FIELDS}
        # Through-focus scan (image-plane shift) at 0.55 and 0.588, 16-ray MTF.
        entry["through_focus"] = {}
        for wl in (0.55, 0.588):
            curve = []
            for off in [-0.08, -0.06, -0.04, -0.02, 0.0, 0.02, 0.04, 0.06, 0.08]:
                try:
                    s, _ = axis_mtf(lens, wl, 16, image_offset_mm=off)
                    curve.append({"offset_mm": off, "mtf": s})
                except Exception as e:  # noqa: BLE001
                    curve.append({"offset_mm": off, "error": f"{type(e).__name__}: {e}"})
            good = [c for c in curve if "mtf" in c]
            entry["through_focus"][f"{wl}"] = {
                "curve": curve,
                "best_offset_mm": max(good, key=lambda c: c["mtf"])["offset_mm"] if good else None,
                "best_mtf": max(good, key=lambda c: c["mtf"])["mtf"] if good else None,
            }
        results.append(entry)
        print(json.dumps({"name": name,
                          "mtf_55": entry["wavelengths"]["0.55"].get("mtf_32"),
                          "mtf_588": entry["wavelengths"]["0.588"].get("mtf_32"),
                          "bestfocus_55": entry["through_focus"]["0.55"]["best_mtf"],
                          "bestfocus_588": entry["through_focus"]["0.588"]["best_mtf"]},
                         ensure_ascii=False))
    (ROOT / "wavelength_comparison.json").write_text(
        json.dumps(results, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
