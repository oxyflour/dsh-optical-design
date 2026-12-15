import sys, json, pathlib, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import live_mtf as lm
lens=json.load(open(r"experiments/ep-patent/candidates/ep4148478b1-emb2-anchor.json"))
o=lm.build_optic(lens); o.ray_tracer.set_aiming("robust")
for strat in ("chief_ray","centroid","best_fit"):
    for f in (0.0,0.3,0.5,0.8):
        try:
            row=lm.live_mtf_field(o, field=f, wavelength_um=0.588, num_rays=32, strategy=strat)
            if "error" in row:
                print(strat, f, "ERR", row["error"], "fill", row.get("pupil_fill"))
            else:
                print(strat, f, "fill", round(row["pupil_fill"],3), "NAeff", round(row["na_effective"],3),
                      "S/T", round(row["mtf_live_sagittal"],4), round(row["mtf_live_tangential"],4),
                      "diffS/T", round(row["mtf_live_diffraction_sagittal"],4), round(row["mtf_live_diffraction_tangential"],4),
                      "terms", row["zernike_terms"], "cond", f"{row['zernike_condition']:.1e}", "resid", round(row["fit_residual_rms_waves"],3))
        except Exception as e:
            print(strat, f, "EXC", type(e).__name__, e)
