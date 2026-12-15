import sys, json, pathlib, warnings, numpy as np
warnings.filterwarnings("ignore")
root=pathlib.Path(r"C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design")
sys.path.insert(0,str(root/"engine"))
from backends import OptilandBackend
lens=json.loads((root/"experiments/ep-patent/candidates/ep4148478b1-emb2-anchor.json").read_text(encoding="utf8"))
settings={"device":"cpu","pixel_pitch_um":1.0,"wavelength_um":0.5876,"pupil_grid":32,"curve":False}
o=OptilandBackend().build(lens,settings); o.ray_tracer.set_aiming("robust")
img=len(lens["surfaces"])+1
for f in (0.3,0.5,0.7,0.8):
    pp=np.array([0.0])
    o.trace_generic(0.0,f,pp,pp,0.5876)
    print("f",f,"chief image x/y/i=", [float(np.asarray(a)[0]) for a in (o.surfaces.x[img],o.surfaces.y[img],o.surfaces.intensity[img])],
          "chief finite per surf", [bool(np.isfinite(np.asarray(o.surfaces.x[i])[0])) for i in range(len(o.surfaces))])
    o.trace(0.0,f,0.5876,num_rays=32,distribution="uniform")
    i=np.asarray(o.surfaces.intensity[img]).ravel(); x=np.asarray(o.surfaces.x[img]).ravel(); y=np.asarray(o.surfaces.y[img]).ravel()
    fin=np.isfinite(x)&np.isfinite(y); live=fin&(i>0)
    print("   uniform32: total",len(i),"finite",fin.sum(),"live",live.sum(),"fill",live.sum()/len(i))
    # also 16
    o.trace(0.0,f,0.5876,num_rays=16,distribution="uniform")
    i=np.asarray(o.surfaces.intensity[img]).ravel(); x=np.asarray(o.surfaces.x[img]).ravel(); y=np.asarray(o.surfaces.y[img]).ravel()
    fin=np.isfinite(x)&np.isfinite(y); live=fin&(i>0)
    print("   uniform16: total",len(i),"finite",fin.sum(),"live",live.sum(),"fill",live.sum()/len(i))
