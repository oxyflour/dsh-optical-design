"""Feasibility upper bound: how much 0.8F pupil can a front-stop EP Emb2 pass
if every clear aperture is enlarged to the largest physically meaningful value?

Hard limit used: base-conic real domain radius r_dom = |R|/sqrt(1+k) for k>-1
(the even-asphere sag is undefined beyond it).  For k<=-1 there is no base-conic
domain limit; we still cap at 6.5 mm as a generous module envelope and report
the actual beam heights so the mechanical check can be done separately.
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
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "modeling"))
import lab  # noqa: E402
from robust_trace import _install_robust_distance  # noqa: E402

WL = 0.5876
PATENT_SURFACES = lab.PATENT_OF_IR
DOM = {p: lab.domain_radius(p) for p in PATENT_SURFACES}
MECH_CAP = 6.5


def allowed_semi(p):
    d = DOM[p]
    if d is None or not np.isfinite(d):
        return MECH_CAP
    return min(d, MECH_CAP)


def analyze(field=0.8, offsets=(0.0, 0.3, 0.586, 1.0, 1.5), grid=31, robust=True):
    px, py = lab.uniform_disc(grid)
    results = {}
    for off in offsets:
        semis = {p: 50.0 for p in PATENT_SURFACES}
        if off == 0.0:
            o, info = lab.build_ep2(stop_mode="lens", stop_offset_mm=0.0,
                                    filter_present=True, s1_on=False, s2_on=False,
                                    semis=semis)
        else:
            o, info = lab.build_ep2(stop_mode="plane", stop_offset_mm=off,
                                    filter_present=True, s1_on=False, s2_on=False,
                                    semis=semis)
        if robust:
            _install_robust_distance(o)
        o.ray_tracer.set_aiming("robust")
        # map surface index -> patent id / name
        idx_to_p = {}
        idx_to_name = {}
        for r in info["records"]:
            pass
        # reconstruct name by matching info records order is z-sorted; easier: use surface order
        names = {}
        for i in range(o.surfaces.num_surfaces):
            s = o.surfaces[i]
            names[i] = getattr(s, "comment", "") or ""
        o.trace_generic(0.0, field, px, py, WL)
        img = o.surfaces.num_surfaces - 1
        xI = np.asarray(o.surfaces.x[img]).ravel()
        yI = np.asarray(o.surfaces.y[img]).ravel()
        finI = np.isfinite(xI) & np.isfinite(yI)
        # per-surface stats: count finite, max radius; and first NaN
        surf_stats = []
        ray_ok = finI.copy()
        # Iterate over Z-sorted optical surfaces.  We know the patent identity
        # of each: stop/filter surfaces are not patent surfaces; the 14 lens
        # surfaces occur in PATENT_OF_IR order.
        p_iter = iter(PATENT_SURFACES)
        stop_seen = 0
        for i in range(1, img + 1):
            n = o.surfaces.num_surfaces
            xs = np.asarray(o.surfaces.x[i]).ravel()
            ys = np.asarray(o.surfaces.y[i]).ravel()
            rr = np.hypot(xs, ys)
            fin = np.isfinite(rr)
            # Identify patent surface from sort order by checking geometry type
            geom = o.surfaces[i].geometry
            is_asphere = type(geom).__name__ == "EvenAsphere"
            p = None
            if is_asphere:
                p = next(p_iter)
            if p is not None:
                rmax = float(np.nanmax(rr)) if fin.any() else None
                # count rays finite at this surface but beyond allowed semi
                over = fin & (rr > allowed_semi(p))
                surf_stats.append({"surface": i, "p": p, "finite": int(fin.sum()),
                                   "max_r": rmax, "allowed": allowed_semi(p),
                                   "n_over_allowed": int(over.sum()),
                                   "n_nan": int((~fin).sum())})
                # for the domain-limited surfaces, mark rays that exceed
                ray_ok &= fin & (rr <= allowed_semi(p) + 1e-9)
            else:
                surf_stats.append({"surface": i, "p": None,
                                   "type": type(geom).__name__,
                                   "finite": int(fin.sum()),
                                   "max_r": float(np.nanmax(rr)) if fin.any() else None,
                                   "n_nan": int((~fin).sum())})
        # also require image finite
        live_dom = ray_ok & finI
        rec = {
            "offset": off,
            "field": field,
            "n": int(px.size),
            "image_finite": int(finI.sum()),
            "feasible_domain_live": int(live_dom.sum()),
            "feasible_domain_fraction": float(live_dom.mean()),
            "surfaces": surf_stats,
        }
        results[str(off)] = rec
        print(f"\n--- offset={off} field={field} ---")
        print(f" image finite {finI.sum()}/{px.size}; feasible within asphere domain {live_dom.sum()}/{px.size} = {live_dom.mean():.3f}")
        for s in surf_stats:
            if s["p"] is not None:
                flag = " <-- over" if s["n_over_allowed"] else ""
                print(f"  p={s['p']:>2} surf={s['surface']:>2}: finite={s['finite']:>3} max_r={s['max_r']} allowed={s['allowed']:.3f} over={s['n_over_allowed']} nan={s['n_nan']}{flag}")
    return results


if __name__ == "__main__":
    import optiland.backend as be
    be.set_backend("numpy")
    print("domain radii:", {p: (round(DOM[p], 3) if DOM[p] is not None and np.isfinite(DOM[p]) else "inf") for p in PATENT_SURFACES})
    res = analyze(field=0.8, offsets=(0.0, 0.3, 0.586, 1.0, 1.5), grid=31)
    (HERE / "footprint_domain.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf8")
    print("\nwrote footprint_domain.json")
