import sys, warnings, numpy as np
warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import ep_model as em
from robust_trace import _install_robust_distance
from optiland.mtf import SampledMTF
o, info = em.build_optic(scale=5.52/5.47, fno=1.85, front_stop="plane", internal_stops=True, lens_apertures=None)
_install_robust_distance(o)
o.ray_tracer.set_aiming("robust")
for f in (0.0,0.3,0.5,0.8):
    try:
        m=SampledMTF(o, field=(0,f), wavelength="primary", num_rays=32)
        vals=m.calculate_mtf([(125,0),(0,125)])
        inten=np.asarray(m.intensity).ravel()
        print(f"faithful EP f={f}: S={float(vals[0]):.4f} T={float(vals[1]):.4f} fill={np.mean(inten>0):.3f} n={inten.size}")
    except Exception as e:
        print(f"faithful EP f={f}: EXC {type(e).__name__}: {e}")
