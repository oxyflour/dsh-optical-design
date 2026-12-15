"""Standalone multi-stop Optiland lab for EP4148478B1 embodiments.

Engine v0.1 IR only supports an aperture stop at the first refracting surface.
This module builds the patent's full system with:
  * front aperture stop ST at its published offset (and variants),
  * internal stops S1 (between L2/L3) and S2 (between/inside L4/L5),
  * real-ray spot and sampled MTF on the exact optical prescription.

Nothing here modifies the shared engine, examples or library.
"""
import copy
import json
import math
import pathlib

import optiland.backend as be
from optiland import optic
from optiland.materials.abbe import AbbeMaterial
from optiland.physical_apertures.radial import RadialAperture

ROOT = pathlib.Path(__file__).resolve().parent
TARGET = {
    "efl_mm": 5.52,
    "f_number": 1.85,
    "image_height_mm": 5.16,
    "fov_deg": 85.0,
    "ttl_mm": 7.0,
    "mtf": {0.0: 0.83, 0.3: 0.79, 0.5: 0.72, 0.8: 0.66},
    "mtf_frequency": "Ny/4",
    "pixel_pitch_um": 1.0,
    "wavelengths_um": [0.486, 0.588, 0.656],
}
EPD_TARGET = TARGET["efl_mm"] / TARGET["f_number"]

# Patent surface roles. Internal stops are table surfaces 6 and 11 (when present).
STOP1_SURFACE = 6
STOP2_SURFACE = 11


def load_examples(path=None):
    path = pathlib.Path(path) if path else ROOT / "patent_examples.json"
    return json.loads(path.read_text(encoding="utf8"))


def get_example(emb, path=None):
    data = load_examples(path)
    for ex in data["examples"]:
        if ex["embodiment"] == emb:
            return ex
    raise KeyError(emb)


def _mat(material, nd, vd):
    if material in ("Plastic", "Glass"):
        return {"nd": float(nd), "vd": float(vd), "label": material}
    return "AIR"


def l1_front_surface(ex):
    return min(s["surface"] for s in ex["surfaces"] if s["label"].startswith("Lens "))


def image_surface(ex):
    return max(s["surface"] for s in ex["surfaces"])


def filter_surface(ex):
    for s in ex["surfaces"]:
        if s["label"] == "Filter":
            return s["surface"]
    return None


def surface_rows(ex):
    """Return patent table rows 1..image-1 with axial z measured from L1 front.

    Works for both the 20-surface embodiments (with S2) and the 19-surface
    embodiments (Emb4/Emb7, one internal stop only).
    """
    rows = {s["surface"]: s for s in ex["surfaces"]}
    first = l1_front_surface(ex)
    image = image_surface(ex)
    z = {}
    acc = 0.0
    for k in range(first, image):
        z[k] = acc
        acc += rows[k]["thickness_mm"]
    z[1] = -abs(rows[1]["thickness_mm"])  # aperture stop is in front of L1
    z[image] = acc
    out = []
    for k in range(1, image):
        r = rows[k]
        out.append({"patent_surface": k, "z": z[k], **r})
    return out, z


def media_layout(ex):
    """Axial intervals (z_front, z_rear, material) for each lens/filter element."""
    rows, z = surface_rows(ex)
    byk = {r["patent_surface"]: r for r in rows}
    elems = []
    lens_surfaces = [k for k in range(l1_front_surface(ex), image_surface(ex))
                     if byk[k]["material"] in ("Plastic", "Glass")]
    for k in lens_surfaces:
        rear = k + 1
        mat = _mat(byk[k]["material"], byk[k]["nd"], byk[k]["vd"])
        elems.append({"front": k, "rear": rear, "z_front": z[k], "z_rear": z[rear],
                      "material": mat})
    return elems


def medium_after_z(ex, zq, default="AIR"):
    """Material at zq+eps based on the lens elements' axial spans."""
    for e in media_layout(ex):
        if e["z_front"] - 1e-9 < zq < e["z_rear"] - 1e-9:
            return e["material"]
    return default


