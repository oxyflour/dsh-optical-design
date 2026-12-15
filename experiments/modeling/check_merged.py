import json
res=json.load(open(r"experiments/modeling/live_mtf_results.json"))
for c in res:
    rows=[r for r in c["rows"] if abs(float(r.get("field",-1))-0.8)<1e-9 and abs(float(r.get("wavelength_um",0))-0.588)<1e-6 and r.get("strategy")=="chief_ray"]
    print(c["label"], "chief 0.8/588 rows:", len(rows), [(r.get("solver"), round(r.get("pupil_fill",-1),3), round(r.get("mtf_live_sagittal",-1),3), round(r.get("mtf_live_tangential",-1),3)) for r in rows], "robust_note", bool(c.get("robust_0p8_note")))
