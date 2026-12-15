import sys, json, pathlib, warnings, numpy as np
warnings.filterwarnings("ignore")
root=pathlib.Path(r"C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design")
sys.path.insert(0,str(root/"experiments"/"modeling")); sys.path.insert(0,str(root/"experiments"/"optimizer")); sys.path.insert(0,str(root/"engine"))
import live_mtf as lm
from robust_intersection import install_robust_distance
import opt_core as C
C.DEFAULT_ROBUST_ASPHERE=True
for label,path in [("EP2_anchor",root/"experiments/ep-patent/candidates/ep4148478b1-emb2-anchor.json"),("EP2_opt2",root/"experiments/ep-patent/candidates/ep4148478b1-emb2-opt2.json")]:
    lens=json.load(open(path))
    # engine build + robust aimer + robust intersection
    o=lm.build_optic(lens); o.ray_tracer.set_aiming("robust"); install_robust_distance(o, samples=401)
    # optimizer build + stop aimer + robust intersection
    o2=C.build_optic(lens, wavelengths=(0.55,), fields=(0.0,0.3,0.5,0.7,1.0), stop_aimer=True)
    print("\n==",label)
    for tag,oo in [("engine+robustI",o),("optimizer+stop+robustI",o2)]:
        for strat in ("chief_ray","centroid","best_fit"):
            try:
                row=lm.live_mtf_field(oo, field=0.8, wavelength_um=0.55, frequency_lp_mm=125.0, num_rays=32, strategy=strat)
                if "error" in row:
                    print(tag,strat,"ERR",row["error"],"fill",row.get("pupil_fill"))
                else:
                    print(tag,strat,"fill",round(row["pupil_fill"],3),"live",row["live_samples"],"NAeff",round(row["na_effective"],3),"S/T",round(row["mtf_live_sagittal"],3),round(row["mtf_live_tangential"],3),"diffS/T",round(row["mtf_live_diffraction_sagittal"],3),round(row["mtf_live_diffraction_tangential"],3),"cond",f"{row['zernike_condition']:.1e}")
            except Exception as e:
                print(tag,strat,"EXC",type(e).__name__,e)
