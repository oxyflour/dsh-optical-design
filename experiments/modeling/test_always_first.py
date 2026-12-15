import sys, warnings, time, numpy as np
warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import us_model as um, ep_model as em
from robust_trace import _install_robust_distance
for name, fno, fields in [("US",1.85,(0.5,1.0)),("US",4.0,(1.0,)),("EP",1.85,(0.5,1.0)),("EP",4.0,(1.0,))]:
    if name=="US":
        o,info=um.build_optic(front_stop="plane",lens_apertures=None,stop_diameter=5.52/fno)
    else:
        o,info=em.build_optic(scale=5.52/5.47,fno=fno,front_stop="plane",internal_stops=True,lens_apertures=None)
    _install_robust_distance(o, always_first=True, samples=4001, half=5.0)
    img=info["image_index"]
    for f in fields:
        t0=time.time(); o.trace(0.0,f,0.5876,num_rays=5)
        x=np.asarray(o.surfaces.x[img]); n=x.size; bad=int(np.sum(~np.isfinite(x)))
        first=None
        for i in range(len(o.surfaces)):
            if np.any(~np.isfinite(np.asarray(o.surfaces.x[i]))): first=i; break
        print(f"{name} F/{fno} f={f}: image_bad={bad}/{n} firstNaN={first} t={time.time()-t0:.1f}s")
