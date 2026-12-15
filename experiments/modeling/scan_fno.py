import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import ep_model as em
import us_model as um
from robust_trace import _install_robust_distance

print("full-stop, no lens clear apertures, robust first-root fallback, target EFL 5.52")
for fno in (1.78, 1.85, 2.0, 2.2, 2.5, 2.8, 3.2, 3.6, 4.0):
    for name in ("US", "EP"):
        if name == "US":
            o, info = um.build_optic(front_stop="plane", lens_apertures=None, stop_diameter=5.52 / fno)
        else:
            o, info = em.build_optic(scale=5.52 / 5.47, fno=fno, front_stop="plane",
                                     internal_stops=True, lens_apertures=None)
        _install_robust_distance(o)
        img = info["image_index"]
        counts = []
        for f in (0, 0.3, 0.5, 0.7, 0.8, 1.0):
            o.trace(0.0, f, 0.5876, num_rays=5)
            n = np.asarray(o.surfaces.x[img]).size
            bad = int(np.sum(~np.isfinite(np.asarray(o.surfaces.x[img]))))
            first = None
            for i in range(len(o.surfaces)):
                if np.any(~np.isfinite(np.asarray(o.surfaces.x[i]))):
                    first = i
                    break
            counts.append(f"{f}:{bad}/{n}@{first}")
        print(f"{name} F/{fno:4.2f} (D={5.52/fno:.3f}): " + " ".join(counts))
