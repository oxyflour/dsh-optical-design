import json
for f in ("live_mtf_results.json","live_mtf_spectral.json"):
    res=json.load(open("experiments/modeling/"+f))
    print("\n",f)
    for c in res:
        for row in c["rows"]:
            if row.get("strategy")=="chief_ray" and abs(float(row.get("field",-1)))<1e-9 and abs(float(row.get("wavelength_um",0))-0.55)<1e-6 or (row.get("strategy")=="chief_ray" and abs(float(row.get("field",-1)))<1e-9 and abs(float(row.get("wavelength_um",0))-0.588)<1e-6):
                if "error" not in row:
                    print(c["label"], row["wavelength_um"], "S", round(row["mtf_live_sagittal"],5), "T", round(row["mtf_live_tangential"],5), "fill", round(row["pupil_fill"],4), "diff", round(row["mtf_live_diffraction_sagittal"],5))