def build_specs(ex, scale=1.0, front_stop="published", stop_radius_scale=1.0,
                s2_mode="prescribed", internal_stops=True, include_filter=True,
                front_stop_offset_mm=None, s2_air_gap_mm=None):
    """Return an ordered list of optical surfaces with axial gaps for Optiland.

    z positions are in unscaled patent mm here; caller scales everything.
    """
    rows, z = surface_rows(ex)
    byk = {r["patent_surface"]: r for r in rows}
    stops = ex["stops"]
    first = l1_front_surface(ex)
    image = image_surface(ex)
    filt = filter_surface(ex)
    stop_at = {v["surface"]: key for key, v in stops.items()}

    specs = []  # (z, patent_surface, role, extra)
    # Front aperture stop.
    if front_stop == "published":
        zst = -abs(byk[1]["thickness_mm"])
    elif front_stop == "at_L1_front":
        zst = 0.0
    elif front_stop == "offset":
        zst = -float(front_stop_offset_mm)
    else:
        raise ValueError(front_stop)

    specs.append({"z": zst, "patent_surface": 1, "role": "aperture_stop",
                  "is_stop": True, "material": "AIR", "radius": math.inf,
                  "stop_radius": None})

    # Lens and filter rows. Stops S1/S2 are inserted at their prescribed z
    # (reordered as needed so the sequence is monotonic in z).
    for k in range(first, image):
        r = byk[k]
        if not include_filter and filt is not None and k in (filt, filt + 1):
            continue
        if k in stop_at:
            if internal_stops:
                key = stop_at[k]
                zstop = z[k]
                if key == "S2" and s2_mode in ("at_L4_rear", "air_after_L4_rear"):
                    zstop = z[k - 1]
                    if s2_mode == "air_after_L4_rear":
                        gap = s2_air_gap_mm if s2_air_gap_mm is not None else 0.0
                        zstop = z[k - 1] + gap
                specs.append({"z": zstop, "patent_surface": k,
                              "role": f"internal_stop_{key}",
                              "is_stop": False, "material": medium_after_z(ex, zstop),
                              "radius": math.inf,
                              "stop_radius": stops[key]["effective_radius_mm"],
                              "zs2_mode": s2_mode})
            continue
        role = "lens"
        mat = "AIR"
        if r["material"] in ("Plastic", "Glass"):
            mat = _mat(r["material"], r["nd"], r["vd"])
            role = "filter_front" if k == filt else "lens_front"
        elif r["material"] is None:
            role = "filter_rear" if (filt is not None and k == filt + 1) else "lens_rear"
        specs.append({"z": z[k], "patent_surface": k, "role": role,
                      "is_stop": False, "material": mat, "radius": r["radius_mm"],
                      "conic": ex["asphere"].get(str(k), {}).get("conic", 0.0),
                      "asphere": ex["asphere"].get(str(k), {})})
    # Image plane.
    specs.append({"z": z[image], "patent_surface": image, "role": "image",
                  "is_stop": False, "material": "AIR", "radius": math.inf})
    zimg = z[image]
    specs.sort(key=lambda s: (s["z"], 0 if s["role"] != "internal_stop_S2" else 1))
    return specs, zimg


def stops_scale(stops, key):
    # Placeholder used only for the aperture stop entry; actual radius is set later.
    return None


def aperture_defaults(specs, epd, stops, lens_semi="large", lens_semi_value=4.0):
    """Assign clear semi-diameters to every spec.

    lens_semi: 'large' (aperture absent), a float, or a dict {patent_surface: semi}.
    """
    out = []
    for s in specs:
        t = copy.deepcopy(s)
        role = t["role"]
        if role == "aperture_stop":
            t["semi"] = epd / 2.0
        elif role in ("internal_stop_S1", "internal_stop_S2"):
            t["semi"] = t["stop_radius"]
        elif role == "image":
            t["semi"] = None
        elif isinstance(lens_semi, dict):
            t["semi"] = lens_semi.get(t["patent_surface"], lens_semi_value)
        else:
            t["semi"] = float(lens_semi) if lens_semi != "large" else lens_semi_value
        out.append(t)
    return out


