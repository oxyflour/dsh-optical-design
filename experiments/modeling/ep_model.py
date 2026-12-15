"""Independent Optiland model of EP4148478B1 Embodiment 2.

Patent data transcribed from Table 3 / Table 4 of EP4148478B1 (see
experiments/modeling/patent_text.txt).  The model keeps every surface from the
patent, including the front aperture stop ST, the two internal stops S1/S2,
the 0.21 mm IR filter (nd=1.517, vd=64.2), and (optionally) lens clear
apertures.  Nothing here touches engine/, examples/ or the running service.

Conventions (all lengths mm):
  * "patent" scale: f=5.47, Fno=1.78, HFOV=42.5 deg.
  * Optiland surface index: 0=object, 1=ST, 2..17=lens surfaces 2..17 of the
    patent table, 18..19=filter, 20=image.
  * Patent surface numbers equal Optiland indices here (0..20).
  * Thickness on a surface is the signed distance to the next surface.
    The patent's S2 plane is 0.118 mm in front of the L4 image-side vertex
    (t10=-0.118), which is legitimate because the stop radius (2.005) is
    larger than the L4 clear aperture; the total L4(back)->L5(front) air gap
    is -0.118+0.575=0.457.
"""
from __future__ import annotations

import math

import numpy as np

# Patent Table 3 (curvature radius, thickness, material, nd, vd).  Stop planes
# are represented by radius=None.  "material" is the material AFTER the
# surface (between this surface and the next).
# Each row: (patent_surface, label, radius, thickness, material, nd, vd)
PATENT_ROWS = [
    (1, "ST", None, -0.586, "AIR", None, None),
    (2, "L1f", 2.2133, 0.787, "plastic", 1.545, 56.1),
    (3, "L1b", 7.8467, 0.188, "AIR", None, None),
    (4, "L2f", 17.5862, 0.250, "plastic", 1.669, 19.5),
    (5, "L2b", 5.7700, 0.177, "AIR", None, None),
    (6, "S1", None, 0.104, "AIR", None, None),
    (7, "L3f", 8.0215, 0.437, "plastic", 1.544, 56.0),
    (8, "L3b", 39.3359, 0.357, "AIR", None, None),
    (9, "L4f", -20.2711, 0.320, "plastic", 1.669, 19.5),
    (10, "L4b", -89.3315, -0.118, "AIR", None, None),
    (11, "S2", None, 0.575, "AIR", None, None),
    (12, "L5f", -5.9072, 0.571, "plastic", 1.544, 56.0),
    (13, "L5b", -2.2589, 0.079, "AIR", None, None),
    (14, "L6f", 4.3659, 0.460, "plastic", 1.544, 56.0),
    (15, "L6b", 3.5252, 0.980, "AIR", None, None),
    (16, "L7f", -5.3846, 0.502, "plastic", 1.534, 56.0),
    (17, "L7b", 3.9474, 0.400, "AIR", None, None),
    (18, "FILTf", None, 0.210, "glass", 1.517, 64.2),
    (19, "FILTb", None, 0.262, "AIR", None, None),
]

