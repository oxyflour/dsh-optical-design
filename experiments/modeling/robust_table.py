import json
res=json.load(open(r"experiments/modeling/live_mtf_robust_0p8.json"))
by={c["label"]:c for c in res}
labels=["ep_emb2_anchor","ep_emb2_opt2","ep_emb5_anchor","ep_emb5_opt2","us_ex3_field08","web_latest","us_ex3_field08_bfpolish"]
def find(c,cfg,wl,strat):
    return next(r for r in c["configs"][cfg][wl] if r.get("strategy")==strat)
print("| Candidate | wl | std trace-valid | std chief fill/status | robust trace-valid | robust live fill | NA_eff | robust chief MTF S/T | robust diffraction S/T |")
print("|---|---:|---:|---|---:|---:|---:|---|---|")
for lab in labels:
    c=by[lab]
    for wl in ("0.55","0.588"):
        s=find(c,"standard_engine",wl,"chief_ray")
        r=find(c,"robust_stop",wl,"chief_ray")
        st=find(c,"standard_engine",wl,"centroid")
        s_tv=s.get("trace_valid_fraction")
        s_fill=st.get("pupil_fill") if "error" not in st else None
        s_status="chief ERR" if "error" in s else "chief OK"
        print(f"| {lab} | {wl} | {s_tv:.3f} | {s_status}; centroid fill {s_fill:.3f} | {r.get('trace_valid_fraction',0):.3f} | {r['pupil_fill']:.3f} | {r['na_effective']:.3f} | {r['mtf_live_sagittal']:.3f}/{r['mtf_live_tangential']:.3f} | {r['mtf_live_diffraction_sagittal']:.3f}/{r['mtf_live_diffraction_tangential']:.3f} |")
