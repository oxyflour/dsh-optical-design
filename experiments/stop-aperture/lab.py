"""Flexible standalone stop/aperture lab for EP4148478B1 Embodiment 2.

This module does NOT modify engine/, examples/ or the shared service.  It builds
an independent Optiland system for the fixed 7P target (EFL 5.52 mm, F/1.85,
FOV 85 deg, image height 5.16 mm) from the EP Emb2 prescription in
experiments/modeling/ep_model.py and lets us vary:

    * front aperture-stop axial offset (0 .. 1.5 mm before L1, or a plane stop)
    * front stop diameter (nominal = target EPD for F/1.85)
    * internal stop S1 radius and axial fraction of the L2b..L3f gap
    * internal stop S2 radius and axial placement (air gap after L4b or the
      patent's odd "inside L4" negative-gap convention)
    * every lens clear semi-diameter (absolute mapping, or a global scale)
    * IR-cut filter present (physical 0.21 mm glass) or omitted/air-equivalent

Two conventions are supported:
  * "engine": stop on the L1 front surface, air-equivalent back focus, no
    filter  (this is the current 14-surface IR convention and lets us compare
    with the anchor at 0.729 MTF @0.588 um).
  * "faithful": separate front stop plane, S1/S2 planes, real filter.

All trace metrics are computed in the caller; nothing here touches the engine.
"""
from __future__ import annotations

import copy
import json
import math
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments" / "modeling"))
import ep_model  # noqa: E402
from ep_model import ASPHE, PATENT_ROWS  # noqa: E402

import optiland.backend as be  # noqa: E402
from optiland import optic  # noqa: E402
from optiland.materials.abbe import AbbeMaterial  # noqa: E402
from optiland.physical_apertures.radial import RadialAperture  # noqa: E402

SCALE = 5.52 / 5.47
EPD_TARGET = 5.52 / 1.85
FOV = 85.0
WL_D = 0.5876
TARGET_MTF_FIELDS = (0.0, 0.3, 0.5, 0.8)
ANCHOR_FILE = ROOT / "experiments" / "ep-patent" / "candidates" / "ep4148478b1-emb2-anchor.json"
PATENT_OF_IR = [2, 3, 4, 5, 7, 8, 9, 10, 12, 13, 14, 15, 16, 17]
IR_OF_PATENT = {p: i for i, p in enumerate(PATENT_OF_IR)}


def anchor_semis():
    lens = json.loads(ANCHOR_FILE.read_text(encoding="utf8"))
    return {PATENT_OF_IR[i]: s["semi_diameter_mm"] for i, s in enumerate(lens["surfaces"])}


def seed_semis():
    f = ROOT / "examples" / "7p-ep4148478b1-emb2-seed.json"
    lens = json.loads(f.read_text(encoding="utf8"))
    return {PATENT_OF_IR[i]: s["semi_diameter_mm"] for i, s in enumerate(lens["surfaces"])}


def domain_radius(patent_surface, scale=SCALE):
    """Real domain radius of the base conic of an even asphere (scaled mm).

    z_base = c r^2 / (1 + sqrt(1-(1+k)c^2 r^2)); for k > -1 this requires
    r <= 1/(|c| sqrt(1+k)) = |R|/sqrt(1+k).  For k <= -1 the base conic has
    no real-domain limit.  The full even-asphere polynomial is evaluated on
    top of this; we only report the geometric base-conic domain here.
    """
    asp = ASPHE.get(patent_surface)
    if asp is None:
        return None
    row = next(r for r in PATENT_ROWS if r[0] == patent_surface)
    radius = abs(row[2]) * scale
    k = asp["k"]
    if k > -1:
        return radius / math.sqrt(1.0 + k)
    return math.inf


def _scaled_rows(scale):
    """Patent rows scaled: (patent_surface, label, radius, thickness, material, nd, vd)."""
    out = []
    for p, label, radius, thick, mat, nd, vd in PATENT_ROWS:
        out.append({
            "p": p, "label": label, "z": 0.0,
            "radius": (radius * scale) if radius else math.inf,
            "thickness": thick * scale,
            "material": mat, "nd": nd, "vd": vd,
        })
    return out


