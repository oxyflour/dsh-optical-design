"""Reproduce the seed failure and locate the first surface that produces NaN rays."""
import json
import math
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

from backends import OptilandBackend  # noqa: E402

settings = {"device": "cpu", "pixel_pitch_um": 1.0, "wavelength_um": 0.588, "pupil_grid": 32, "curve": False}


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf8"))


def diag(lens, label):
    print(f"=== {label}: {lens['name']} ===")
    be = OptilandBackend()
    o = be.build(lens, settings)
    fields = [0, 0.3, 0.5, 0.7, 1.0]
    for f in fields:
        for num_rays in (5, 16, 32):
            try:
                rays = o.trace(0.0, f, settings["wavelength_um"], num_rays=num_rays)
                snap = o.surfaces
                # surfaces index 0 is object, 1..14 lens, 15 image
                bad_by_surface = {}
                for idx in range(len(lens["surfaces"]) + 2):
                    x = np.asarray(snap.x[idx]).ravel()
                    y = np.asarray(snap.y[idx]).ravel()
                    nbad = int(np.sum(~np.isfinite(x) | ~np.isfinite(y)))
                    if nbad:
                        bad_by_surface[idx] = nbad
                nimages = int(np.sum(~np.isfinite(np.asarray(snap.x[15]).ravel()) | ~np.isfinite(np.asarray(snap.y[15]).ravel())))
                first = min(bad_by_surface) if bad_by_surface else None
                print(f"  f={f:.2f} rays={num_rays:2d} image_bad={nimages}/{len(np.asarray(snap.x[15]).ravel())}"
                      f" first_bad_surface={first} bad={bad_by_surface}")
            except Exception as exc:  # noqa: BLE001
                print(f"  f={f:.2f} rays={num_rays:2d} EXC {type(exc).__name__}: {exc}")
    # print per-surface ray heights for f=1 with 16 rays
    rays = o.trace(0.0, 1.0, settings["wavelength_um"], num_rays=16)
    print("  f=1.0 max |x|,|y| (finite) per surface vs semi_diameter; NaN count & clipped count:")
    for idx in range(len(lens["surfaces"]) + 2):
        x = np.asarray(o.surfaces.x[idx]).ravel()
        y = np.asarray(o.surfaces.y[idx]).ravel()
        r = np.hypot(x, y)
        inten = np.asarray(o.surfaces.intensity[idx]).ravel()
        finite = np.isfinite(r)
        sd = lens["surfaces"][idx - 1]["semi_diameter_mm"] if 1 <= idx <= len(lens["surfaces"]) else float("nan")
        nan_count = int(np.sum(~finite))
        clipped = int(np.sum((inten == 0)))
        if finite.any():
            print(f"    surf {idx:2d} sd={sd:7.4f} max_r={np.nanmax(r):8.4f} nan={nan_count:3d} i0={clipped:3d} n={len(r)}")
        else:
            print(f"    surf {idx:2d} sd={sd:7.4f} ALL NaN n={len(r)}")


if __name__ == "__main__":
    diag(load("examples/7p-ep4148478b1-emb2-seed.json"), "EP seed")
    diag(load("examples/7p-us11635587b2-ex1-seed.json"), "US seed")
