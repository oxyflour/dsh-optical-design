"""Vectorized robust even-asphere intersection fallback (optimizer-local copy).

Motivation (found by the modeling agent and reproduced here): Optiland 0.6.3's
EvenAsphere.distance() seeds its Newton solve from the base-conic intersection.
For strongly inflected published aspheres the base conic can have no real
intersection for an off-axis ray even though the full even-asphere surface
does.  That is a numerical failure, not a physical TIR or vignette.

This module monkeypatches only geometry.distance on optics built inside this
standalone experiment.  engine/ and the Optiland installation are untouched.
The fallback is a vectorized scan + bisection along each failed ray (same idea
as experiments/modeling/robust_trace.py, vectorized to keep optimization
calls affordable).  Always report standard-solver (engine default) and robust
results separately.
"""
from __future__ import annotations

import types

import numpy as np


def install_robust_distance(optic, samples=401, half=5.0, tol=1e-7, always_first=False):
    from optiland.geometries.even_asphere import EvenAsphere

    installed = 0
    for surf in optic.surfaces:
        geom = surf.geometry
        if not isinstance(geom, EvenAsphere):
            continue
        if getattr(geom, "_optimizer_robust_fallback", False):
            continue
        orig = geom.distance
        scale = max(1.0, abs(geom.radius) if np.isfinite(geom.radius) else 1.0)

        def make_distance(geom, orig, scale):
            def distance(self, rays, aperture=None):
                t = np.asarray(orig(rays, aperture=aperture), dtype=float).copy()
                x = np.asarray(rays.x, dtype=float).ravel()
                y = np.asarray(rays.y, dtype=float).ravel()
                z = np.asarray(rays.z, dtype=float).ravel()
                L = np.asarray(rays.L, dtype=float).ravel()
                M = np.asarray(rays.M, dtype=float).ravel()
                N = np.asarray(rays.N, dtype=float).ravel()
                with np.errstate(all="ignore"):
                    resid = self.sag(x + t * L, y + t * M) - (z + t * N)
                bad = (~np.isfinite(t)) | (~np.isfinite(resid)) | (np.abs(resid) > tol)
                if always_first:
                    bad = np.ones_like(bad, dtype=bool)
                if not bad.any():
                    return t
                bi = np.flatnonzero(bad)
                xb, yb, zb = x[bi], y[bi], z[bi]
                lb, mb, nb = L[bi], M[bi], N[bi]
                # Bracket along each ray around the axial crossing with the
                # surface vertex plane.
                with np.errstate(all="ignore"):
                    tc = np.where(nb > 1e-9, np.maximum(-zb / nb, 0.0), 0.0)
                t_lo = np.maximum(0.0, tc - (6.0 * scale + 2.0))
                t_hi = tc + (6.0 * scale + 2.0)
                near_lateral = np.abs(nb) < 0.2
                t_lo = np.where(near_lateral, 0.0, t_lo)
                t_hi = np.where(near_lateral, 12.0 * scale, t_hi)
                s = int(samples)
                frac = np.linspace(0.0, 1.0, s)[None, :]
                tg = t_lo[:, None] + (t_hi - t_lo)[:, None] * frac  # (M,S)
                with np.errstate(all="ignore"):
                    f = self.sag(xb[:, None] + lb[:, None] * tg,
                                 yb[:, None] + mb[:, None] * tg) - (
                        zb[:, None] + nb[:, None] * tg)
                finite = np.isfinite(f)
                with np.errstate(all="ignore"):
                    change = finite[:, :-1] & finite[:, 1:] & (f[:, :-1] * f[:, 1:] <= 0)
                has = change.any(axis=1)
                first = change.argmax(axis=1)
                rows = np.flatnonzero(has)
                new_t = np.full(len(bi), np.nan, dtype=float)
                if rows.size:
                    col = first[rows]
                    a = tg[rows, col]
                    b = tg[rows, col + 1]
                    fa = f[rows, col]
                    fb = f[rows, col + 1]
                    xr, yr, zr = xb[rows], yb[rows], zb[rows]
                    lr, mr, nr = lb[rows], mb[rows], nb[rows]
                    for _ in range(55):
                        mid = 0.5 * (a + b)
                        with np.errstate(all="ignore"):
                            fm = self.sag(xr + lr * mid, yr + mr * mid) - (zr + nr * mid)
                        finite_m = np.isfinite(fm)
                        left = finite_m & (fa * fm <= 0)
                        right = finite_m & ~left
                        # Preserve the previous bracket when the mid evaluation
                        # is non-finite (matches the scalar reference fallback,
                        # which breaks out of the loop in that case).
                        b = np.where(left, mid, b)
                        fb = np.where(left, fm, fb)
                        a = np.where(right, mid, a)
                        fa = np.where(right, fm, fa)
                    new_t[rows] = 0.5 * (a + b)
                t[bi] = new_t
                return t

            return distance

        geom.distance = types.MethodType(make_distance(geom, orig, scale), geom)
        geom._optimizer_robust_fallback = True
        installed += 1
    return installed