def build_ep2(
    scale=SCALE,
    epd=EPD_TARGET,
    *,
    # front stop
    stop_mode="plane",              # "plane" = separate plane, "lens" = on L1 front
    stop_offset_mm=0.586,           # scaled mm in front of L1 (only stop_mode="plane")
    stop_diameter_mm=None,          # default = epd
    # internal stops
    s1_on=True,
    s1_radius_mm=None,              # default published 1.290*scale
    s1_frac=0.177 / 0.281,          # 0 at L2b, 1 at L3f
    s2_on=True,
    s2_radius_mm=None,              # default published 2.005*scale
    s2_frac=0.5,                    # 0 at L4b, 1 at L5f (air-gap placement)
    s2_patent_inside=False,         # if True, z = z(L4b) - 0.118*scale (inside L4)
    # clear apertures (scaled mm) keyed by patent surface number
    semis=None,
    semi_scale=1.0,
    # filter / back focus
    filter_present=False,
    # system
    fields=(0.0, 0.3, 0.5, 0.8, 1.0),
    wavelength=WL_D,
    fov=FOV,
    # optional is_stop on a lens surface for engine-style models
    stop_on_l1=False,
):
    """Build an Optiland optic for EP Emb2; return (optic, info)."""
    if semis is None:
        semis = anchor_semis()
    semis = {int(k): float(v) * semi_scale for k, v in semis.items()}
    if s1_radius_mm is None:
        s1_radius_mm = 1.290 * scale
    if s2_radius_mm is None:
        s2_radius_mm = 2.005 * scale
    if stop_diameter_mm is None:
        stop_diameter_mm = epd

    # --- patent base surfaces, scaled ---
    rows = _scaled_rows(scale)
    byp = {r["p"]: r for r in rows}
    # base z from L1f = 0 following thicknesses
    z = {}
    acc = 0.0
    for p in range(2, 18):
        z[p] = acc
        acc += byp[p]["thickness"]
    # filter rows
    z[18] = acc
    acc += 0.210 * scale
    z[19] = acc
    acc += 0.262 * scale
    z[20] = acc
    z_img_nofilter = z[17] + (0.400 + 0.210 / 1.517 + 0.262) * scale
    z_img_filter = z[20]
    if not filter_present:
        byp[17]["thickness"] = (0.400 + 0.210 / 1.517 + 0.262) * scale
        z_img = z_img_nofilter
    else:
        z_img = z_img_filter

    # --- medium at a given z (inside lens glass or air) ---
    lens_spans = []
    for p in (2, 4, 7, 9, 12, 14, 16):
        lens_spans.append((z[p], z[p + 1], byp[p]["material"], byp[p]["nd"], byp[p]["vd"]))

    def medium_at(zq):
        for zf, zr, mat, nd, vd in lens_spans:
            if zf - 1e-9 < zq < zr - 1e-9:
                return mat, nd, vd
        return "AIR", None, None

    # --- assemble ordered surface records ---
    # record: dict(z, kind, patent_surface, radius, material, nd, vd, is_stop, semi, name)
    recs = []
    # front stop
    stop_index = None
    if stop_mode == "plane":
        recs.append(dict(z=-stop_offset_mm, kind="stop", p=1, name="ST",
                         radius=math.inf, is_stop=True,
                         semi=stop_diameter_mm / 2.0, mat="AIR", nd=None, vd=None))
    elif stop_mode == "lens":
        if stop_offset_mm not in (0, None, 0.0):
            raise ValueError("stop_mode='lens' requires stop_offset_mm=0")
    else:
        raise ValueError(stop_mode)

    # lens / filter base records.  Patent surfaces 6 and 11 are the internal
    # stop rows, not refracting surfaces: they are only inserted when enabled.
    for p in range(2, 18):
        if p in (6, 11):
            continue
        r = byp[p]
        recs.append(dict(z=z[p], kind="lens", p=p, name=r["label"], radius=r["radius"],
                         is_stop=False, semi=semis.get(p), mat=r["material"] if r["material"] != "AIR" else "AIR",
                         nd=r["nd"], vd=r["vd"]))
    if filter_present:
        recs.append(dict(z=z[18], kind="filter", p=18, name="FILTf", radius=math.inf,
                         is_stop=False, semi=None, mat="glass", nd=1.517, vd=64.2))
        recs.append(dict(z=z[19], kind="filter", p=19, name="FILTb", radius=math.inf,
                         is_stop=False, semi=None, mat="AIR", nd=None, vd=None))

    # internal stops
    if s1_on:
        z1 = z[5] + s1_frac * (z[7] - z[5])
        recs.append(dict(z=z1, kind="stop", p=6, name="S1", radius=math.inf,
                         is_stop=False, semi=s1_radius_mm, mat="AIR", nd=None, vd=None))
    if s2_on:
        if s2_patent_inside:
            z2 = z[10] - 0.118 * scale
        else:
            z2 = z[10] + s2_frac * (z[12] - z[10])
        recs.append(dict(z=z2, kind="stop", p=11, name="S2", radius=math.inf,
                         is_stop=False, semi=s2_radius_mm, mat="AIR", nd=None, vd=None))

    # image
    recs.append(dict(z=z_img, kind="image", p=20, name="image", radius=math.inf,
                     is_stop=False, semi=None, mat="AIR", nd=None, vd=None))

    recs.sort(key=lambda r: r["z"])
    # Mark L1 front as the aperture stop for stop_mode='lens' / stop_on_l1.
    l1 = next(r for r in recs if r["kind"] == "lens" and r["p"] == 2)
    if stop_mode == "lens" or stop_on_l1:
        l1["is_stop"] = True
        if stop_mode == "lens":
            # stop aperture diameter defines pupil here
            l1["semi"] = max(l1["semi"] or 0.0, stop_diameter_mm / 2.0)

    # --- build Optiland ---
    o = optic.Optic()
    o.surfaces.add(index=0, radius=math.inf, thickness=math.inf)
    idx = 1
    for i, r in enumerate(recs):
        if i + 1 < len(recs):
            gap = recs[i + 1]["z"] - r["z"]
        else:
            gap = 0.0
        if gap < -1e-9:
            raise ValueError(f"non-monotonic z at {r['name']}: {gap}")
        # material AFTER this surface for propagation to the next surface
        if r["kind"] == "lens":
            # r["mat"] is the patent material after the surface: plastic on lens
            # fronts, AIR on lens backs.
            if r["mat"] != "AIR":
                mat = AbbeMaterial(r["nd"], r["vd"])
            else:
                mat = "air"
        elif r["kind"] == "stop":
            # stop plane: the medium after it is the medium of the space it sits in
            if r["name"] == "ST":
                mat = "air"
            else:
                m, nd, vd = medium_at(r["z"])
                mat = "air" if m == "AIR" else AbbeMaterial(nd, vd)
        elif r["kind"] == "filter":
            mat = AbbeMaterial(r["nd"], r["vd"]) if r["mat"] == "glass" else "air"
        else:  # image
            mat = "air"
        kwargs = dict(index=idx, radius=math.inf if r["kind"] in ("stop", "filter", "image")
                      else r["radius"], thickness=gap, material=mat,
                      is_stop=bool(r["is_stop"]))
        if r["kind"] == "image":
            o.surfaces.add(index=idx)  # default image
        else:
            ap = None
            if r["semi"] is not None:
                ap = RadialAperture(r["semi"])
            if r["kind"] in ("stop", "filter"):
                kwargs["surface_type"] = "standard"
                kwargs["conic"] = 0.0
            else:
                asp = ASPHE.get(r["p"])
                if asp is None:
                    kwargs["surface_type"] = "standard"
                    kwargs["conic"] = 0.0
                else:
                    coeffs = []
                    for n in range(4, 32, 2):
                        a = asp.get(f"A{n}", 0.0)
                        coeffs.append(a * scale ** (1 - n))
                    kwargs["surface_type"] = "even_asphere"
                    kwargs["conic"] = asp["k"]
                    kwargs["coefficients"] = [0.0] + coeffs
            o.surfaces.add(aperture=ap, **kwargs)
        if r["is_stop"]:
            stop_index = idx
        idx += 1
    image_index = idx - 1

    o.set_aperture(aperture_type="EPD", value=epd)
    o.fields.set_type("angle")
    for f in fields:
        o.fields.add(y=f * fov / 2.0)
    o.wavelengths.add(value=wavelength, is_primary=True)

    info = {
        "image_index": image_index,
        "stop_index": stop_index,
        "scale": scale,
        "epd": epd,
        "stop_diameter": stop_diameter_mm,
        "stop_mode": stop_mode,
        "stop_offset_mm": stop_offset_mm,
        "records": [{"name": r["name"], "p": r["p"], "z": r["z"], "kind": r["kind"],
                     "semi": r["semi"], "is_stop": r["is_stop"]} for r in recs],
        "ttl_mm": z_img,
        "domain_radius_mm": {p: domain_radius(p, scale=scale) for p in PATENT_OF_IR},
    }
    return o, info


