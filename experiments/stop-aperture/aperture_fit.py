"""Size clear apertures to the envelope of the physically valid (domain-safe)
live pupil, then verify 0.8F coverage.

Procedure per front-stop offset:
  1. open every stop/clear aperture and trace fields 0/0.3/0.5/0.8;
  2. call a ray "domain-live" if it reaches the image finitely and never
     exceeds the base-conic real domain radius at any aspheric surface;
  3. for every surface take the max ray radius of the domain-live rays at all
     fields and set the clear semi-diameter to 1.02x that (capped at the
     domain radius); internal stop radii are sized the same way;
  4. rebuild, trace, and report live pupil area, strictness and live RMS.

This is the largest pupil the prescription can physically deliver without
evaluating the aspheres outside their real domain.
"""
from __future__ import annotations

import json
import pathlib
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "modeling"))
import lab  # noqa: E402
from robust_trace import _install_robust_distance  # noqa: E402

WL = 0.5876
PAT = lab.PATENT_OF_IR
DOM = {p: lab.domain_radius(p) for p in PAT}
MECH = 6.5
FIELDS = (0.0, 0.3, 0.5, 0.8)


def allowed(p):
    d = DOM[p]
    return MECH if (d is None or not np.isfinite(d)) else min(d, MECH)


def domain_live_and_envelope(offset, fields=FIELDS, grid=25, robust=True):
    semis = {p: 50.0 for p in PAT}
    if offset == 0.0:
        o, info = lab.build_ep2(stop_mode="plane", stop_offset_mm=0.0,
                                filter_present=True, s1_on=False, s2_on=False, semis=semis)
        # plane stop coincident with L1 vertex (separate surface, EPD stop)
    else:
        o, info = lab.build_ep2(stop_mode="plane", stop_offset_mm=offset,
                                filter_present=True, s1_on=False, s2_on=False, semis=semis)
    if robust:
        _install_robust_distance(o)
    o.ray_tracer.set_aiming("robust")
    px, py = lab.uniform_disc(grid)
    env = {p: 0.0 for p in PAT}
    s1_env = 0.0
    s2_env = 0.0
    per_field = {}
    for f in fields:
        o.trace_generic(0.0, f, px, py, WL)
        img = o.surfaces.num_surfaces - 1
        xI = np.asarray(o.surfaces.x[img]).ravel()
        yI = np.asarray(o.surfaces.y[img]).ravel()
        ok = np.isfinite(xI) & np.isfinite(yI)
        # walk aspheres in order. Also find S1/S2 planes by name via info records
        p_iter = iter(PAT)
        surf_index_to_p = {}
        for i in range(1, img + 1):
            geom = o.surfaces[i].geometry
            if type(geom).__name__ == "EvenAsphere":
                p = next(p_iter)
                surf_index_to_p[i] = p
                xs = np.asarray(o.surfaces.x[i]).ravel()
                ys = np.asarray(o.surfaces.y[i]).ravel()
                rr = np.hypot(xs, ys)
                fin = np.isfinite(rr)
                ok &= fin & (rr <= allowed(p) + 1e-9)
        # need the z positions of S1/S2: compute from patent fractions directly
        # After the stop plane and 14 lens surfaces, the S1 plane is inserted
        # only when built with s1_on; here it is not built.  Instead we record
        # the envelope at the patent S1/S2 axial positions using interpolation
        # of the per-surface records in info (the patent gaps are known).
        per_field[str(f)] = {
            "image_finite": int((np.isfinite(xI) & np.isfinite(yI)).sum()),
            "domain_live": int(ok.sum()),
            "fraction": float(ok.mean()),
        }
        # envelope at lens surfaces over domain-live rays
        for i, p in surf_index_to_p.items():
            xs = np.asarray(o.surfaces.x[i]).ravel()
            ys = np.asarray(o.surfaces.y[i]).ravel()
            rr = np.hypot(xs, ys)
            if ok.any():
                env[p] = max(env[p], float(np.nanmax(rr[ok])))
    return o, info, env, per_field, px, py


