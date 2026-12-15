import sys, warnings, numpy as np
warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import us_model as um, ep_model as em
from robust_trace import _install_robust_distance
for name, builder in [("US", lambda: um.build_optic(front_stop="plane", lens_apertures=None)),
                      ("EP", lambda: em.build_optic(scale=5.52/5.47, fno=1.78, front_stop="plane", internal_stops=True, lens_apertures=None))]:
    o, info = builder(); _install_robust_distance(o)
    for f in (0.9,0.95,1.0):
        pp=np.array([0.0]); o.trace_generic(0.0,f,pp,pp,0.5876)
        img=info["image_index"]
        first=None; radii=[]
        for i in range(len(o.surfaces)):
            r=float(np.hypot(np.asarray(o.surfaces.x[i])[0],np.asarray(o.surfaces.y[i])[0]))
            radii.append(round(r,2) if np.isfinite(r) else None)
            if first is None and not np.isfinite(r): first=i
        print(name, "f",f,"firstNaN",first,"radii",radii)