def uniform_disc(n=21):
    xs = np.linspace(-1.0, 1.0, n)
    X, Y = np.meshgrid(xs, xs)
    m = (X**2 + Y**2) <= 1.0
    return X[m].ravel(), Y[m].ravel()


def _np(v):
    a = np.asarray(v)
    return a.ravel()


def trace_metrics(o, field, wl, *, n_rays=5, grid=21, image_index=None):
    """Trace one field and return strict / live metrics.

    strict no-NaN: every launched ray has a finite image-plane intersection.
    live: image-plane finite AND intensity > 0 (i.e. never clipped by any
    physical aperture/stop along the path).  Dead rays that Optiland keeps
    propagating are explicitly excluded.
    """
    if image_index is None:
        image_index = o.surfaces.num_surfaces - 1
    out = {"field": field, "wavelength": wl}
    # hexapolar (engine / report convention)
    try:
        o.trace(0.0, field, wl, n_rays)
        x = _np(o.surfaces.x[image_index])
        y = _np(o.surfaces.y[image_index])
        inten = _np(o.surfaces.intensity[image_index])
        fin = np.isfinite(x) & np.isfinite(y)
        live = fin & (inten > 0)
        out["hex"] = {
            "n": int(x.size), "finite": int(fin.sum()), "live": int(live.sum()),
            "live_frac": float(live.mean()) if x.size else 0.0,
            "all_finite": bool(fin.all()),
        }
        if live.any():
            xx = x[live] - x[live].mean()
            yy = y[live] - y[live].mean()
            out["hex"]["live_rms_um"] = float(np.sqrt(np.mean(xx**2 + yy**2)) * 1000.0)
        else:
            out["hex"]["live_rms_um"] = None
    except Exception as exc:  # noqa: BLE001
        out["hex"] = {"error": f"{type(exc).__name__}: {exc}"}
    # uniform pupil (area)
    px, py = uniform_disc(grid)
    nominal_na = 0.5 / float(o.paraxial.FNO())
    try:
        o.trace_generic(0.0, field, px, py, wl)
        x = _np(o.surfaces.x[image_index])
        y = _np(o.surfaces.y[image_index])
        inten = _np(o.surfaces.intensity[image_index])
        fin = np.isfinite(x) & np.isfinite(y)
        live = fin & (inten > 0)
        out["area"] = {
            "n": int(x.size), "finite": int(fin.sum()), "live": int(live.sum()),
            "live_area_fraction": float(live.mean()) if x.size else 0.0,
            "na_nominal": nominal_na,
            "na_effective": float(nominal_na * math.sqrt(max(0.0, float(live.mean())))),
        }
        if live.any():
            xx = x[live] - x[live].mean()
            yy = y[live] - y[live].mean()
            out["area"]["live_rms_um"] = float(np.sqrt(np.mean(xx**2 + yy**2)) * 1000.0)
            out["area"]["live_image_y_mean"] = float(y[live].mean())
            out["area"]["live_image_y_max"] = float(y[live].max())
        out["strict_full_pupil"] = bool(fin.all() and live.all())
    except Exception as exc:  # noqa: BLE001
        out["area"] = {"error": f"{type(exc).__name__}: {exc}"}
    return out


