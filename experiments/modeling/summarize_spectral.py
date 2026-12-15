import json
res=json.load(open(r'experiments/modeling/live_mtf_spectral.json'))
for c in res:
    print("\n==", c["label"], "==")
    for row in c["rows"]:
        if row.get("strategy")!="chief_ray": continue
        if "error" in row:
            print(f" wl={row['wavelength_um']:.3f} f={row['field']:.2f} ERR {row['error']}")
        else:
            print(f" wl={row['wavelength_um']:.3f} f={row['field']:.2f} fill={row['pupil_fill']:.3f} NAeff={row['na_effective']:.3f} S/T={row['mtf_live_sagittal']:.3f}/{row['mtf_live_tangential']:.3f} diffS/T={row['mtf_live_diffraction_sagittal']:.3f}/{row['mtf_live_diffraction_tangential']:.3f}")
