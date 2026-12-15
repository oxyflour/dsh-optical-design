"""Faithful standalone Optiland model of EP4546026A2 (Corephotonics, 7P).

Conventions:
  * Patent Table 1 surfaces 1..21 (1 = front aperture stop plane, 2..18 lens
    surfaces, 19/20 IR filter, 21 image).
  * Q-type (QT1) aspheres: k=0 (the patent lists no k), R_norm as given, Qcon
    coefficients A4..A20 mapped to a0..a8 (validated against Table 3A for the
    L7 front surface).
  * The stop plane is 0.908 mm in front of L1 front (the A.S row's -0.908
    thickness); L1 front -> image thickness sums to 7.302 mm (patent TTL/EFL
    = 1.0818, matching the AA3 < 1.083 condition).
  * All clear semi-diameters come from the patent's Aperture Radius (D/2)
    column, scaled uniformly.
"""
from __future__ import annotations

import json
import math
import pathlib
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in (ROOT / "engine", ROOT / "experiments" / "modeling",
          ROOT / "experiments" / "optimizer"):
    sys.path.insert(0, str(p))

from qcon import qcon_coeffs, qcon_even_coeffs  # noqa: E402

RAW = json.loads((HERE / "raw" / "ep4546026a2.json").read_text(encoding="utf8"))
STOP_OFFSET = 0.908
STOP_SURFACE = 1


def qcon_even_for(sid):
    asp = RAW["aspheres"][str(sid)]
    a = [asp.get(f"A{n}", 0.0) for n in range(4, 21, 2)]
    return qcon_even_coeffs(a, asp["R_norm"])


def qcon_sag(sid, r_mm):
    """Evaluate the Qcon sag exactly (for validation)."""
    asp = RAW["aspheres"][str(sid)]
    row = {s["id"]: s for s in RAW["surfaces"]}[sid]
    c = 1.0 / row["R"]
    u = r_mm / asp["R_norm"]
    x = u * u
    qs = qcon_coeffs(8)
    s = 0.0
    for n in range(9):
        a = asp.get(f"A{4 + 2 * n}", 0.0)
        qt = sum(coef * x ** i for i, coef in enumerate(qs[n]))
        s += a * qt
    return c * r_mm * r_mm / (1.0 + math.sqrt(max(1e-12, 1 - c * c * r_mm * r_mm))) + (u ** 4) * s


def build_optic(scale, stop_semidiameter, hfov_deg, fields=(0.0, 0.3, 0.5, 0.7, 1.0),
                wavelengths=(0.55,), robust=False, image_air_shift_mm=0.0):
    import optiland.backend as be  # noqa: F401
    from optiland import optic
    from optiland.materials.abbe import AbbeMaterial
    from optiland.physical_apertures.radial import RadialAperture
    from optiland.wavefront import Wavefront  # noqa: F401

    o = optic.Optic()
    o.surfaces.add(index=0, radius=math.inf, thickness=math.inf)
    # Front aperture stop, 0.908 mm in front of L1 front.
    o.surfaces.add(
        index=1, radius=math.inf, thickness=STOP_OFFSET * scale,
        material="air", is_stop=True,
        aperture=RadialAperture(stop_semidiameter),
        comment="A.S (patent surface 1) 0.908 mm before L1",
    )
    idx = 2
    rows = {r["id"]: r for r in RAW["surfaces"]}
    for sid in range(2, 22):
        row = rows[sid]
        t = row["t"] if row["t"] is not None else 0.0
        if sid == 21:
            # Image plane; no physical aperture here (target IH is a config).
            o.surfaces.add(index=idx, radius=math.inf, thickness=0.0,
                           material="air", comment="image")
            break
        material = "air" if row["nd"] is None else AbbeMaterial(row["nd"], row["vd"])
        t_scaled = t * scale
        if sid == 20:
            t_scaled += image_air_shift_mm
        kwargs = dict(
            index=idx,
            radius=math.inf if row["R"] is None else row["R"] * scale,
            thickness=t_scaled,
            material=material,
            aperture=RadialAperture(row["ap"] * scale),
            comment=f"patent S{sid} {row['label']}",
        )
        if str(sid) in RAW["aspheres"]:
            coeffs = qcon_even_for(sid)
            # scale A_{2n}: A -> A * s^(1-2n), n starts at 2 (A4)
            coeffs = [c * scale ** (1 - (4 + 2 * k)) for k, c in enumerate(coeffs)]
            kwargs.update(
                surface_type="even_asphere", conic=0.0,
                coefficients=[0.0] + coeffs,
            )
        else:
            kwargs["surface_type"] = "standard"
        o.surfaces.add(**kwargs)
        idx += 1

    o.set_aperture(aperture_type="EPD", value=2.0 * stop_semidiameter)
    o.fields.set_type("angle")
    for f in fields:
        o.fields.add(y=f * hfov_deg)
    for i, wl in enumerate(wavelengths):
        o.wavelengths.add(value=float(wl), is_primary=(i == 0))
    o.ray_tracer.set_aiming("robust", max_iter=50, tol=1e-6)
    if robust:
        from live_mtf import install_robust_intersection
        install_robust_intersection(o)
    return o


def scalar(v):
    if hasattr(v, "detach"):
        v = v.detach().cpu()
    if hasattr(v, "item"):
        v = v.item()
    return float(v)


if __name__ == "__main__":
    # 1. Validate Qcon sag for L7 front (S17) against Table 3A at a few radii.
    print("Qcon sag validation, S17:")
    for u, ref in [(0.34, -0.461), (0.5, -0.992), (0.68, -1.4317), (0.85, -1.5964)]:
        print(f"  u={u}: calc={qcon_sag(17, u * 4.500):.4f} table={ref}")
    # 2. Native (patent) EFL, F/#.
    s_native = 1.0
    o = build_optic(s_native, stop_semidiameter=1.880, hfov_deg=41.0,
                    wavelengths=(0.5876,))
    print("native EFL", scalar(o.paraxial.f2()), "FNO", scalar(o.paraxial.FNO()))
    # 3. Scale to target EFL at 587.6 nm.
    s = 5.52 / scalar(o.paraxial.f2())
    o2 = build_optic(s, stop_semidiameter=5.52 / 1.85 / 2.0, hfov_deg=42.5,
                     wavelengths=(0.55, 0.588, 0.5876))
    print("scale", s, "scaled EFL", scalar(o2.paraxial.f2()),
          "FNO", scalar(o2.paraxial.FNO()))
    print("surface thickness sum (L1 front->image):",
          sum(r["t"] for r in RAW["surfaces"] if 2 <= r["id"] <= 20) * s)
    print("surface thickness sum (stop->image):",
          STOP_OFFSET * s + sum(r["t"] for r in RAW["surfaces"] if 2 <= r["id"] <= 20) * s)
