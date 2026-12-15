"""Locate the mechanism of the EP seed NaN: incidence angle at L5 back and stop blockage."""
import json
import math
import pathlib
import sys
import types

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "experiments" / "modeling"))

from backends import OptilandBackend  # noqa: E402

seed = json.loads((ROOT / "examples/7p-ep4148478b1-emb2-seed.json").read_text(encoding="utf8"))
settings = {"device": "cpu", "pixel_pitch_um": 1.0, "wavelength_um": 0.588, "pupil_grid": 32, "curve": False}
o = OptilandBackend().build(seed, settings)

for f in (0.5, 0.7, 1.0):
    o.trace(0.0, f, 0.588, num_rays=5)
    # surface index 10 = L5 back (seed S10)
    surf = o.surfaces[10]
    geom = surf.geometry
    x = np.asarray(o.surfaces.x[10]).ravel()
    y = np.asarray(o.surfaces.y[10]).ravel()
    z = np.asarray(o.surfaces.z[10]).ravel()
    # incoming direction = direction after surface 9 (L5 front)
    L = np.asarray(o.surfaces.L[9]).ravel()
    M = np.asarray(o.surfaces.M[9]).ravel()
    N = np.asarray(o.surfaces.N[9]).ravel()
    i0 = np.asarray(o.surfaces.intensity[9]).ravel()
    # stop approximations in the seed: S5 (L3 front, index 5) radius 1.30179,
    # S9 (L5 front, index 9) radius 2.02333.  "inside" if r <= radius.
    r5 = np.hypot(np.asarray(o.surfaces.x[5]).ravel(), np.asarray(o.surfaces.y[5]).ravel())
    r9 = np.hypot(np.asarray(o.surfaces.x[9]).ravel(), np.asarray(o.surfaces.y[9]).ravel())
    sd5 = seed["surfaces"][4]["semi_diameter_mm"]
    sd9 = seed["surfaces"][8]["semi_diameter_mm"]
    passed = (r5 <= sd5) & (r9 <= sd9)
    rays = types.SimpleNamespace(x=x, y=y, z=z, L=L, M=M, N=N)
    nx, ny, nz = geom.surface_normal(rays)
    dot = np.abs(nx * L + ny * M + nz * N)
    sin_i = np.sqrt(np.clip(1 - dot**2, 0, 1))
    n_in = 1.544
    sin_c = 1.0 / n_in
    tir = sin_i > sin_c
    finite_after = np.isfinite(np.asarray(o.surfaces.N[10]).ravel())
    print(f"\nf={f}: n={x.size} passed approx S1/S2={int(passed.sum())} TIR@L5back={int(tir.sum())} "
          f"finite_after={int(finite_after.sum())}")
    # show the TIR subset stats
    print(f"  all: sin_i min/max={np.nanmin(sin_i):.3f}/{np.nanmax(sin_i):.3f} crit={sin_c:.3f}; "
          f"r@S10 min/max={np.nanmin(np.hypot(x,y)):.2f}/{np.nanmax(np.hypot(x,y)):.2f}")
    if passed.any():
        print(f"  passed stops: sin_i min/max={np.nanmin(sin_i[passed]):.3f}/{np.nanmax(sin_i[passed]):.3f}; "
              f"TIR among passed={int(tir[passed].sum())}/{int(passed.sum())}")
    if (~passed).any():
        print(f"  failed stops: TIR={int(tir[~passed].sum())}/{int((~passed).sum())}")
    # list a few ray rows to see the relation between height and TIR
    for k in range(min(12, x.size)):
        print(f"    k={k:2d} x={x[k]:+.2f} y={y[k]:+.2f} r5={r5[k]:.2f} r9={r9[k]:.2f} "
              f"sin_i={sin_i[k]:.3f} tir={bool(tir[k])} passed={bool(passed[k])} int9={i0[k]:.0f}")
