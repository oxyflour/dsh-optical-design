import sys, warnings, numpy as np
warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import ep_model as em
from robust_trace import _install_robust_distance
for front in ("lens_surface", "plane"):
  for fno in (1.78, 1.85):
    o, info = em.build_optic(scale=5.52/5.47, fno=fno, front_stop=front, internal_stops=True, lens_apertures=None)
    _install_robust_distance(o)
    img=info["image_index"]
    vals=[]
    for f in (0.5,0.7,0.8,0.9,1.0):
        pp=np.array([0.0]); o.trace_generic(0.0,f,pp,pp,0.5876)
        vals.append((f, round(float(o.surfaces.y[img][0]),3) if np.isfinite(o.surfaces.y[img][0]) else None))
    print(front, "fno", fno, "chief image y:", vals)