def build_optic(specs, scale=1.0, epd=None, wavelength=0.5876, fields=None,
                fov_deg=TARGET["fov_deg"], front_stop_aperture=True):
    """Build an Optiland Optic from specs (unscaled z in mm).

    Optical apertures are RadialAperture(semi*scale); stop surfaces get their
    published effective radius, except the front aperture which gets EPD/2.
    """
    epd = EPD_TARGET if epd is None else epd
    if fields is None:
        fields = [0.0, 0.3, 0.5, 0.7, 0.8, 1.0]
    o = optic.Optic()
    o.surfaces.add(index=0, radius=math.inf, thickness=math.inf)
    idx = 1
    # First, place all specs (already z-sorted) with gaps between them.
    zs = [s["z"] for s in specs]
    for i, s in enumerate(specs):
        if i + 1 < len(specs):
            gap = (zs[i + 1] - zs[i]) * scale
        else:
            gap = 0.0
        if gap < -1e-9:
            raise ValueError(f"non-monotonic z at {s['role']} {s['patent_surface']}: {gap}")
        radius = math.inf if s.get("radius") in (None, 0) else s["radius"] * scale
        if s["role"] in ("internal_stop_S1", "internal_stop_S2", "aperture_stop"):
            radius = math.inf
        material = s["material"]
        if material == "AIR" or material is None:
            mat = "air"
        else:
            mat = AbbeMaterial(material["nd"], material["vd"])
        is_stop = bool(s.get("is_stop"))
        if s["role"] == "image":
            # image surface, no aperture
            o.surfaces.add(index=idx, radius=math.inf, thickness=0.0, material="air",
                           is_stop=False)
        else:
            kwargs = {}
            if s["role"] in ("internal_stop_S1", "internal_stop_S2", "aperture_stop"):
                kwargs["surface_type"] = "standard"
                kwargs["conic"] = 0.0
            else:
                asp = s.get("asphere", {})
                # Under a uniform length scale s, curvature -> c/s, thickness -> s*t
                # and A_(2i) -> A_(2i) / s^(2i-1).
                coefficients = [0.0] + [
                    float(asp.get(f"A{n}", 0.0)) / scale ** (n - 1)
                    for n in range(4, 31, 2)
                ]
                kwargs["surface_type"] = "even_asphere"
                kwargs["conic"] = float(asp.get("conic", 0.0))
                # Optiland expects coefficients A2..; geometry's A4..A30 map to
                # entries [1..14] after the leading A2 zero.
                kwargs["coefficients"] = coefficients
            ap = None
            if s.get("semi") is not None:
                ap = RadialAperture(max(s["semi"] * scale, 0.025))
            o.surfaces.add(index=idx, radius=radius, thickness=gap, material=mat,
                           is_stop=is_stop, aperture=ap, **kwargs)
        idx += 1
    o.set_aperture(aperture_type="EPD", value=two_epd(epd))
    o.fields.set_type("angle")
    for f in fields:
        o.fields.add(y=f * fov_deg / 2.0)
    o.wavelengths.add(value=wavelength, is_primary=True)
    return o


def two_epd(epd):
    return epd


def effective_epd_for_target(o):
    """Optic was built with aperture EPD=2*front stop semi; report it."""
    return 2.0 * o.surfaces[1].aperture.r if hasattr(o.surfaces[1], "aperture") else None


def first_order(o, ttl_mm=None):
    def scalar(v):
        if hasattr(v, "detach"):
            v = v.detach().cpu()
        if hasattr(v, "item"):
            v = v.item()
        return float(v)
    return {
        "efl_mm": scalar(o.paraxial.f2()),
        "f_number": scalar(o.paraxial.FNO()),
        "back_focus_mm": scalar(o.paraxial.F2()),
        "ttl_mm": ttl_mm,
    }


def trace_stats(o, field, wavelength, image_index, num_rays=5, distribution="hexapolar"):
    """Trace one field and return validity statistics plus image-plane RMS.

    Valid rays are those with finite x,y at the image surface. Vignetted or
    total-internal-reflection rays appear as NaN.
    """
    if distribution == "uniform":
        o.trace(0.0, field, wavelength, num_rays, "uniform")
    else:
        o.trace(0.0, field, wavelength, num_rays, "hexapolar")
    x = o.surfaces.x[image_index, :]
    y = o.surfaces.y[image_index, :]
    xa = be.to_numpy(x) if hasattr(be, "to_numpy") else x
    ya = be.to_numpy(y) if hasattr(be, "to_numpy") else y
    import numpy as np
    xa = np.asarray(xa, dtype=float).ravel()
    ya = np.asarray(ya, dtype=float).ravel()
    valid = np.isfinite(xa) & np.isfinite(ya)
    n = xa.size
    stats = {"num_rays": int(n), "valid": int(valid.sum()),
             "valid_fraction": float(valid.mean()) if n else 0.0}
    if valid.any():
        xv, yv = xa[valid], ya[valid]
        cx, cy = xv.mean(), yv.mean()
        stats["rms_um"] = float(1000.0 * np.sqrt(((xv - cx) ** 2 + (yv - cy) ** 2).mean()))
        stats["centroid_x_mm"] = float(cx)
        stats["centroid_y_mm"] = float(cy)
        stats["max_radius_mm"] = float(np.sqrt(xv ** 2 + yv ** 2).max())
    return stats