def clipping_map(o, field, wl, *, grid=21, names=None):
    """For a uniform pupil grid, return first-clip / first-NaN surface counts."""
    px, py = uniform_disc(grid)
    o.trace_generic(0.0, field, px, py, wl)
    nsf = o.surfaces.num_surfaces
    n = px.size
    alive = np.ones(n, dtype=bool)
    first_clip, first_nan = {}, {}
    for s in range(1, nsf):
        xs = _np(o.surfaces.x[s])
        ys = _np(o.surfaces.y[s])
        inten = _np(o.surfaces.intensity[s])
        sfin = np.isfinite(xs) & np.isfinite(ys)
        name = names[s] if names else f"surf{s}"
        nan = alive & ~sfin
        clip = alive & sfin & ~(inten > 0)
        if nan.any():
            first_nan[name] = int(nan.sum())
        if clip.any():
            first_clip[name] = int(clip.sum())
        alive = alive & sfin & (inten > 0)
    return {"first_clip": first_clip, "first_nan": first_nan, "alive": int(alive.sum()), "n": int(n)}


def mtf_at(o, field, wl, *, pupil_grid=32, freq=125.0):
    """On-axis/off-axis sampled MTF at one frequency; returns fill for trust."""
    from optiland.mtf import SampledMTF
    m = SampledMTF(o, field=(0.0, field), wavelength="primary", num_rays=pupil_grid)
    vals = m.calculate_mtf([(freq, 0.0), (0.0, freq)])
    inten = _np(m.intensity)
    return {
        "sagittal": float(np.asarray(vals[0]).ravel()[0]),
        "tangential": float(np.asarray(vals[1]).ravel()[0]),
        "pupil_fill": float(np.mean(inten > 0)),
        "n_samples": int(inten.size),
    }


def set_wavelength(o, wl):
    while o.wavelengths.num_wavelengths:
        o.wavelengths.remove(0)
    o.wavelengths.add(value=wl, is_primary=True)
