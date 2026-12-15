import sys, json, math
sys.path.insert(0, r"experiments/modeling")
import ep_model as em
s = 5.52/5.47
seed = json.load(open(r"examples/7p-ep4148478b1-emb2-seed.json"))
mapping = [2,3,4,5,7,8,9,10,12,13,14,15,16,17]
rows = {r[0]:r for r in em.PATENT_ROWS}
print("checking seed vs patent (unscaled by s):")
for i, ps in enumerate(mapping):
    ss = seed["surfaces"][i]
    _,label,R,t,mat,nd,vd = rows[ps]
    # seed curvature = (1/R)/s ; seed thickness = t*s ; seed conic = k
    exp_c = (1/R)/s if R is not None else 0.0
    exp_t = t*s
    d_c = abs(ss["curvature"]-exp_c)
    d_t = abs(ss["thickness_mm"]-exp_t)
    # asphere: seed A_n = patent A_n * s^(1-n)
    asp = em.ASPHE[ps]
    exp_asp = [asp.get(f"A{n}",0.0)*s**(1-n) for n in range(4,32,2)]
    got = (ss["asphere"]+[0.0]*14)[:14]
    d_a = max(abs(a-b) for a,b in zip(got,exp_asp))
    print(ps, label, "dcurv", f"{d_c:.2e}", "dthick", f"{d_t:.2e}", "dconic", f"{abs(ss['conic']-asp['k']):.2e}", "dasp", f"{d_a:.2e}")
