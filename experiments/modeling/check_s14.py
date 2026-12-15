import sys, json
sys.path.insert(0, r"experiments/modeling")
import ep_model as em
s=5.52/5.47
seed=json.load(open(r"examples/7p-ep4148478b1-emb2-seed.json"))
# patent surf 14 -> seed index 10
for label, ps, si in [("L6f",14,10)]:
    asp=em.ASPHE[ps]; got=(seed["surfaces"][si]["asphere"]+[0.0]*14)[:14]
    for n in range(4,32,2):
        exp=asp.get(f"A{n}",0.0)*s**(1-n)
        g=got[(n-4)//2]
        if abs(g-exp)>1e-12:
            print(label, "A",n, "patent", asp.get(f"A{n}"), "expected scaled", exp, "seed", g, "diff", g-exp)
