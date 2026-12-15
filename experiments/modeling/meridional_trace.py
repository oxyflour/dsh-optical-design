"""Standalone meridional (y-z) tracer with first-root asphere intersection.

Used only for diagnosis.  It bypasses Optiland's base-conic-seeded Newton
intersection so we can answer: does the published prescription have a real,
smooth ray at full field, or is the ray physically outside the lens surface?

The tracer follows surfaces in order and stops on:
  * no real intersection (first positive root absent),
  * intersection outside the even-asphere conic domain (sag NaN),
  * total internal reflection.
It does NOT apply clear apertures (those are not published); callers can
inspect the ray height at each surface and compare with intended apertures.
"""
from __future__ import annotations

import math

import numpy as np


def _sag(geom, y):
    # geom.sag is the even-asphere sag relative to the vertex; x=0.
    try:
        with np.errstate(all="ignore"):
            s = geom.sag(0.0, y)
    except Exception:  # noqa: BLE001
        return math.nan
    return float(s) if np.isfinite(s) else math.nan


def _slope(geom, y, h=1e-5):
    s1 = _sag(geom, y + h)
    s0 = _sag(geom, y - h)
    if not (math.isfinite(s1) and math.isfinite(s0)):
        return math.nan
    return (s1 - s0) / (2 * h)


def _first_root(geom, z_vertex, y0, z0, M, N, window=6.0, samples=40001):
    """First positive t with sag(y0+M t) - (z0 + N t - z_vertex) = 0."""
    if abs(N) < 1e-6:
        return math.nan
    t_center = (z_vertex - z0) / N
    t_lo = max(1e-7, t_center - window)
    t_hi = t_center + window
    if t_hi <= t_lo:
        return math.nan
    t = np.linspace(t_lo, t_hi, samples)
    y = y0 + M * t
    with np.errstate(all="ignore"):
        sag = np.array([_sag(geom, yy) for yy in y])
    f = sag - (z0 + N * t - z_vertex)
    finite = np.isfinite(f)
    prod = f[:-1] * f[1:]
    idx = np.flatnonzero(finite[:-1] & finite[1:] & (prod <= 0))
    if idx.size == 0:
        return math.nan
    i = int(idx[0])
    a, b = t[i], t[i + 1]
    fa, fb = f[i], f[i + 1]
    for _ in range(80):
        m = 0.5 * (a + b)
        fm = _sag(geom, y0 + M * m) - (z0 + N * m - z_vertex)
        if not math.isfinite(fm):
            break
        if fa * fm <= 0:
            b, fb = m, fm
        else:
            a, fa = m, fm
        if abs(b - a) < 1e-13:
            break
    return 0.5 * (a + b)


