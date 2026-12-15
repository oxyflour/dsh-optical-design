import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import ep_model as em
from robust_trace import _install_robust_distance

for fno in (1.78, 1.85):
    o, info = em.build_optic(scale=5.52 / 5.47, fno=fno, front_stop="plane", internal_stops=True,
                             lens_apertures=None)
    _install_robust_distance(o)
    img = info["image_index"]
    print(f"\n=== EP faithful, robust intersections, no lens apertures; fno={fno}; stopD={info['stop_diameter']:.4f} ===")
    for nrays in (5, 16):
        for f in (0, 0.3, 0.5, 0.7, 1.0):
            o.trace(0.0, f, 0.5876, num_rays=nrays)
            n = np.asarray(o.surfaces.x[img]).size
            x = np.asarray(o.surfaces.x[img]); y = np.asarray(o.surfaces.y[img])
            finite = np.isfinite(x) & np.isfinite(y)
            # passed internal stops = intensity at surface 11 (S2) is 1 (surface 6 S1 also)
            i6 = np.asarray(o.surfaces.intensity[6]).ravel()
            i11 = np.asarray(o.surfaces.intensity[11]).ravel()
            passed = (i6 > 0) & (i11 > 0)
            good = finite & passed
            # first surface of NaN
            first = None
            for i in range(len(o.surfaces)):
                nb = np.sum(~np.isfinite(np.asarray(o.surfaces.x[i])))
                if nb and first is None:
                    first = (i, int(nb))
            # max radius at each lens surface among good rays
            maxr = {}
            for i in range(len(o.surfaces)):
                xi = np.asarray(o.surfaces.x[i]); yi = np.asarray(o.surfaces.y[i])
                rr = np.hypot(xi, yi)
                if np.any(good):
                    maxr[i] = float(np.nanmax(rr[good]))
            print(f" rays={nrays:2d} f={f:.1f}: pass_stops={int(passed.sum()):3d}/{n} "
                  f"finite={int(finite.sum()):3d} good={int(good.sum()):3d} firstNaN={first} "
                  f"maxr_good={ {k: round(v,2) for k,v in list(maxr.items())[2:18]} }")
