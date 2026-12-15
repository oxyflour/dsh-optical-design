import json
res=json.load(open(r"experiments/modeling/live_mtf_results.json"))
for c in res:
    solvers=sorted({r.get("solver") for r in c["rows"]})
    print(c["label"], "solvers:", solvers, "has 0.8 robust:", any(r.get("solver","").startswith("robust") and abs(float(r.get("field",-1))-0.8)<1e-9 for r in c["rows"]))