def trace_meridional(optic, field_norm, start_y=0.0, start_z=None, wl=0.5876,
                     stop_plane_index=1, window=6.0):
    """Trace the ray through the optic's surfaces from the stop to the image.

    Returns dict with y,z,M,N per surface, image height, and status.
    """
    # Gather surface list.  We start at the stop plane (the entrance pupil),
    # with the ray at (start_y, start_z) and direction set by the field angle.
    theta = math.radians(field_norm * 42.5)
    M = math.sin(theta)
    N = math.cos(theta)
    # The field angle is defined at the object; for an infinite object, the
    # ray through the stop center has this direction.  Start at the stop plane.
    stop = optic.surfaces[stop_plane_index]
    z = float(stop.geometry.cs.z) if start_z is None else start_z
    y = start_y
    rows = []
    n_surf = len(optic.surfaces)
    image_index = n_surf - 1
    for i in range(stop_plane_index + 1, n_surf):
        surf = optic.surfaces[i]
        geom = surf.geometry
        zv = float(geom.cs.z)
        if i == image_index:
            # image plane
            if not math.isfinite(N) or abs(N) < 1e-9:
                return {"ok": False, "reason": "bad direction at image", "rows": rows}
            t = (zv - z) / N
            y_img = y + M * t
            z_img = z + N * t
            rows.append({"surface": i, "y": y_img, "z": z_img, "M": M, "N": N,
                         "n1": None, "n2": None, "t": t})
            return {"ok": math.isfinite(y_img), "y_img": y_img, "z_img": z_img,
                    "rows": rows, "reason": None}
        # intersect
        # Plane surfaces (radius inf and all asphere coefficients 0) have sag 0.
        radius = float(geom.radius) if hasattr(geom, "radius") else math.inf
        coeffs = getattr(geom, "coefficients", [])
        is_plane = (not math.isfinite(radius)) and (len(coeffs) == 0 or np.allclose(coeffs, 0.0))
        if is_plane:
            if abs(N) < 1e-9:
                return {"ok": False, "reason": f"lateral ray at plane {i}", "rows": rows}
            t = (zv - z) / N
            if t <= 0:
                return {"ok": False, "reason": f"plane behind ray at {i}", "rows": rows}
            y_new = y + M * t
            z_new = z + N * t
            sag = 0.0
            slope = 0.0
        else:
            t = _first_root(geom, zv, y, z, M, N, window=window)
            if not math.isfinite(t) or t <= 0:
                return {"ok": False, "reason": f"no first root at surface {i} (y={y:.3f},z={z:.3f},M={M:.3f},N={N:.3f})",
                        "rows": rows, "fail_surface": i}
            y_new = y + M * t
            z_new = z + N * t
            sag = _sag(geom, y_new)
            slope = _slope(geom, y_new)
            if not (math.isfinite(sag) and math.isfinite(slope)):
                return {"ok": False, "reason": f"non-finite sag/slope at surface {i} y={y_new:.3f}",
                        "rows": rows, "fail_surface": i}
        # normal in (y,z), oriented into incident medium (dot with ray < 0)
        # surface z = zv + sag(y); normal proportional to (-slope, 1)
        ny, nz = -slope, 1.0
        norm = math.hypot(ny, nz)
        ny, nz = ny / norm, nz / norm
        dot = M * ny + N * nz
        if dot > 0:
            ny, nz, dot = -ny, -nz, -dot
        n1 = float(np.asarray(surf.material_pre.n(wl)).ravel()[0])
        n2 = float(np.asarray(surf.material_post.n(wl)).ravel()[0])
        ratio = n1 / n2
        with np.errstate(all="ignore"):
            root = 1.0 - ratio**2 * (1.0 - dot**2)
        if root < 0:
            return {"ok": False, "reason": f"TIR at surface {i} (n1={n1:.3f},n2={n2:.3f},dot={dot:.3f})",
                    "rows": rows, "fail_surface": i}
        factor = -ratio * dot - math.sqrt(float(root))
        M_new = ratio * M + factor * ny
        N_new = ratio * N + factor * nz
        # normalize to guard against round-off
        mag = math.hypot(M_new, N_new)
        M_new, N_new = M_new / mag, N_new / mag
        rows.append({"surface": i, "y": y_new, "z": z_new, "M": M_new, "N": N_new,
                     "n1": n1, "n2": n2, "t": t, "r": abs(y_new), "sag": sag})
        y, z, M, N = y_new, z_new, M_new, N_new
    return {"ok": False, "reason": "no image surface", "rows": rows}


if __name__ == "__main__":
    import sys
    import warnings

    warnings.filterwarnings("ignore")
    sys.path.insert(0, r"experiments/modeling")
    import ep_model as em
    import us_model as um

    for name, builder in [("US", lambda: um.build_optic(front_stop="plane", lens_apertures=None)),
                          ("EP", lambda: em.build_optic(scale=5.52 / 5.47, fno=1.78,
                                                       front_stop="plane", internal_stops=True,
                                                       lens_apertures=None))]:
        o, info = builder()
        print(f"\n=== {name} meridional chief + marginal (first-root tracer) ===")
        for f in (0.0, 0.5, 0.7, 0.8, 0.9, 0.95, 1.0):
            for py, label in ((0.0, "chief"), (1.0, "top"), (-1.0, "bottom")):
                # marginal ray: at the stop plane, y = py * EPD/2
                epd = o.paraxial.EPD()
                res = trace_meridional(o, f, start_y=py * epd / 2)
                if res["ok"]:
                    print(f" f={f:.2f} {label:6s}: y_img={res['y_img']:+.3f} "
                          f"r(2,4,7,10,12,14,16)={[round(r['r'],2) for r in res['rows'] if r['surface'] in (2,4,7,10,12,14,16)]}")
                else:
                    print(f" f={f:.2f} {label:6s}: FAIL {res['reason']} "
                          f"last={[(r['surface'],round(r['r'],2)) for r in res['rows'][-3:]]}")