# Patent Table 4: k and A4..A30 by patent surface number.  Missing terms are
# zero.  The second table of Table 4 (surfaces 8,9,10,12,13) and the third
# table (14,15,16,17) are merged here.
ASPHE = {
    2: {"k": 0.137277, "A4": 1.234039231e-3, "A6": -6.473681636e-3, "A8": 1.133378204e-2,
        "A10": -9.392319142e-3, "A12": 3.792176082e-3, "A14": -6.292653925e-4},
    3: {"k": 3.84522, "A4": -2.104610909e-2, "A6": 1.225595392e-2, "A8": -9.744999622e-4,
        "A10": -5.018294273e-3, "A12": 3.411101276e-3, "A14": -8.618007675e-4,
        "A16": 5.173995784e-5},
    4: {"k": 94.7611, "A4": -6.449983813e-2, "A6": 8.270002855e-2, "A8": -6.932986824e-2,
        "A10": 4.859072648e-2, "A12": -2.496231013e-2, "A14": 7.954255974e-3,
        "A16": -1.103116777e-3},
    5: {"k": 4.84260, "A4": -5.765899626e-2, "A6": 5.905345825e-2, "A8": -6.483535895e-3,
        "A10": -3.573185198e-2, "A12": 3.805196895e-2, "A14": -1.663773518e-2,
        "A16": 2.920864138e-3},
    7: {"k": -85.1358, "A4": -2.974078130e-2, "A6": -1.362555596e-2, "A8": 3.192930098e-2,
        "A10": -5.317743834e-2, "A12": 4.196571368e-2, "A14": -1.730590098e-2,
        "A16": 2.967438525e-3},
    8: {"k": -59.6950, "A4": -5.298118802e-2, "A6": 2.816875086e-2, "A8": -6.340680986e-2,
        "A10": 6.934414237e-2, "A12": -4.562934021e-2, "A14": 1.601300135e-2,
        "A16": -2.302212165e-3},
    9: {"k": -98.7094, "A4": -1.268998994e-1, "A6": 1.817910613e-1, "A8": -4.483114824e-1,
        "A10": 6.972182385e-1, "A12": -6.944912399e-1, "A14": 4.450118379e-1,
        "A16": -1.767161106e-1, "A18": 3.951692537e-2, "A20": -3.803056806e-3},
    10: {"k": -77.9427, "A4": -1.022960477e-1, "A6": 1.180264481e-1, "A8": -2.138441477e-1,
         "A10": 2.473172120e-1, "A12": -1.832514633e-1, "A14": 8.841619582e-2,
         "A16": -2.672469897e-2, "A18": 4.570737141e-3, "A20": -3.352032374e-4},
    12: {"k": -28.5756, "A4": -2.233483451e-2, "A6": 6.323987718e-2, "A8": -8.957530424e-2,
         "A10": 6.400533623e-2, "A12": -2.951105493e-2, "A14": 9.325533749e-3,
         "A16": -1.966344375e-3, "A18": 2.460003920e-4, "A20": -1.352269411e-5},
    13: {"k": -11.4537, "A4": -2.020965430e-2, "A6": 9.810200971e-3, "A8": -1.704253641e-2,
         "A10": 1.341538682e-2, "A12": -6.135699491e-3, "A14": 1.780772985e-3,
         "A16": -3.239968263e-4, "A18": 3.550480553e-5, "A20": -2.156976556e-6,
         "A22": 5.686351548e-8},
    14: {"k": 3.83500e-2, "A4": 5.535194778e-2, "A6": -6.763730331e-2, "A8": 7.248025572e-3,
         "A10": 1.894008138e-2, "A12": -1.556355052e-2, "A14": 6.664916754e-3,
         "A16": -1.828218699e-3, "A18": 3.316581074e-4, "A20": -3.921005335e-5,
         "A22": 2.883714652e-6, "A24": -1.190248757e-7, "A26": 2.092679154e-9},
    15: {"k": 0.0, "A4": -1.924069437e-2, "A6": 3.996869597e-2, "A8": -8.169489867e-2,
         "A10": 6.783086603e-2, "A12": -3.431531778e-2, "A14": 1.174788752e-2,
         "A16": -2.818313321e-3, "A18": 4.771274269e-4, "A20": -5.636555272e-5,
         "A22": 4.499328994e-6, "A24": -2.262595837e-7, "A26": 6.020300876e-9,
         "A28": -3.355230433e-11, "A30": -1.332092763e-12},
    16: {"k": -0.655802, "A4": -9.582262737e-2, "A6": 8.015756496e-2, "A8": -5.188593378e-2,
         "A10": 1.973652859e-2, "A12": -4.474447451e-3, "A14": 6.224341879e-4,
         "A16": -4.944831494e-5, "A18": 1.073442901e-6, "A20": 2.242770334e-7,
         "A22": -2.913712488e-8, "A24": 1.789998085e-9, "A26": -6.403194837e-11,
         "A28": 1.282792866e-12, "A30": -1.119798679e-14},
    17: {"k": -13.5363, "A4": -9.255466405e-2, "A6": 6.794095349e-2, "A8": -3.718680875e-2,
         "A10": 1.318690718e-2, "A12": -3.133036681e-3, "A14": 5.185105885e-4,
         "A16": -6.081342836e-5, "A18": 5.026520357e-6, "A20": -2.830263022e-7,
         "A22": 9.886225175e-9, "A24": -1.490512286e-10, "A26": -2.634264319e-12,
         "A28": 1.490059983e-13, "A30": -1.862237359e-15},
}


def asphere_list(asp):
    """Return 14 coefficients A4..A30 (zero-filled)."""
    return [asp.get(f"A{n}", 0.0) for n in range(4, 32, 2)]


