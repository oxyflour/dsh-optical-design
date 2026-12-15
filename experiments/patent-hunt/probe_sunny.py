"""Probe US20200363611A1 Embodiment 2 raw transcription.

Checks the published first order (f=6.64 mm, Fno=1.87), solves the patent's
SAG51/SAG72 conditions for effective radii of S9/S14, and estimates clear
semi-diameters from a robust-aiming ray envelope.
"""
from __future__ import annotations

import json
import math
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "experiments" / "optimizer"))

from optiland import optic as optiland_optic  # noqa: E402
from optiland.materials.abbe import AbbeMaterial  # noqa: E402
from optiland.physical_apertures.radial import RadialAperture  # noqa: E402
import optiland.backend as be  # noqa: E402

from robust_intersection import install_robust_distance  # noqa: E402

RAW = HERE / "raw" / "us20200363611a1-emb2.json"
ORDERS = list(range(4, 21, 2))


def load():
    return json.loads(RAW.read_text(encoding="utf8"))


def surface_rows(raw):
    rows = []
    for r in raw["surface_data"][:14]:
        i = str(r["surface"])
        a = raw["asphere"][f"S{r['surface']}"]
        rows.append({
            "surface": r["surface"],
            "radius_mm": r["radius_mm"],
            "thickness_mm": r["thickness_mm"],
            "nd": r.get("nd"),
            "vd": r.get("vd"),
            "k": r["k"],
            "A": [a[f"A{o}"] for o in ORDERS],
        })
    return rows


def build(surfaces, epd, semis, stop_offset=0.0, include_filter=None, fields=(0, 0.3, 0.5, 0.7, 0.8, 1.0),
          fov=84.88, wavelength=0.58756):
    o = optiland_optic.Optic()
    o.surfaces.add(index=0, radius=math.inf, thickness=math.inf)
    if stop_offset > 0:
        o.surfaces.add(index=1, radius=math.inf, thickness=stop_offset, material="air", is_stop=True,
                       aperture=RadialAperture(epd / 2 * 1.02))
        base = 2
    else:
        base = 1
    n = len(surfaces)
    for j, r in enumerate(surfaces):
        idx = base + j
        mat = "air" if (r["surface"] % 2 == 0) else AbbeMaterial(r["nd"], r["vd"])
        o.surfaces.add(index=idx, radius=(1 / (1 / r["radius_mm"])), thickness=r["thickness_mm"],
                       material=mat, is_stop=(stop_offset == 0 and j == 0),
                       surface_type="even_asphere", conic=r["k"], coefficients=[0.0] + r["A"],
                       aperture=RadialAperture(semis[j]))
    next_index = base + n
    if include_filter is not None:
        fil = include_filter
        o.surfaces.add(index=next_index, radius=math.inf, thickness=fil["thickness_mm"],
                       material=AbbeMaterial(fil["nd"], fil["vd"]))
        o.surfaces.add(index=next_index + 1, radius=math.inf, thickness=fil["air_to_image_mm"], material="air")
        o.surfaces.add(index=next_index + 2, radius=math.inf, thickness=0.0)
    else:
        o.surfaces.add(index=next_index, radius=math.inf, thickness=0.0)
    o.set_aperture(aperture_type="EPD", value=epd)
    o.wavelengths.add(value=wavelength, is_primary=True)
    if fields:
        o.fields.set_type("angle")
        for f in fields:
            o.fields.add(y=f * fov / 2)
    return o, base


def set_wavelength(o, wl):
    while o.wavelengths.num_wavelengths:
        o.wavelengths.remove(0)
    o.wavelengths.add(value=wl, is_primary=True)


def sag(radius, k, A, r):
    c = 0.0 if radius is None or math.isinf(radius) else 1.0 / radius
    q = 1 - (1 + k) * (c * r) ** 2
    if q < 0:
        return float("nan")
    return c * r * r / (1 + math.sqrt(q)) + sum(a * r ** (4 + 2 * j) for j, a in enumerate(A))


def solve_radius_for_sag(radius, k, A, target, rmax=8.0):
    rs = np.linspace(0.05, rmax, 5000)
    vals = np.array([sag(radius, k, A, r) for r in rs])
    best = None
    for i in range(len(rs) - 1):
        if not (np.isfinite(vals[i]) and np.isfinite(vals[i + 1])):
            continue
        if (vals[i] - target) * (vals[i + 1] - target) <= 0:
            lo, hi = rs[i], rs[i + 1]
            for _ in range(80):
                mid = 0.5 * (lo + hi)
                fm = sag(radius, k, A, mid) - target
                if (sag(radius, k, A, lo) - target) * fm <= 0:
                    hi = mid
                else:
                    lo = mid
            best = 0.5 * (lo + hi)
            break
    return best


def main():
    raw = load()
    be.set_backend("numpy")
    rows = surface_rows(raw)
    inst = raw["stated"]
    epd_raw = inst["f_mm"] / inst["fno"]
    print("EPD implied by f/Fno =", epd_raw)
    o, base = build(rows, epd_raw, [50.0] * 14, stop_offset=-raw["stop"]["table_thickness_mm"],
                    include_filter=raw["filter"], fov=2 * inst["hfov_deg"])
    for wl in (0.58756, 0.555, 0.55, 0.486, 0.656):
        set_wavelength(o, wl)
        print(f"raw wl={wl}: EFL={float(o.paraxial.f2()):.6f} FNO={float(o.paraxial.FNO()):.6f} "
              f"TTL_axial={float(o.paraxial.F2()):.6f}")
    set_wavelength(o, 0.58756)

    # SAG condition values from Table 17 (Embodiment 2)
    a = raw["asphere"]
    for label, s, target in (("SAG51->S9", 9, -0.26), ("SAG72->S14", 14, -1.42)):
        r9 = raw["surface_data"][s - 1]
        A = [a[f"S{s}"][f"A{o}"] for o in ORDERS]
        r_eff = solve_radius_for_sag(r9["radius_mm"], r9["k"], A, target)
        print(f"{label}: target={target} mm -> effective radius={r_eff}")

    # ray envelope with huge apertures, robust aiming
    install_robust_distance(o)
    o.ray_tracer.set_aiming("robust")
    env = np.zeros(o.surfaces.num_surfaces)
    for f in (0.0, 0.3, 0.5, 0.8, 1.0):
        try:
            o.trace(0.0, f, 0.58756, 24)
        except Exception as exc:  # noqa: BLE001
            print("trace fail", f, exc)
            continue
        for idx in range(o.surfaces.num_surfaces):
            x = np.asarray(o.surfaces.x[idx]).ravel()
            y = np.asarray(o.surfaces.y[idx]).ravel()
            r = np.sqrt(x * x + y * y)
            fin = r[np.isfinite(r)]
            if fin.size:
                env[idx] = max(env[idx], float(fin.max()))
    print("envelope per surface (raw, incl stop & filter; surface indices 0=obj,1=stop,2=S1...):")
    for idx, v in enumerate(env):
        print(idx, round(float(v), 4))


if __name__ == "__main__":
    main()
