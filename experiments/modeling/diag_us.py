import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import us_model as um
from robust_trace import _install_robust_distance

for front in ("plane", "lens_surface"):
    for mode in (None, "seed"):
        for robust in (False, True):
            o, info = um.build_optic(front_stop=front, lens_apertures=mode)
            if robust:
                _install_robust_distance(o)
            img = info["image_index"]
            print(f"\n=== US front={front} lens_ap={mode} robust={robust} image={img} ===")
            for nrays in (5, 16):
                line = []
                for f in (0, 0.3, 0.5, 0.7, 1.0):
                    try:
                        o.trace(0.0, f, 0.5876, num_rays=nrays)
                        x = np.asarray(o.surfaces.x[img]); y = np.asarray(o.surfaces.y[img])
                        n = x.size
                        bad = int(np.sum(~np.isfinite(x) | ~np.isfinite(y)))
                        first = None
                        for i in range(len(o.surfaces)):
                            if np.any(~np.isfinite(np.asarray(o.surfaces.x[i]))):
                                first = i
                                break
                        line.append(f"f={f}: bad={bad}/{n} first={first}")
                    except Exception as exc:  # noqa: BLE001
                        line.append(f"f={f}: EXC {type(exc).__name__}")
                print(f" rays={nrays}: " + " | ".join(line))
            # chief ray scan
            vals = []
            for f in (0.5, 0.7, 0.8, 0.9, 1.0):
                try:
                    pp = np.array([0.0])
                    o.trace_generic(0.0, f, pp, pp, 0.5876)
                    y = float(o.surfaces.y[img][0])
                    vals.append((f, round(y, 3) if np.isfinite(y) else None))
                except Exception as exc:  # noqa: BLE001
                    vals.append((f, "EXC"))
            print(" chief img y:", vals)
