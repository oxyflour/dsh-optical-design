import json
res=json.load(open(r'experiments/modeling/live_mtf_results.json'))
for c in res:
    print("\n==", c["label"], "==")
    for row in c["rows"]:
        if row.get("strategy")!="chief_ray": continue
        if "error" in row:
            print(" wl",row.get("wavelength_um"),"f",row.get("field"),"ERR",row["error"],"fill",row.get("pupil_fill"))
        else:
            print(f" wl={row['wavelength_um']:.3f} f={row['field']:.2f} fill={row['pupil_fill']:.3f} NAeff={row['na_effective']:.3f} S/T={row['mtf_live_sagittal']:.3f}/{row['mtf_live_tangential']:.3f} diffS/T={row['mtf_live_diffraction_sagittal']:.3f}/{row['mtf_live_diffraction_tangential']:.3f} resid={row['fit_residual_rms_waves']:.3f}")
print("\n\n=== 0.80F by strategy (all candidates) ===")
for c in res:
    print("\n==", c["label"], "==")
    for row in c["rows"]:
        if abs(float(row.get("field",-1))-0.8)>1e-9: continue
        if abs(float(row.get("wavelength_um",-1))-0.588)>1e-6: continue
        if "error" in row:
            print(f"  {row.get('strategy')}: ERR {row['error']}")
        else:
            print(f"  {row['strategy']}: fill={row['pupil_fill']:.3f} NAeff={row['na_effective']:.3f} S/T={row['mtf_live_sagittal']:.3f}/{row['mtf_live_tangential']:.3f} diffS/T={row['mtf_live_diffraction_sagittal']:.3f}/{row['mtf_live_diffraction_tangential']:.3f} cond={row['zernike_condition']:.1e}")