def build_optic(
    scale=1.0,
    stop_diameter=None,
    *,
    front_stop="plane",
    internal_stops=True,
    lens_apertures=None,
    filter_present=True,
    fno=None,
    empty_aperture_radius=None,
    add_lens_apertures=True,
):
    """Build an Optiland Optic for EP Emb2.

    Parameters
    ----------
    scale : float
        Uniform geometric scale (lengths x scale, curvatures / scale, A_n x
        scale^(1-n)).
    stop_diameter : float, optional
        Front stop diameter in *unscaled* patent units.  If None, derive from
        fno (patent frame): 5.47/fno.  Ignored if fno is also given.
    front_stop : {"plane", "lens_surface"}
        "plane" places ST on a real plane 0.586 mm before L1 (patent-faithful).
        "lens_surface" reproduces the current seed approximation (stop on L1
        front, ST offset dropped).
    internal_stops : bool
        Keep the S1/S2 planes and their effective radii.
    lens_apertures : {"seed", "large", "estimated", None}
        "seed" uses the semi-diameters in the existing seed JSON.
        "large" uses empty_aperture_radius (no vignetting at lens surfaces).
        "estimated" uses the measured footprint from a no-clip trace; the
        caller supplies a mapping via `aperture_map` through set_lens_apertures.
        None means no physical aperture on lens surfaces.
    filter_present : bool
        Keep the real 0.21 mm glass filter.  If False the seed's air-equivalent
        back focus convention is used (L7b thickness becomes air-equivalent
        distance).
    fno : float, optional
        If given, stop diameter = (5.47*scale)/fno.  This is the patent-frame
        F-number that the unscaled system would have at this stop.  For a
        target-F/1.85 variant of the scaled system use fno=1.85 with scale set
        so f=5.52.
    """
    import optiland.backend as be  # noqa: F401  (backend must be initialized)
    from optiland import optic
    from optiland.materials.abbe import AbbeMaterial
    from optiland.physical_apertures.radial import RadialAperture

    if fno is not None:
        stop_diameter = (5.47 * scale) / fno
    if stop_diameter is None:
        stop_diameter = 5.47 / 1.78
    stop_diameter_used = stop_diameter * scale if fno is None else stop_diameter
    # For fno != patent Fno, stop_diameter above is already in the scaled frame
    # because 5.47*scale/fno is a length.
    if fno is not None:
        stop_diameter_used = stop_diameter

    o = optic.Optic()
    o.surfaces.add(index=0, radius=math.inf, thickness=math.inf)

    lens_sds = []
    if lens_apertures == "seed":
        import json
        import pathlib

        root = pathlib.Path(__file__).resolve().parents[2]
        seed = json.loads((root / "examples/7p-ep4148478b1-emb2-seed.json").read_text(encoding="utf8"))
        # seed surfaces 1..14 -> patent lens surfaces 2,3,4,5,7,8,9,10,12,13,14,15,16,17
        # (patent surfaces 6 and 11 are the internal stops).
        lens_sds = [s["semi_diameter_mm"] for s in seed["surfaces"]]
        seed_index_by_patent = {
            2: 0, 3: 1, 4: 2, 5: 3, 7: 4, 8: 5, 9: 6, 10: 7,
            12: 8, 13: 9, 14: 10, 15: 11, 16: 12, 17: 13,
        }

    # Order of optical surfaces.  We insert ST at index 1 when asked.
    idx = 1
    stop_index = None
    if front_stop == "plane":
        o.surfaces.add(
            index=idx,
            radius=math.inf,
            thickness=0.586 * scale,
            material="air",
            is_stop=True,
            aperture=RadialAperture(stop_diameter_used / 2),
            comment="ST (patent surface 1, 0.586 mm before L1)",
        )
        stop_index = idx
        idx += 1
    elif front_stop != "lens_surface":
        raise ValueError("front_stop must be 'plane' or 'lens_surface'")

    # Build all patent surfaces 2..17 (lenses and internal stops).
    row_by_surface = {r[0]: r for r in PATENT_ROWS}
    for s in range(2, 18):
        _, label, radius, thick, mat, nd, vd = row_by_surface[s]
        t = thick * scale
        # Filter omission changes only the final thickness of L7b.
        if s == 17 and not filter_present:
            # L7b -> image: 0.400 + 0.210/1.517 + 0.262 (air-equivalent),
            # versus the real 0.400 + 0.210 + 0.262.
            t = (0.400 + 0.210 / 1.517 + 0.262) * scale
        material = "air" if mat == "AIR" else AbbeMaterial(nd, vd)
        kwargs = dict(index=idx, radius=radius * scale if radius else math.inf,
                      thickness=t, material=material)
        if s == 2 and front_stop == "lens_surface":
            # Seed approximation: stop at the first refracting surface.
            kwargs["is_stop"] = True
            kwargs["aperture"] = RadialAperture(stop_diameter_used / 2)
            stop_index = idx
        elif s in (6, 11):
            # Internal stop planes.  Their effective radii are published.
            if internal_stops:
                r = 1.290 if s == 6 else 2.005
                kwargs["aperture"] = RadialAperture(r * scale)
            kwargs["comment"] = f"{label} internal stop"
        else:
            # Lens surface.  Attach a clear aperture unless explicitly disabled.
            if add_lens_apertures:
                if lens_apertures == "large":
                    sd = (empty_aperture_radius or 8.0) * scale
                    kwargs["aperture"] = RadialAperture(sd)
                elif lens_apertures == "seed":
                    sd = lens_sds[seed_index_by_patent[s]]
                    kwargs["aperture"] = RadialAperture(sd)
                elif lens_apertures is None:
                    pass
                else:
                    raise ValueError("unknown lens_apertures mode")
            if s not in ASPHE:
                raise ValueError(f"no aspheric data for patent surface {s}")
        if s in ASPHE:
            asp = ASPHE[s]
            # Scale coefficients: A_n -> A_n * scale^(1-n)
            coeffs = []
            for n in range(4, 32, 2):
                a = asp.get(f"A{n}", 0.0)
                coeffs.append(a * scale ** (1 - n))
            kwargs["surface_type"] = "even_asphere"
            kwargs["conic"] = asp["k"]
            # Optiland's first coefficient multiplies r^2 (A2).  Our list starts
            # at A4, so prepend the A2=0 entry exactly as engine/backends.py does.
            kwargs["coefficients"] = [0.0] + coeffs
        else:
            # Planes (including internal stops) use a flat standard surface.
            kwargs["radius"] = math.inf
        o.surfaces.add(**kwargs)
        idx += 1

    # Filter (patent surfaces 18, 19) if requested.
    if filter_present:
        # Surface 18: filter front, glass after.
        o.surfaces.add(
            index=idx, radius=math.inf, thickness=0.210 * scale,
            material=AbbeMaterial(1.517, 64.2), comment="filter front",
        )
        idx += 1
        # Surface 19: filter back, air after.
        o.surfaces.add(
            index=idx, radius=math.inf, thickness=0.262 * scale,
            material="air", comment="filter back",
        )
        idx += 1

    # Image surface.
    o.surfaces.add(index=idx)
    image_index = idx

    # System aperture: if ST is a real plane, EPD at that plane equals its
    # diameter; for the lens_surface approximation it is the seed convention.
    if front_stop == "plane":
        # Use EPD referenced to the entrance pupil (ST plane).  The stop plane
        # has no optics before it, so EPD equals the stop diameter.
        o.set_aperture(aperture_type="EPD", value=stop_diameter_used)
    else:
        o.set_aperture(aperture_type="EPD", value=stop_diameter_used)

    o.fields.set_type("angle")
    for f in (0, 0.3, 0.5, 0.7, 1.0):
        o.fields.add(y=f * 42.5)
    o.wavelengths.add(value=0.5876, is_primary=True)
    return o, {
        "image_index": image_index,
        "stop_index": stop_index,
        "scale": scale,
        "stop_diameter": stop_diameter_used,
    }


