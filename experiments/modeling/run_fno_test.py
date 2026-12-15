import sys, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import ep_model as em
for fno in (1.78, 1.85, 2.0):
    for front in ("plane", "lens_surface"):
        o, info = em.build_optic(scale=5.52/5.47, fno=fno, front_stop=front, internal_stops=True, lens_apertures=None)
        res = {}
        for f in (0, 0.3, 0.5, 0.7, 1.0):
            r = o.trace(0.0, f, 0.5876, num_rays=5)
            n = len(o.surfaces.x[20])
            bad = [i for i in range(len(o.surfaces)) if not (abs(o.surfaces.x[i]) < 1e9).all()]
            import numpy as np
            bad = [i for i in range(len(o.surfaces)) if not np.isfinite(np.asarray(o.surfaces.x[i])).all()]
            res[f] = (min(bad) if bad else None, int(np.sum(~np.isfinite(np.asarray(o.surfaces.x[20])))))
        print("fno", fno, "front", front, "stopD", round(info["stop_diameter"],4), "f2", round(o.paraxial.f2(),4), res)
