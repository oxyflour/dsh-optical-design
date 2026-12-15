import sys, warnings, numpy as np
warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import ep_model as em
from robust_trace import _install_robust_distance
for fno in (1.78, 1.85):
    o, info = em.build_optic(scale=5.52/5.47, fno=fno, front_stop="plane", internal_stops=True, lens_apertures=None)
    _install_robust_distance(o)
    for f in (0.5, 0.7, 1.0):
        pp=np.array([0.0]); o.trace_generic(0.0,f,pp,pp,0.5876)
        print(f"fno={fno} f={f}: chief ray r[stop, S1, L2f, L3f, S2, L5f, L6f, L7f, img]=",
              [round(float(np.hypot(o.surfaces.x[i][0],o.surfaces.y[i][0])),3) for i in (1,6,4,7,11,12,14,16,info['image_index'])],
              "z_img=", round(float(o.surfaces.z[info['image_index']][0]),3),
              "i=", [int(o.surfaces.intensity[i][0]) for i in (6,11,info['image_index'])])
    # also marginal ray +y at f=1
    o.trace_generic(0.0,1.0,np.array([0.0]),np.array([1.0]),0.5876)
    print("marginal +y f=1 r per surf:", [round(float(np.hypot(o.surfaces.x[i][0],o.surfaces.y[i][0])),3) for i in range(len(o.surfaces))])
