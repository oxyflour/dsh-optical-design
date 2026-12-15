import sys, warnings, numpy as np
warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import us_model as um
from meridional_trace import trace_meridional
o, info = um.build_optic(front_stop="plane", lens_apertures=None, stop_diameter=5.52/4.0)
epd = o.paraxial.EPD()
print("EPD", epd)
for f in (0.5, 1.0):
    print("field", f)
    for py in (-1.0,-0.8,-0.6,-0.4,-0.2,0.0,0.2,0.4,0.6,0.8,1.0):
        res = trace_meridional(o, f, start_y=py*epd/2)
        if res["ok"]:
            print(f" py={py:+.1f}: y_img={res['y_img']:+.3f} r@L1f={res['rows'][0]['r']:.3f} r@L1b={res['rows'][1]['r']:.3f}")
        else:
            last = res['rows'][-1] if res['rows'] else None
            print(f" py={py:+.1f}: FAIL {res['reason']} last={last['surface'] if last else None}")