def set_lens_apertures(o, radii_by_patent_surface, scale=1.0):
    """Attach RadialAperture to selected lens surfaces by patent surface number.

    The Optiland index equals the patent surface number in this model layout
    even with the ST plane, because ST occupies index 1 and patent surface 2
    is L1 front at index 2.
    """
    from optiland.physical_apertures.radial import RadialAperture

    for s, r in radii_by_patent_surface.items():
        o.surfaces[s].aperture = RadialAperture(r * scale)


def trace_fields(o, fields=(0, 0.3, 0.5, 0.7, 1.0), wavelength=0.5876, num_rays=32):
    """Trace fields and return per-surface diagnostics (finite/NaN/clip)."""
    out = {}
    for f in fields:
        rays = o.trace(0.0, f, wavelength, num_rays=num_rays)
        rows = []
        for i in range(len(o.surfaces)):
            x = np.asarray(o.surfaces.x[i]).ravel()
            y = np.asarray(o.surfaces.y[i]).ravel()
            r = np.hypot(x, y)
            inten = np.asarray(o.surfaces.intensity[i]).ravel()
            rows.append({
                "surface": i,
                "n": int(r.size),
                "nan": int(np.sum(~np.isfinite(r))),
                "clipped": int(np.sum(inten == 0)),
                "max_r_finite": float(np.nanmax(r)) if np.isfinite(r).any() else None,
            })
        out[f] = rows
    return out


if __name__ == "__main__":
    import warnings

    warnings.filterwarnings("ignore")
    for mode in ("large", "seed", None):
        o, info = build_optic(scale=5.52 / 5.47, stop_diameter=None, fno=1.78,
                              lens_apertures=mode, empty_aperture_radius=8.0)
        print(f"--- lens_apertures={mode}, info={info} ---")
        diag = trace_fields(o, num_rays=5)
        for f, rows in diag.items():
            bad = [(r["surface"], r["nan"]) for r in rows if r["nan"]]
            print(f"f={f}: bad={bad[:8]}")