def surface_footprints(o, field, wavelength, num_rays=200, distribution="hexapolar"):
    """Per-surface max radius and finite-ray count over the pupil."""
    import numpy as np
    o.trace(0.0, field, wavelength, num_rays, distribution)
    out = []
    for i in range(1, o.surfaces.num_surfaces):
        try:
            x = np.asarray(be.to_numpy(o.surfaces.x[i, :]) if hasattr(be, "to_numpy") else o.surfaces.x[i, :], dtype=float).ravel()
            y = np.asarray(be.to_numpy(o.surfaces.y[i, :]) if hasattr(be, "to_numpy") else o.surfaces.y[i, :], dtype=float).ravel()
        except Exception:
            continue
        valid = np.isfinite(x) & np.isfinite(y)
        r = np.sqrt(x[valid] ** 2 + y[valid] ** 2) if valid.any() else np.array([])
        out.append({"surface_index": i, "valid": int(valid.sum()), "num": int(x.size),
                    "max_r_mm": float(r.max()) if r.size else None,
                    "max_abs_x_mm": float(np.abs(x[valid]).max()) if valid.any() else None,
                    "max_abs_y_mm": float(np.abs(y[valid]).max()) if valid.any() else None})
    return out


def sampled_mtf(o, field, frequency, wavelength="primary", num_rays=32):
    from optiland.mtf import SampledMTF
    mtf = SampledMTF(o, field=(0.0, field), wavelength=wavelength, num_rays=num_rays)
    vals = mtf.calculate_mtf([(frequency, 0.0), (0.0, frequency)])
    import numpy as np
    s, t = float(np.asarray(vals[0])), float(np.asarray(vals[1]))
    return {"sagittal": s, "tangential": t}


def full_analysis(ex, scale=None, wavelength=0.5876, fov_deg=TARGET["fov_deg"],
                  fields=(0.0, 0.3, 0.5, 0.7, 0.8, 1.0), epd=None, lens_specs=None,
                  spot_rays=5, mtf_num_rays=32, frequency=125.0):
    scale = TARGET["efl_mm"] / ex["meta"]["f_mm"] if scale is None else scale
    epd = EPD_TARGET if epd is None else epd
    specs, zimg = build_specs(ex, scale=scale)
    specs = aperture_defaults(specs, epd / scale, ex["stops"], lens_semi=lens_specs or "large")
    o = build_optic(specs, scale=scale, epd=epd, wavelength=wavelength,
                    fields=list(fields), fov_deg=fov_deg)
    image_index = o.surfaces.num_surfaces - 1
    ttl = sum((s["z"] for s in specs), 0)  # placeholder
    out = {
        "embodiment": ex["embodiment"],
        "scale": scale,
        "epd": epd,
        "first_order": first_order(o, ttl_mm=None),
        "fields": {},
        "notes": [],
    }
    for f in fields:
        st = trace_stats(o, f, wavelength, image_index, num_rays=spot_rays)
        try:
            mtf = sampled_mtf(o, f, frequency, wavelength=wavelength, num_rays=mtf_num_rays)
        except Exception as e:  # noqa: BLE001
            mtf = {"error": f"{type(e).__name__}: {e}"}
        out["fields"][f"{f:.1f}"] = {"spot": st, "mtf": mtf}
    return out, o, specs


if __name__ == "__main__":
    ex = get_example(2)
    res, o, specs = full_analysis(ex, fields=(0.0, 0.3, 0.5, 0.7, 0.8, 1.0))
    print(json.dumps(res, indent=2)[:4000])
