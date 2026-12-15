import sys, warnings, json
warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import live_mtf as lm
configs=[
 ("A_engine_standard", dict(robust_intersection=False, stop_aimer=False)),
 ("B_stopaimer_standard", dict(robust_intersection=False, stop_aimer=True)),
 ("C_engine_robustI", dict(robust_intersection=True, stop_aimer=False)),
 ("D_stopaimer_robustI", dict(robust_intersection=True, stop_aimer=True)),
]
for label,path in [("EP2_anchor",r"experiments/ep-patent/candidates/ep4148478b1-emb2-anchor.json"),("EP2_opt2",r"experiments/ep-patent/candidates/ep4148478b1-emb2-opt2.json")]:
    print("\n=====",label)
    for cname,cfg in configs:
        res=lm.evaluate_candidate(path, fields=(0.8,), wavelengths=(0.55,), strategies=("chief_ray","centroid","best_fit"), robust_intersection=cfg["robust_intersection"], stop_aimer=cfg["stop_aimer"], with_trace_valid=True)
        print("--",cname)
        for row in res["rows"]:
            tv=row.get("trace_valid_fraction")
            if "error" in row:
                print(row["strategy"],"ERR",row["error"],"fill",row.get("pupil_fill"),"trace_valid",tv)
            else:
                print(row["strategy"],"fill",round(row["pupil_fill"],3),"live",row["live_samples"],"trace_valid",tv,"NAeff",round(row["na_effective"],3),"S/T",round(row["mtf_live_sagittal"],3),round(row["mtf_live_tangential"],3),"cond",f"{row['zernike_condition']:.1e}")
