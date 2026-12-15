import sys, json, pathlib, warnings, numpy as np
warnings.filterwarnings("ignore")
root=pathlib.Path(r"C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design")
sys.path.insert(0,str(root/"experiments"/"modeling")); sys.path.insert(0,str(root/"engine"))
import live_mtf as lm
from optiland.mtf import SampledMTF
for label,path in [("us_ex3",root/"experiments/us-patent/candidates/us11635587-ex3-field08-seed.json"),("web_latest",root/"experiments/web-seeds/candidates/cn114721126a-emb2-adapted.json")]:
    lens=json.load(open(path)); o=lm.build_optic(lens); o.ray_tracer.set_aiming("robust")
    print("\n",label)
    for wl in (0.55,0.588):
        for f in (0.3,0.5,0.8):
            try:
                m=SampledMTF(o, field=(0.0,f), wavelength=wl, num_rays=32)
                vals=m.calculate_mtf([(125,0),(0,125)])
                fill=np.mean(np.asarray(m.intensity)>0)
                print("standard",wl,f,"S/T",round(float(vals[0]),4),round(float(vals[1]),4),"fill",round(float(fill),3))
            except Exception as e:
                print("standard",wl,f,"ERR",type(e).__name__,e)
            row=lm.live_mtf_field(o, field=f, wavelength_um=wl, num_rays=32, strategy="chief_ray")
            if "error" in row:
                print("  live chief ERR",row["error"])
            else:
                print("  live chief", "S/T",round(row["mtf_live_sagittal"],4),round(row["mtf_live_tangential"],4),"fill",round(row["pupil_fill"],3))