def solve_S_planes(offset, env, fields=FIELDS, grid=25):
    """Return S1/S2 envelopes by building with stops at large radius and reading them."""
    # Build with both stop planes present, huge radius, and measure the max
    # radius of domain-live rays at those planes.
    semis = {p: 50.0 for p in PAT}
    o, info = lab.build_ep2(stop_mode="plane", stop_offset_mm=offset, filter_present=True,
                            s1_on=True, s2_on=True, s1_radius_mm=50.0, s2_radius_mm=50.0,
                            s2_patent_inside=False, s2_frac=0.5, semis=semis)
    _install_robust_distance(o)
    o.ray_tracer.set_aiming("robust")
    px, py = lab.uniform_disc(grid)
    s1_env = s2_env = 0.0
    for f in fields:
        o.trace_generic(0.0, f, px, py, WL)
        img = o.surfaces.num_surfaces - 1
        xI = np.asarray(o.surfaces.x[img]).ravel()
        yI = np.asarray(o.surfaces.y[img]).ravel()
        ok = np.isfinite(xI) & np.isfinite(yI)
        # identify aspheres in order and radius at S1/S2 by locating non-asphere
        # internal planes: we know the surface order; simply inspect info records
        p_iter = iter(PAT)
        for i in range(1, img + 1):
            geom = o.surfaces[i].geometry
            if type(geom).__name__ == "EvenAsphere":
                p = next(p_iter)
                xs = np.asarray(o.surfaces.x[i]).ravel()
                ys = np.asarray(o.surfaces.y[i]).ravel()
                rr = np.hypot(xs, ys)
                ok &= np.isfinite(rr) & (rr <= allowed(p) + 1e-9)
        # now S1/S2: find surfaces that are Standard planes between aspheres.
        # Use their z-order: in the sorted build, S1 is between L2b and L3f and
        # S2 between L4b and L5f.  Match by the record list in info.
        recs = info["records"]
        for k, r in enumerate(recs):
            if r["name"] in ("S1", "S2") and r["kind"] == "stop":
                # its Optiland index follows the z-sorted record order with
                # object at 0 and stops/filters included; image is last
                pass
        # simpler: find the two Standard surfaces whose semi is 50 and that lie
        # between the 4th/5th and 8th/9th aspheres by index.
        std = [i for i in range(1, img + 1) if type(o.surfaces[i].geometry).__name__ != "EvenAsphere"
               and i not in (1,)]
        # the stop plane ST and S1/S2 and filter are standard; determine S1/S2
        # by their aperture radius (50) and position.
        # Build index map: count lens aspheres before each standard surface.
        asp_idx = [i for i in range(1, img + 1) if type(o.surfaces[i].geometry).__name__ == "EvenAsphere"]
        for i in std:
            n_before = sum(1 for a in asp_idx if a < i)
            xs = np.asarray(o.surfaces.x[i]).ravel()
            ys = np.asarray(o.surfaces.y[i]).ravel()
            rr = np.hypot(xs, ys)
            if not np.isfinite(rr).any():
                continue
            mx = float(np.nanmax(rr[ok])) if ok.any() else 0.0
            if n_before == 4:  # after L2b
                s1_env = max(s1_env, mx)
            elif n_before == 8:  # after L4b
                s2_env = max(s2_env, mx)
    return s1_env, s2_env


def build_fitted(offset, env, s1_r, s2_r, fields=FIELDS):
    semis = {p: min(max(env[p] * 1.02, 0.05), allowed(p)) for p in PAT}
    # keep L1 at least EPD/2 so the front stop/EPD is supported (L1 only)
    semis[2] = max(semis[2], lab.EPD_TARGET / 2 * 1.01)
    o, info = lab.build_ep2(stop_mode="plane", stop_offset_mm=max(offset, 0.0),
                            filter_present=True, s1_on=True, s2_on=True,
                            s1_radius_mm=s1_r, s2_radius_mm=s2_r,
                            s2_frac=0.5, semis=semis)
    _install_robust_distance(o)
    o.ray_tracer.set_aiming("robust")
    return o, info, semis


def measure(o, fields=FIELDS):
    out = {}
    for f in fields:
        m = lab.trace_metrics(o, f, WL, n_rays=5, grid=25)
        out[str(f)] = {"hex": m.get("hex"), "area": {k: v for k, v in m.get("area", {}).items()
                                                   if k in ("live", "n", "live_area_fraction", "live_rms_um", "na_effective")},
                       "strict_full_pupil": m.get("strict_full_pupil")}
    return out


def main():
    import optiland.backend as be
    be.set_backend("numpy")
    allout = {"domain_radii": {str(p): (None if not np.isfinite(DOM[p]) else DOM[p]) for p in PAT}}
    for offset in (0.0, 0.586):
        o, info, env, per_field, px, py = domain_live_and_envelope(offset)
        print(f"\n===== offset {offset}: open-aperture feasibility =====")
        print(" per-field domain-live:", {k: f"{v['domain_live']}/{v['image_finite']} (of {px.size}) = {v['fraction']:.3f}" for k, v in per_field.items()})
        print(" envelope:", {p: round(env[p], 3) for p in PAT})
        s1_r, s2_r = solve_S_planes(offset, env)
        print(f" S1 envelope radius {s1_r:.3f}, S2 envelope radius {s2_r:.3f}")
        o2, info2, semis = build_fitted(offset, env, s1_r * 1.02, s2_r * 1.02)
        print(" fitted semis:", {p: round(semis[p], 3) for p in PAT})
        res = measure(o2)
        for f, r in res.items():
            print(f" f={f}: area_live={r['area'].get('live_area_fraction')} live={r['area'].get('live')}/{r['area'].get('n')} "
                  f"rms={r['area'].get('live_rms_um')} NAeff={r['area'].get('na_effective')} "
                  f"hex_live={r['hex'].get('live') if r['hex'] else None} strict={r['strict_full_pupil']}")
        # on-axis MTF (should be unchanged)
        mtf = {}
        for wl in (0.55, 0.555, 0.5876):
            lab.set_wavelength(o2, wl)
            m = lab.mtf_at(o2, 0.0, wl)
            mtf[str(wl)] = {"S": m["sagittal"], "fill": m["pupil_fill"]}
        print(" axis MTF:", {k: round(v["S"], 4) for k, v in mtf.items()})
        allout[str(offset)] = {"per_field_open": per_field, "envelope": {str(p): env[p] for p in PAT},
                              "s1_env": s1_r, "s2_env": s2_r,
                              "semis": {str(p): semis[p] for p in PAT},
                              "measured": res, "axis_mtf": mtf}
    (HERE / "aperture_fit.json").write_text(json.dumps(allout, indent=2, ensure_ascii=False), encoding="utf8")
    print("\nwrote aperture_fit.json")


if __name__ == "__main__":
    main()
