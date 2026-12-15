import sys, json, warnings, numpy as np
warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import us_model as um
s=5.52/5.99
seed=json.load(open(r"examples/7p-us11635587b2-ex1-seed.json"))
rows={r[0]:r for r in um.ROWS}
print("US seed vs patent:")
for i,ps in enumerate(range(2,16)):
    ss=seed["surfaces"][i]
    _,label,R,t,mat,nd,vd=rows[ps]
    exp_c=(1/R)/s if R else 0.0
    d_c=abs(ss["curvature"]-exp_c); d_t=abs(ss["thickness_mm"]-t*s)
    asp=um.ASPHE[ps]
    exp=[asp.get(f"A{n}",0.0)*s**(1-n) for n in range(4,22,2)]
    got=(ss["asphere"]+[0.0]*14)[:9]
    d_a=max(abs(a-b) for a,b in zip(got,exp))
    print(ps,label,"dcurv",f"{d_c:.1e}","dthick",f"{d_t:.1e}","dconic",f"{abs(ss['conic']-asp['k']):.1e}","dasp",f"{d_a:.1e}")
# build & first order
from robust_trace import _install_robust_distance
for mode in (None,"seed","large"):
    for front in ("plane","lens_surface"):
        o,info=um.build_optic(front_stop=front,lens_apertures=mode)
        print("mode",mode,"front",front,"f2",round(o.paraxial.f2(),4),"FNO",round(o.paraxial.FNO(),4),
              "img",info["image_index"],"surfaces",len(o.surfaces))
