import json
res=json.load(open(r"experiments/modeling/live_mtf_robust_0p8.json"))
for c in res:
    print("\n==",c["label"],"==")
    for cfg in ("standard_engine","robust_stop"):
        for wl in ("0.55","0.588"):
            rows=c["configs"][cfg][wl]
            for row in rows:
                strat=row.get("strategy")
                if "error" in row:
                    print(f" {cfg} {wl} {strat}: ERR {row['error']} fill={row.get('pupil_fill')} trace_valid={row.get('trace_valid_fraction')}")
                else:
                    print(f" {cfg} {wl} {strat}: fill={row['pupil_fill']:.3f} live={row['live_samples']} trace_valid={row.get('trace_valid_fraction'):.3f} NAeff={row['na_effective']:.3f} S/T={row['mtf_live_sagittal']:.3f}/{row['mtf_live_tangential']:.3f} cond={row['zernike_condition']:.1e}")
