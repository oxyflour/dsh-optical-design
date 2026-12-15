"""Independent Optiland model of US11635587B2 Example 1 (scaled to f=5.52).

Data transcribed from the US patent Table 1 / aspheric data (Example 1) and
cross-checked against examples/7p-us11635587b2-ex1-seed.json.  The model keeps
the front aperture stop ST (0.746 mm before L1), the real 0.21 mm IR filter,
and optional lens clear apertures.  The US example has no internal stops.
"""
from __future__ import annotations

import math

# (patent_surface, label, radius, thickness, material, nd, vd)
# Surfaces 2..15 are the seven lenses.  Filter is surfaces 18/19.
ROWS = [
    (2, "L1f", 2.0200, 0.8927, "plastic", 1.544, 55.93),
    (3, "L1b", 6.8631, 0.0606, "AIR", None, None),
    (4, "L2f", 13.7704, 0.3000, "plastic", 1.671, 19.24),
    (5, "L2b", 5.5147, 0.4194, "AIR", None, None),
    (6, "L3f", 12.8088, 0.3037, "plastic", 1.671, 19.24),
    (7, "L3b", 10.9872, 0.2674, "AIR", None, None),
    (8, "L4f", 43.8565, 0.3710, "plastic", 1.544, 55.93),
    (9, "L4b", -29.9920, 0.3436, "AIR", None, None),
    (10, "L5f", None, 0.4133, "plastic", 1.614, 25.59),
    (11, "L5b", None, 0.4815, "AIR", None, None),
    (12, "L6f", 8.0376, 0.5157, "plastic", 1.535, 55.69),
    (13, "L6b", -11.2188, 0.6195, "AIR", None, None),
    (14, "L7f", -18.2021, 0.6402, "plastic", 1.535, 55.69),
    (15, "L7b", 2.4793, 0.4500, "AIR", None, None),
]

# Aspheric data k, A4..A20 by patent surface number.
ASPHE = {
    2: dict(k=-0.189739, A4=-3.403957e-2, A6=1.339093e-1, A8=-2.679514e-1, A10=3.331874e-1,
            A12=-2.630081e-1, A14=1.322542e-1, A16=-4.107038e-2, A18=7.187197e-3, A20=-5.451942e-4),
    3: dict(k=-10.04923, A4=-1.445157e-2, A6=-5.327979e-2, A8=1.790552e-1, A10=-2.637550e-1,
            A12=2.301107e-1, A14=-1.253997e-1, A16=4.240644e-2, A18=-8.223618e-3, A20=6.986180e-4),
    4: dict(k=0.0, A4=-1.943312e-2, A6=-2.849413e-2, A8=1.950621e-1, A10=-3.651538e-1,
            A12=3.859427e-1, A14=-2.486261e-1, A16=9.703402e-2, A18=-2.103989e-2, A20=1.938348e-3),
    5: dict(k=0.0, A4=-9.347567e-3, A6=9.128225e-2, A8=-1.753665e-1, A10=2.619365e-1,
            A12=-2.583123e-1, A14=1.620674e-1, A16=-5.859297e-2, A18=9.911676e-3, A20=-2.350152e-4),
    6: dict(k=0.0, A4=7.131241e-3, A6=-2.891398e-1, A8=1.004019, A10=-2.105216,
            A12=2.754117, A14=-2.266826, A16=1.139700, A18=-3.195175e-1, A20=3.830912e-2),
    7: dict(k=0.0, A4=-5.016306e-2, A6=8.871529e-2, A8=-2.889650e-1, A10=5.424434e-1,
            A12=-6.270030e-1, A14=4.520646e-1, A16=-1.977791e-1, A18=4.807883e-2, A20=-4.973947e-3),
    8: dict(k=0.0, A4=1.076671e-2, A6=-7.765582e-2, A8=1.070230e-1, A10=-9.144181e-2,
            A12=5.049119e-2, A14=-1.727036e-2, A16=3.501469e-3, A18=-3.848544e-4, A20=1.745000e-5),
    9: dict(k=0.0, A4=3.781598e-2, A6=-1.153633e-1, A8=1.334181e-1, A10=-9.872242e-2,
            A12=4.777827e-2, A14=-1.446810e-2, A16=2.618651e-3, A18=-2.587961e-4, A20=1.074579e-5),
    10: dict(k=0.0, A4=6.180126e-2, A6=-1.239703e-1, A8=1.063273e-1, A10=-5.777258e-2,
             A12=2.017964e-2, A14=-4.432580e-3, A16=5.867283e-4, A18=-4.248196e-5, A20=1.284399e-6),
    11: dict(k=0.0, A4=4.191225e-2, A6=-8.074851e-2, A8=5.505381e-2, A10=-2.239962e-2,
             A12=5.878898e-3, A14=-9.888127e-4, A16=1.020781e-4, A18=-5.861663e-6, A20=1.429945e-7),
    12: dict(k=0.0, A4=3.944219e-2, A6=-4.602305e-2, A8=2.158792e-2, A10=-7.092310e-3,
             A12=1.624919e-3, A14=-2.489824e-4, A16=2.384480e-5, A18=-1.269815e-6, A20=2.843021e-8),
    13: dict(k=0.0, A4=3.790054e-2, A6=-2.833472e-2, A8=1.178912e-2, A10=-2.966539e-3,
             A12=4.617888e-4, A14=-4.482551e-5, A16=2.610423e-6, A18=-8.171509e-8, A20=1.023464e-9),
    14: dict(k=0.0, A4=-1.094890e-1, A6=3.113214e-2, A8=-1.666118e-3, A10=-7.889285e-4,
             A12=1.911197e-4, A14=-2.012228e-5, A16=1.153222e-6, A18=-3.510512e-8, A20=4.461858e-10),
    15: dict(k=-10.73273, A4=-5.443553e-2, A6=1.641538e-2, A8=-2.967208e-3, A10=3.437877e-4,
             A12=-2.780548e-5, A14=1.621601e-6, A16=-6.847407e-8, A18=1.937668e-9, A20=-2.683160e-11),
}


