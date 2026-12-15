"""Independent post-check of the round-3 Emb2 candidates (5-ring and 16-ring
live-ray metrics, strict no-NaN, multi-wavelength axis MTF)."""
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent.parent / "engine"))
import ir_lab  # noqa: E402
from model import validate, geometry  # noqa: E402

WAVELENGTHS = [0.486, 0.55, 0.5876, 0.588, 0.656]
FIELDS = [0.3, 0.5, 0.8]


def axis_mtf(lens, wl, nr=32):
    from optiland.mtf import SampledMTF
    o = ir_lab.lens_to_optic(lens, wl)
    o.set_ray_aiming("robust")
    m = SampledMTF(o, field=(0.0, 0.0), wavelength="primary", num_rays=nr)
    v = m.calculate_mtf([(125.0, 0.0), (0.0, 125.0)])
    return float(np.asarray(v[0])), float(np.asarray(v[1]))


def live(lens, field, wl, nr):
    o = ir_lab.lens_to_optic(lens, wl)
    o.set_ray_aiming("robust")
    o.trace(0.0, field, wl, nr, "hexapolar")
    im = len(lens["surfaces"]) + 1
    x = np.asarray(o.surfaces.x[im, :], dtype=float).ravel()
    y = np.asarray(o.surfaces.y[im, :], dtype=float).ravel()
    it = np.asarray(o.surfaces.intensity[im, :], dtype=float).ravel()
    finite = np.isfinite(x) & np.isfinite(y)
    live_m = finite & (it > 0)
    out = {"total": int(x.size), "finite": int(finite.sum()), "live": int(live_m.sum()),
           "live_fraction": float(live_m.sum() / x.size)}
    if live_m.any():
        xv, yv = x[live_m], y[live_m]
        out["rms_um"] = float(1000 * np.sqrt(((xv - xv.mean()) ** 2 + (yv - yv.mean()) ** 2).mean()))
        out["centroid_y_mm"] = float(yv.mean())
    return out


def main():
    files = {
        "emb2_anchor": ROOT / "candidates" / "ep4148478b1-emb2-anchor.json",
        "emb2_opt2": ROOT / "candidates" / "ep4148478b1-emb2-opt2.json",
        "round3_anchor": ROOT / "candidates" / "ep4148478b1-emb2-round3-anchor.json",
        "round3_opt2": ROOT / "candidates" / "ep4148478b1-emb2-round3-opt2.json",
    }
    out = []
    for name, path in files.items():
        if not path.exists():
            continue
        lens = json.loads(path.read_text(encoding="utf8"))
        e = {"name": name, "file": str(path.relative_to(ROOT))}
        try:
            validate(lens)
            g = geometry(lens)
            e["geometry"] = {"valid": g["valid"], "min_gap_mm": g["min_gap_mm"]}
        except Exception as exc:  # noqa: BLE001
            e["geometry"] = {"error": f"{type(exc).__name__}: {exc}"}
        try:
            o = ir_lab.lens_to_optic(lens, 0.588)
            e["first_order"] = {"efl_mm": float(o.paraxial.f2()),
                                "f_number": float(o.paraxial.FNO()),
                                "ttl_mm": sum(s["thickness_mm"] for s in lens["surfaces"]),
                                "epd_mm": lens["epd_mm"]}
        except Exception as exc:  # noqa: BLE001
            e["first_order"] = {"error": f"{type(exc).__name__}: {exc}"}
        e["axis_mtf"] = {}
        for wl in WAVELENGTHS:
            try:
                s, t = axis_mtf(lens, wl, 32)
                e["axis_mtf"][f"{wl}"] = {"sagittal": s, "tangential": t}
            except Exception as exc:  # noqa: BLE001
                e["axis_mtf"][f"{wl}"] = {"error": f"{type(exc).__name__}: {exc}"}
        e["live_5ring"] = {}
        e["live_16ring"] = {}
        for wl in (0.55, 0.588):
            e["live_5ring"][f"{wl}"] = {f"{f}": live(lens, f, wl, 5) for f in FIELDS}
            e["live_16ring"][f"{wl}"] = {f"{f}": live(lens, f, wl, 16) for f in FIELDS}
        out.append(e)
        print(json.dumps({"name": name, "mtf055": e["axis_mtf"].get("0.55", {}).get("sagittal"),
                          "mtf0588": e["axis_mtf"].get("0.588", {}).get("sagittal"),
                          "live5": {k: v["live"] for k, v in e["live_5ring"]["0.55"].items()},
                          "live8": {k: v["live"] for k, v in e["live_16ring"]["0.55"].items()}},
                         ensure_ascii=False))
    (ROOT / "round3_check.json").write_text(json.dumps(out, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
