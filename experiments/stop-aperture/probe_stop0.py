"""Compare stop-at-L1 representations and count domain-limited rays at 0.8F."""
from __future__ import annotations

import sys
import pathlib
import warnings

import numpy as np

warnings.filterwarnings("ignore")
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "modeling"))
import lab  # noqa: E402
from robust_trace import _install_robust_distance  # noqa: E402

WL = 0.5876
PAT = lab.PATENT_OF_IR
DOM = {p: lab.domain_radius(p) for p in PAT}
MECH = 6.5


def allowed(p):
    d = DOM[p]
    return MECH if (d is None or not np.isfinite(d)) else min(d, MECH)


def run(label, stop_mode, offset, robust_install=True, field=0.8, grid=31):
    semis = {p: 50.0 for p in PAT}
    o, info = lab.build_ep2(stop_mode=stop_mode, stop_offset_mm=offset,
                            filter_present=True, s1_on=False, s2_on=False, semis=semis)
    if robust_install:
        _install_robust_distance(o)
    o.ray_tracer.set_aiming("robust")
    px, py = lab.uniform_disc(grid)
    o.trace_generic(0.0, field, px, py, WL)
    img = o.surfaces.num_surfaces - 1
    xI = np.asarray(o.surfaces.x[img]).ravel()
    yI = np.asarray(o.surfaces.y[img]).ravel()
    finI = np.isfinite(xI) & np.isfinite(yI)
    # iterate aspheres in order; compute domain-valid flag per ray
    p_iter = iter(PAT)
    ray_ok = finI.copy()
    surf_rows = []
    for i in range(1, img + 1):
        geom = o.surfaces[i].geometry
        if type(geom).__name__ != "EvenAsphere":
            continue
        p = next(p_iter)
        xs = np.asarray(o.surfaces.x[i]).ravel()
        ys = np.asarray(o.surfaces.y[i]).ravel()
        rr = np.hypot(xs, ys)
        fin = np.isfinite(rr)
        surf_rows.append((p, i, int(fin.sum()), float(np.nanmax(rr)) if fin.any() else None,
                          allowed(p), int((fin & (rr > allowed(p))).sum())))
        ray_ok &= fin & (rr <= allowed(p) + 1e-9)
    print(f"\n=== {label} stop_mode={stop_mode} offset={offset} fallback={robust_install} ===")
    print(f" image finite {finI.sum()}/{px.size}={finI.mean():.3f}; within-domain live {ray_ok.sum()}/{px.size}={ray_ok.mean():.3f}")
    for row in surf_rows:
        print(f"  p={row[0]:>2} idx={row[1]:>2} finite={row[2]:>3} max_r={row[3]} allowed={row[4]:.3f} over={row[5]}")


if __name__ == "__main__":
    import optiland.backend as be
    be.set_backend("numpy")
    run("plane stop at L1 vertex", "plane", 0.0)
    run("curved stop on L1", "lens", 0.0, robust_install=True)
    run("curved stop on L1, no fallback", "lens", 0.0, robust_install=False)
