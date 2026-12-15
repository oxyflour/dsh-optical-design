"""Diagnose which surfaces clip the pupil (EP Emb2, target EPD) under robust aiming.

Compares:
  A) engine-style 14-surface IR (stop on L1 front, air-equiv back focus)
  B) patent-faithful 3-stop model (front stop 0.586 mm before L1, S1/S2 planes,
     filter), with the same Y-anchor clear semi-diameters on the 14 lens faces.
"""
from __future__ import annotations

import json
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
from robust_trace import _install_robust_distance  # noqa: E402

WL = 0.5876
FIELDS = (0.0, 0.3, 0.5, 0.8, 1.0)
ANCHOR = ROOT / "experiments" / "ep-patent" / "candidates" / "ep4148478b1-emb2-anchor.json"
PATENT_OF_IR = [2, 3, 4, 5, 7, 8, 9, 10, 12, 13, 14, 15, 16, 17]


def uniform_disc(n=21):
    xs = np.linspace(-1, 1, n)
    X, Y = np.meshgrid(xs, xs)
    m = (X**2 + Y**2) <= 1.0
    return X[m].ravel(), Y[m].ravel()


def trace_report(o, image_index, label, label_of_surface=None):
    print(f"\n=== {label} (image idx {image_index}) ===")
    px, py = uniform_disc(21)
    out = {}
    for f in FIELDS:
        row = {}
        try:
            o.trace(0.0, f, WL, 5)
            img = o.surfaces.num_surfaces - 1
            x = np.asarray(o.surfaces.x[img]).ravel()
            y = np.asarray(o.surfaces.y[img]).ravel()
            i = np.asarray(o.surfaces.intensity[img]).ravel()
            fin = np.isfinite(x) & np.isfinite(y)
            live = fin & (i > 0)
            row["hex"] = {"n": int(x.size), "finite": int(fin.sum()), "live": int(live.sum())}
        except Exception as exc:  # noqa: BLE001
            row["hex_error"] = f"{type(exc).__name__}: {exc}"
        # uniform pupil area
        try:
            o.trace_generic(0.0, f, px, py, WL)
            img = o.surfaces.num_surfaces - 1
            x = np.asarray(o.surfaces.x[img]).ravel()
            y = np.asarray(o.surfaces.y[img]).ravel()
            i = np.asarray(o.surfaces.intensity[img]).ravel()
            fin = np.isfinite(x) & np.isfinite(y)
            live = fin & (i > 0)
            row["area"] = {"n": int(x.size), "finite": int(fin.sum()), "live": int(live.sum()),
                           "live_fraction": float(live.sum() / x.size)}
            # Which surface first kills rays? walk surfaces in order.
            nsf = o.surfaces.num_surfaces
            alive = np.ones(x.size, dtype=bool)
            first_clip = {}
            first_nan = {}
            for s in range(1, nsf):
                xs = np.asarray(o.surfaces.x[s]).ravel()
                ys = np.asarray(o.surfaces.y[s]).ravel()
                isf = np.asarray(o.surfaces.intensity[s]).ravel()
                sfin = np.isfinite(xs) & np.isfinite(ys)
                bad_nan = alive & ~sfin
                bad_clip = alive & sfin & ~(isf > 0)
                name = label_of_surface(s) if label_of_surface else f"surf{s}"
                if bad_nan.any():
                    first_nan[name] = int(bad_nan.sum())
                if bad_clip.any():
                    first_clip[name] = int(bad_clip.sum())
                alive = alive & sfin & (isf > 0)
            row["first_clip"] = first_clip
            row["first_nan"] = first_nan
        except Exception as exc:  # noqa: BLE001
            row["area_error"] = f"{type(exc).__name__}: {exc}"
        out[str(f)] = row
        print(f" f={f}: hex={row.get('hex')} area={row.get('area')}")
        if row.get("first_clip"):
            print(f"    first_clip={row['first_clip']}")
        if row.get("first_nan"):
            print(f"    first_nan={row['first_nan']}")
    return out


def main():
    import optiland.backend as be
    be.set_backend("numpy")
    anchor = json.loads(ANCHOR.read_text(encoding="utf8"))
    semis_anchor = [s["semi_diameter_mm"] for s in anchor["surfaces"]]

    # A) engine IR exactly as the anchor
    o = OptilandBackend().build(anchor, {"device": "cpu", "pixel_pitch_um": 1.0,
                                        "wavelength_um": WL, "pupil_grid": 32, "curve": False})
    o.ray_tracer.set_aiming("robust")
    lab = {j + 1: f"S{j+1}" for j in range(14)}
    lab[15] = "image"
    trace_report(o, 15, "A) anchor engine IR (stop@L1, no filter)", lambda s: lab.get(s, f"s{s}"))

    # B) faithful 3-stop + filter, anchor semis attached to lens faces
    o2, info = em.build_optic(scale=5.52 / 5.47, fno=1.85, front_stop="plane",
                              internal_stops=True, lens_apertures=None, filter_present=True)
    _install_robust_distance(o2)
    o2.ray_tracer.set_aiming("robust")
    # Optiland indices: 0 obj, 1 ST, 2..17 patent surfaces, 18/19 filter, 20 image
    for j, pat in enumerate(PATENT_OF_IR):
        from optiland.physical_apertures.radial import RadialAperture
        o2.surfaces[pat].aperture = RadialAperture(semis_anchor[j])
    sname = {1: "ST", 2: "L1f", 3: "L1b", 4: "L2f", 5: "L2b", 6: "S1", 7: "L3f", 8: "L3b",
             9: "L4f", 10: "L4b", 11: "S2", 12: "L5f", 13: "L5b", 14: "L6f", 15: "L6b",
             16: "L7f", 17: "L7b", 18: "FILTf", 19: "FILTb", 20: "image"}
    trace_report(o2, 20, "B) faithful 3-stop+filter, anchor semis", lambda s: sname.get(s, f"s{s}"))


if __name__ == "__main__":
    main()
