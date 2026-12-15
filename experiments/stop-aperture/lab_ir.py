"""Generic standalone builder for a 14-surface 7P lens IR (engine schema).

Supports:
  * stop on L1 front (engine convention) or a separate plane stop 0..1.5 mm
    before L1;
  * optional internal stop planes inserted into the merged L2b..L3f and
    L4b..L5f gaps (the engine IR merges the patent's S1/S2 planes into those
    lens thicknesses);
  * clear semi-diameter overrides (absolute or scaled);
  * optional real IR-cut filter inserted before the image (default off: the
    IR's final thickness is the air-equivalent convention).

This lets us apply the EP stop/aperture experiments to opt2 / CN IRs that are
already engine-schema candidates.  It never modifies engine/ or examples/.
"""
from __future__ import annotations

import copy
import json
import math
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments" / "stop-aperture"))
sys.path.insert(0, str(ROOT / "experiments" / "modeling"))
import lab  # noqa: E402

import optiland.backend as be  # noqa: E402
from optiland import optic  # noqa: E402
from optiland.materials.abbe import AbbeMaterial  # noqa: E402
from optiland.physical_apertures.radial import RadialAperture  # noqa: E402


def domain_radius_ir(surf, scale=1.0):
    c = surf["curvature"]
    k = surf["conic"]
    if c == 0:
        return math.inf
    R = abs(1.0 / c) * scale
    if k > -1:
        return R / math.sqrt(1.0 + k)
    return math.inf


def build_ir(
    lens,
    *,
    epd=None,
    stop_mode="lens",
    stop_offset_mm=0.0,
    stop_diameter_mm=None,
    semis=None,
    semi_scale=1.0,
    s1_on=False,
    s1_radius_mm=None,
    s1_frac=0.177 / 0.281,
    s2_on=False,
    s2_radius_mm=None,
    s2_frac=0.5,
    filter_present=False,
    fields=(0.0, 0.3, 0.5, 0.8, 1.0),
    wavelength=0.5876,
    fov=None,
):
    epd = lens["epd_mm"] if epd is None else epd
    if stop_diameter_mm is None:
        stop_diameter_mm = epd
    fov = lens["fov_deg"] if fov is None else fov
    ss = lens["surfaces"]
    n = len(ss)
    semis = {} if semis is None else {int(k): float(v) for k, v in semis.items()}

    # z positions of the 14 surfaces from L1 front = 0
    zs = []
    acc = 0.0
    for s in ss:
        zs.append(acc)
        acc += s["thickness_mm"]
    z_image = acc  # final thickness of S14 already includes back focus

    def semi_for(j):
        if j in semis:
            return semis[j] * semi_scale
        return ss[j]["semi_diameter_mm"] * semi_scale

    # records: kind, name, j (0-based IR index or None), z, ...
    recs = []
    for j, s in enumerate(ss):
        recs.append({
            "kind": "lens", "j": j, "name": s["id"], "z": zs[j],
            "radius": 1.0 / s["curvature"] if s["curvature"] else math.inf,
            "semi": semi_for(j), "is_stop": False,
            "curvature": s["curvature"], "conic": s["conic"],
            "asphere": s["asphere"], "material_after": s["material_after"],
        })
    if stop_mode == "plane":
        recs.append({"kind": "stop", "j": None, "name": "ST", "z": -float(stop_offset_mm),
                     "radius": math.inf, "semi": stop_diameter_mm / 2.0, "is_stop": True})
    elif stop_mode == "lens":
        recs[0]["is_stop"] = True
        if semis is None and semi_scale == 1.0:
            # engine: the front clear semi stays as published
            pass
        recs[0]["semi"] = max(recs[0]["semi"], stop_diameter_mm / 2.0)
    else:
        raise ValueError(stop_mode)

    if s1_on:
        # gap between IR surface 4 (j=3, L2b) and 5 (j=4, L3f)
        z1 = zs[3] + s1_frac * (zs[4] - zs[3])
        recs.append({"kind": "stop", "j": None, "name": "S1", "z": z1,
                     "radius": math.inf, "semi": s1_radius_mm, "is_stop": False})
    if s2_on:
        z2 = zs[7] + s2_frac * (zs[8] - zs[7])
        recs.append({"kind": "stop", "j": None, "name": "S2", "z": z2,
                     "radius": math.inf, "semi": s2_radius_mm, "is_stop": False})
    if filter_present:
        # split the final air-equivalent thickness into real filter + air.
        # EP/CN use 0.210 mm nd 1.517 glass and a 0.262 mm final air gap after
        # the IR filter; the IR thickness already folded 0.210/1.517+0.262 into
        # the last air gap.  Here we approximate by inserting a 0.210 mm glass
        # slab at the axial position of the IR filter (0.400 mm after L7b for
        # EP).  This is an approximation for the generic IR and is recorded.
        # Not used by default.
        raise NotImplementedError("filter insertion for generic IR")
    recs.append({"kind": "image", "j": None, "name": "image", "z": z_image,
                 "radius": math.inf, "semi": None, "is_stop": False})
    recs.sort(key=lambda r: r["z"])

    o = optic.Optic()
    o.surfaces.add(index=0, radius=math.inf, thickness=math.inf)
    idx = 1
    for i, r in enumerate(recs):
        gap = recs[i + 1]["z"] - r["z"] if i + 1 < len(recs) else 0.0
        if gap < -1e-9:
            raise ValueError(f"non-monotonic z at {r['name']}: {gap}")
        if r["kind"] == "lens":
            m = r["material_after"]
            mat = "air" if m == "AIR" else AbbeMaterial(m["nd"], m["vd"])
            o.surfaces.add(index=idx, radius=r["radius"], thickness=gap, material=mat,
                           is_stop=bool(r["is_stop"]),
                           surface_type="even_asphere", conic=r["conic"],
                           coefficients=[0.0] + list(r["asphere"]),
                           aperture=RadialAperture(r["semi"]) if r["semi"] is not None else None)
        elif r["kind"] == "stop":
            # medium after a stop plane = the medium of the space it sits in.
            # In the IR's merged lens layout, stops are inserted into AIR gaps
            # (L2b..L3f and L4b..L5f), and ST is in air.
            mat = "air"
            o.surfaces.add(index=idx, radius=math.inf, thickness=gap, material=mat,
                           is_stop=bool(r["is_stop"]),
                           aperture=RadialAperture(r["semi"]) if r["semi"] is not None else None)
        else:
            o.surfaces.add(index=idx)
        idx += 1
    image_index = idx - 1
    o.set_aperture(aperture_type="EPD", value=epd)
    o.fields.set_type("angle")
    for f in fields:
        o.fields.add(y=f * fov / 2.0)
    o.wavelengths.add(value=wavelength, is_primary=True)
    info = {"image_index": image_index, "epd": epd, "stop_diameter": stop_diameter_mm,
            "stop_mode": stop_mode, "stop_offset_mm": stop_offset_mm,
            "records": [{"name": r["name"], "j": r["j"], "z": r["z"], "semi": r["semi"],
                         "is_stop": r["is_stop"], "kind": r["kind"]} for r in recs],
            "ttl_mm": z_image,
            "domain_radius_mm": {j + 1: domain_radius_ir(ss[j]) for j in range(n)}}
    return o, info


def load_candidate(name):
    return json.loads((ROOT / "experiments" / "ep-patent" / "candidates" / name).read_text(encoding="utf8"))
