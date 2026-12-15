import sys, warnings, numpy as np, json, pathlib
warnings.filterwarnings("ignore")
root=pathlib.Path(r"C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design")
sys.path.insert(0,str(root/"engine"))
from backends import OptilandBackend
seed=json.loads((root/"examples/7p-ep4148478b1-emb2-seed.json").read_text(encoding="utf8"))
settings={"device":"cpu","pixel_pitch_um":1.0,"wavelength_um":0.588,"pupil_grid":32,"curve":False}
o=OptilandBackend().build(seed,settings)
for f in (0.5,0.7,0.8,0.9,0.95,1.0):
    try:
        pp=np.array([0.0]); o.trace_generic(0.0,f,pp,pp,0.588)
        img=len(seed["surfaces"])+1
        print("seed chief f",f,"y_img",round(float(o.surfaces.y[img][0]),3),"z_img",round(float(o.surfaces.z[img][0]),3),
              "r@L5b",round(float(np.hypot(o.surfaces.x[10][0],o.surfaces.y[10][0])),3),
              "finite_img",bool(np.isfinite(o.surfaces.y[img][0])))
    except Exception as e:
        print("seed f",f,"EXC",e)
