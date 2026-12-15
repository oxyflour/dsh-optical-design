import json
for fn in ("live_mtf_results.json","live_mtf_spectral.json"):
    res=json.load(open("experiments/modeling/"+fn))
    print("\n",fn)
    for c in res:
        vals={}
        for row in c["rows"]:
            if row.get("strategy")!="chief_ray" or "error" in row: continue
            if abs(float(row.get("field",-1)))<1e-9:
                vals[round(float(row["wavelength_um"]),3)]=round(row["mtf_live_sagittal"],5)
        if vals: print(c["label"], vals)
