import sys, json, pathlib, warnings, numpy as np
warnings.filterwarnings("ignore")
root=pathlib.Path(r"C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design")
sys.path.insert(0,str(root/"experiments"/"modeling")); sys.path.insert(0,str(root/"engine"))
import live_mtf as lm
from optiland.mtf import SampledMTF
lens=json.load(open(root/"experiments/ep-patent/candidates/ep4148478b1-emb2-opt2.json"))
o=lm.build_optic(lens); o.ray_tracer.set_aiming("robust")
for wl in (0.55,0.588):
    for strat in ("chief_ray","centroid","best_fit"):
        row=lm.live_mtf_field(o, field=0.0, wavelength_um=wl, num_rays=32, strategy=strat)
        print("live", wl, strat, "fill",row["pupil_fill"], "S/T", round(row["mtf_live_sagittal"],4), round(row["mtf_live_tangential"],4), "diff", round(row["mtf_live_diffraction_sagittal"],4))
    try:
        m=SampledMTF(o, field=(0.0), wavelength=wl, num_rays=32)
        vals=m.calculate_mtf([(125,0),(0,125)])
        print("engine SampledMTF", wl, "S/T", round(float(vals[0]),4), round(float(vals[1]),4), "fill", np.mean(np.asarray(m.intensity)>0))
    except Exception as e:
        print("engine error", wl, e)
