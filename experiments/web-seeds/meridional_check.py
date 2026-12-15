"""Independent 2D meridional ray trace for CN114721126A Emb2 (cross-check).

Trace from an on-axis collimated ray at height h.  Refractive indices use nd
(587.56 nm).  The filter is included as a plane-parallel plate.
"""
import json
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
raw = json.loads((ROOT / "experiments/web-seeds/raw/cn114721126a-emb2.json").read_text(encoding="utf8"))

surf = []
for row in raw["surface_data"]:
    i = row["surface"]
    surf.append({
        "R": row["radius_mm"], "t": row["thickness_mm"],
        "nd": row.get("nd"), "k": raw["asphere"]["k"][str(i)],
        "A": [raw["asphere"][f"A{o}"][str(i)] for o in range(4, 21, 2)],
    })
FT = raw["filter"]["thickness_mm"]
FN = raw["filter"]["nd"]
FA = raw["filter"]["air_to_image_mm"]


def sag(s, y):
    r = abs(y)
    c = 1.0 / s["R"]
    q = 1 - (1 + s["k"]) * (c * r) ** 2
    if q < 0:
        raise ValueError("q<0")
    z = c * r * r / (1 + math.sqrt(q))
    for n, a in enumerate(s["A"], start=4):
        z += a * r ** n
    return z


def dsag(s, y):
    r = abs(y)
    q = 1 - (1 + s["k"]) * (1.0 / s["R"] * r) ** 2
    if q < 0:
        raise ValueError("q<0")
    c = 1.0 / s["R"]
    dz = c * r / math.sqrt(q)
    for n, a in enumerate(s["A"], start=4):
        dz += n * a * r ** (n - 1)
    return dz if y >= 0 else -dz


def norm(v):
    m = math.hypot(*v)
    return (v[0] / m, v[1] / m)


def refract(d, N, n1, n2):
    ci = -(d[0] * N[0] + d[1] * N[1])
    if ci < 0:
        N = (-N[0], -N[1])
        ci = -ci
    eta = n1 / n2
    ct2 = 1 - eta * eta * (1 - ci * ci)
    if ct2 < 0:
        raise ValueError("TIR")
    ct = math.sqrt(ct2)
    v = (eta * d[0] + (eta * ci - ct) * N[0], eta * d[1] + (eta * ci - ct) * N[1])
    return norm(v)


def hit_asphere(y, z, d, z_vertex, s):
    """Find intersection of ray (y,z)+t*d with z=z_vertex+sag(y)."""
    if abs(d[0]) < 1e-14:
        return y, z_vertex + sag(s, y)
    yy = y
    for _ in range(80):
        t = (yy - y) / d[0]
        ray_z = z + t * d[1]
        f = ray_z - (z_vertex + sag(s, yy))
        fp = d[1] / d[0] - dsag(s, yy)
        step = f / fp
        yy -= step
        if abs(step) < 1e-13:
            break
    t = (yy - y) / d[0]
    return yy, z + t * d[1]


def trace(start_y, n_start=1.0, n_value=1.545):
    """Trace a meridional ray. n_value unused; nd taken per surface."""
    y, z = start_y, 0.0
    d = (0.0, 1.0)
    n = 1.0
    z_vertex = 0.0
    y_hist = []
    for idx, s in enumerate(surf, start=1):
        n2 = 1.0 if idx % 2 == 0 else s["nd"]
        y, z = hit_asphere(y, z, d, z_vertex, s)
        y_hist.append((idx, y, z))
        sl = dsag(s, y)
        N = norm((sl, -1.0))
        d = refract(d, N, n, n2)
        n = n2
        z_vertex += s["t"]
    # filter front/back planes at z_vertex and z_vertex+FT
    for k in range(2):
        if k == 0:
            z_plane, n2 = z_vertex, FN
        else:
            z_plane, n2 = z_vertex + FT, 1.0
        t = (z_plane - z) / d[1]
        y = y + t * d[0]
        z = z_plane
        d = refract(d, (0.0, -1.0), n, n2)
        n = n2
    n = 1.0
    z_img = z_vertex + FT + FA
    t = (z_img - z) / d[1]
    y_img = y + t * d[0]
    return y_img, y_hist


if __name__ == "__main__":
    for start in [0.25, 0.5, 0.9, 0.95, 1.0, 1.49]:
        try:
            yimg, hist = trace(start)
            print(f"height {start:5.2f} mm -> image y {yimg*1000:9.2f} um")
        except Exception as exc:  # noqa: BLE001
            print(f"height {start:5.2f} ERR {exc}")
