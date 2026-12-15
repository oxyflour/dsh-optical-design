"""Robust asphere-intersection fallback for standalone experiments.

Optiland 0.6.3 seeds the EvenAsphere Newton solve with the base-conic
intersection.  For the strongly inflected published aspheres (notably EP
Emb2 L1 front) the base conic can have no real intersection with an off-axis
ray even though the full even-asphere surface does.  The shared engine cannot
be changed, so this module monkeypatches the geometry `distance` methods of
the independently-built optics only.  It does not alter engine/ or the
Optiland installation.
"""
from __future__ import annotations

import types

import numpy as np


def _install_robust_distance(optic, verbose=False, always_first=False, samples=4001, half=5.0):
    from optiland.geometries.even_asphere import EvenAsphere

    for surf in optic.surfaces:
        geom = surf.geometry
        if not isinstance(geom, EvenAsphere):
            continue
        if getattr(geom, "_robust_fallback_installed", False):
            continue
        orig = geom.distance
        scale = max(1.0, abs(geom.radius) if np.isfinite(geom.radius) else 1.0)

        def make_distance(geom, orig, scale):
            half_override = half
            samples_override = samples

            def distance(self, rays, aperture=None):
                t = orig(rays, aperture=aperture)
                t = np.asarray(t, dtype=float).copy()
                x = np.asarray(rays.x, dtype=float).ravel()
                y = np.asarray(rays.y, dtype=float).ravel()
                z = np.asarray(rays.z, dtype=float).ravel()
                L = np.asarray(rays.L, dtype=float).ravel()
                M = np.asarray(rays.M, dtype=float).ravel()
                N = np.asarray(rays.N, dtype=float).ravel()
                # residual of the returned t; only fallback where it is not a root
                with np.errstate(invalid="ignore"):
                    resid = self.sag(x + t * L, y + t * M) - (z + t * N)
                bad = ~np.isfinite(t) | ~np.isfinite(resid) | (np.abs(resid) > 1e-7)
                if always_first:
                    bad = np.ones_like(bad, dtype=bool)
                n_bad = int(np.sum(bad))
                if n_bad == 0:
                    return t
                # per-ray bracketing fallback: scan along the ray for the first
                # sign change of F(t) = sag(x+Lt, y+Mt) - (z+Nt).
                for k in np.flatnonzero(bad):
                    x0, y0, z0 = x[k], y[k], z[k]
                    l, m, n = L[k], M[k], N[k]
                    if n > 1e-9:
                        t_center = max(-z0 / n, 0.0)
                    else:
                        t_center = 0.0
                    # generous axial half-window; the physical sag is O(mm)
                    half = 6.0 * scale + 2.0
                    if always_first:
                        half = half_override
                    t_lo = max(0.0, t_center - half)
                    t_hi = t_center + half
                    # if the ray is nearly lateral, use a lateral window
                    if abs(n) < 0.2:
                        t_lo = 0.0
                        t_hi = 12.0 * scale
                    tg = np.linspace(t_lo, t_hi, samples_override)
                    with np.errstate(invalid="ignore", over="ignore"):
                        f = self.sag(x0 + l * tg, y0 + m * tg) - (z0 + n * tg)
                    finite = np.isfinite(f)
                    # find first sign change with both ends finite
                    prod = f[:-1] * f[1:]
                    idx = np.flatnonzero(finite[:-1] & finite[1:] & (prod <= 0))
                    if idx.size == 0:
                        t[k] = np.nan
                        continue
                    i = int(idx[0])
                    a, b = tg[i], tg[i + 1]
                    fa, fb = f[i], f[i + 1]
                    # bisection (robust, no derivative needed)
                    for _ in range(80):
                        mid = 0.5 * (a + b)
                        with np.errstate(invalid="ignore", over="ignore"):
                            fm = self.sag(x0 + l * mid, y0 + m * mid) - (z0 + n * mid)
                        if not np.isfinite(fm):
                            break
                        if fa * fm <= 0:
                            b, fb = mid, fm
                        else:
                            a, fa = mid, fm
                        if abs(b - a) < 1e-12:
                            break
                    t[k] = 0.5 * (a + b)
                if verbose and n_bad:
                    print(f"  robust fallback on {self}: {n_bad} rays")
                return t

            return distance

        geom.distance = types.MethodType(make_distance(geom, orig, scale), geom)
        geom._robust_fallback_installed = True
    return optic
