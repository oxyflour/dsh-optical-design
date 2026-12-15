import sys, warnings, numpy as np
warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import us_model as um
from robust_trace import _install_robust_distance
o, info = um.build_optic(front_stop="plane", lens_apertures=None)
_install_robust_distance(o)
for f in (0.3, 0.5, 0.7, 0.9, 1.0):
    print(f"\n=== US f={f} ===")
    for k in range(11):
        py=np.array([-1.0+k*0.2]); px=np.array([0.0])
        o.trace_generic(0.0,f,px,py,0.5876)
        y2=o.surfaces.y[2][0]; y3=o.surfaces.y[3][0]; y4=o.surfaces.y[4][0]
        print(f" Py={py[0]:+.1f} y_St={o.surfaces.y[1][0]:+.3f} y_L1f={y2:+.3f} y_L1b={y3:+.3f} y_L2f={y4:+.3f} fin={np.isfinite(y2)}")
