import sys
import time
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
    print(f"\n=== fno={fno} robust fallback, no lens apertures, image index {info['image_index']} ===")
    for f in (0, 0.3, 0.5, 0.7, 1.0):
        t0 = time.time()
        try:
            o.trace(0.0, f, 0.5876, num_rays=5)
            img = info["image_index"]
            x = np.asarray(o.surfaces.x[img]); y = np.asarray(o.surfaces.y[img])
            n = x.size
            nbad = int(np.sum(~np.isfinite(x)))
            # per-surface nan counts
            counts = []
            for i in range(len(o.surfaces)):
                nb = int(np.sum(~np.isfinite(np.asarray(o.surfaces.x[i]))))
                if nb:
                    counts.append((i, nb))
            # min/max y at stop, L1 and image; intensity clip counts
            ys = np.asarray(o.surfaces.y[1]); yl1 = np.asarray(o.surfaces.y[2])
            yi = np.asarray(o.surfaces.y[img])
            ii = np.asarray(o.surfaces.intensity[img])
            print(f"f={f}: image_bad={nbad}/{n} nan_surfaces={counts[:4]} "
                  f"stop_y=[{np.nanmin(ys):.2f},{np.nanmax(ys):.2f}] "
                  f"L1_y=[{np.nanmin(yl1):.2f},{np.nanmax(yl1):.2f}] "
                  f"img_y=[{np.nanmin(yi):.2f},{np.nanmax(yi):.2f}] "
                  f"img_i0={int(np.sum(ii==0))} t={time.time()-t0:.1f}s")
        except Exception as exc:  # noqa: BLE001
            print(f"f={f}: EXC {type(exc).__name__}: {exc} t={time.time()-t0:.1f}s")