def build_optic(scale=5.52 / 5.99, *, front_stop="plane", lens_apertures=None,
                filter_present=True, stop_diameter=None, empty_aperture_radius=8.0):
    import optiland.backend as be  # noqa: F401
    from optiland import optic
    from optiland.materials.abbe import AbbeMaterial
    from optiland.physical_apertures.radial import RadialAperture

    if stop_diameter is None:
        stop_diameter = (5.99 / 1.85) * scale
    o = optic.Optic()
    o.surfaces.add(index=0, radius=math.inf, thickness=math.inf)
    idx = 1
    if front_stop == "plane":
        o.surfaces.add(index=idx, radius=math.inf, thickness=0.7460 * scale, material="air",
                       is_stop=True, aperture=RadialAperture(stop_diameter / 2),
                       comment="ST (US Ex1, 0.746 mm before L1)")
        idx += 1
    elif front_stop != "lens_surface":
        raise ValueError("front_stop must be 'plane' or 'lens_surface'")

    rows = {r[0]: r for r in ROWS}
    seed_sds = None
    if lens_apertures == "seed":
        import json
        import pathlib
        root = pathlib.Path(__file__).resolve().parents[2]
        seed = json.loads((root / "examples/7p-us11635587b2-ex1-seed.json").read_text(encoding="utf8"))
        seed_sds = [s["semi_diameter_mm"] for s in seed["surfaces"]]

    for s in range(2, 16):
        _, label, R, d, mat, nd, vd = rows[s]
        material = "air" if mat == "AIR" else AbbeMaterial(nd, vd)
        asp = ASPHE[s]
        kwargs = dict(index=idx, radius=R * scale if R else math.inf,
                      thickness=d * scale, material=material,
                      surface_type="even_asphere", conic=asp["k"],
                      coefficients=[0.0] + [asp.get(f"A{n}", 0.0) * scale ** (1 - n)
                                            for n in range(4, 22, 2)])
        if s == 2 and front_stop == "lens_surface":
            kwargs["is_stop"] = True
            kwargs["aperture"] = RadialAperture(stop_diameter / 2)
        elif lens_apertures == "seed":
            kwargs["aperture"] = RadialAperture(seed_sds[s - 2])
        elif lens_apertures == "large":
            kwargs["aperture"] = RadialAperture(empty_aperture_radius * scale)
        elif lens_apertures is None:
            pass
        else:
            raise ValueError("unknown lens_apertures mode")
        o.surfaces.add(**kwargs)
        idx += 1

    if filter_present:
        o.surfaces.add(index=idx, radius=math.inf, thickness=0.2100 * scale,
                       material=AbbeMaterial(1.517, 64.2), comment="filter front")
        idx += 1
        o.surfaces.add(index=idx, radius=math.inf, thickness=0.4189 * scale,
                       material="air", comment="filter back")
        idx += 1

    o.surfaces.add(index=idx)
    image_index = idx
    o.set_aperture(aperture_type="EPD", value=stop_diameter)
    o.fields.set_type("angle")
    for f in (0, 0.3, 0.5, 0.7, 1.0):
        o.fields.add(y=f * 42.5)
    o.wavelengths.add(value=0.5876, is_primary=True)
    return o, {"image_index": image_index, "stop_index": 1 if front_stop == "plane" else 1,
               "scale": scale, "stop_diameter": stop_diameter}
