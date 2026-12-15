import json, pathlib, sys, warnings
warnings.filterwarnings("ignore")
ROOT=pathlib.Path(r"C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design")
sys.path.insert(0,str(ROOT/"experiments"/"modeling"))
import live_mtf as lm
path=ROOT/"experiments/us-patent/candidates/ex3-field08-bfpolish.json"
rec={"label":"us_ex3_field08_bfpolish","file":str(path),"configs":{}}
for cname,cfg in [("standard_engine",dict(robust_intersection=False,stop_aimer=False)),("robust_stop",dict(robust_intersection=True,stop_aimer=True))]:
    rec["configs"][cname]={}
    for wl in (0.55,0.588):
        print("evaluating",cname,wl)
        res=lm.evaluate_candidate(path, fields=(0.8,), wavelengths=(wl,), strategies=("chief_ray","centroid","best_fit"),
                                  robust_intersection=cfg["robust_intersection"], stop_aimer=cfg["stop_aimer"], with_trace_valid=True)
        rec["configs"][cname][f"{wl}"]=res["rows"]
# append to comparison JSON
p=ROOT/"experiments/modeling/live_mtf_robust_0p8.json"
data=json.loads(p.read_text(encoding="utf8"))
data=[x for x in data if x.get("label")!="us_ex3_field08_bfpolish"]
data.append(rec)
p.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding="utf8")
print("wrote",p)
for cfg in ("standard_engine","robust_stop"):
    for wl in ("0.55","0.588"):
        for row in rec["configs"][cfg][wl]:
            if row.get("strategy")!="chief_ray": continue
            if "error" in row:
                print(cfg,wl,"ERR",row["error"],"trace_valid",row.get("trace_valid_fraction"))
            else:
                print(cfg,wl,"fill",round(row["pupil_fill"],3),"trace_valid",row.get("trace_valid_fraction"),"MTF",round(row["mtf_live_sagittal"],3),round(row["mtf_live_tangential"],3))
