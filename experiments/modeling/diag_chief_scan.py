import sys, warnings, numpy as np
warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import ep_model as em
from robust_trace import _install_robust_distance
o, info = em.build_optic(scale=5.52/5.47, fno=1.78, front_stop="plane", internal_stops=True, lens_apertures=None)
_install_robust_distance(o)
img=info["image_index"]
for f in (0.70,0.72,0.74,0.76,0.78,0.80,0.82,0.85,0.88,0.90,0.92,0.95,0.98,1.0):
    pp=np.array([0.0]); o.trace_generic(0.0,f,pp,pp,0.5876)
    r=[round(float(np.hypot(o.surfaces.x[i][0],o.surfaces.y[i][0])),3) for i in (4,6,9,11,12,14,16,img)]
    print(f"f={f:.2f} r@L2f,S1,L4f,S2,L5f,L6f,L7f,img={r} y_img={o.surfaces.y[img][0]:.3f} i@S2={int(o.surfaces.intensity[11][0])}")
