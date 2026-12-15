import sys, json, pathlib, warnings, numpy as np, time
warnings.filterwarnings("ignore")
root=pathlib.Path(r"C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design")
sys.path.insert(0,str(root/"engine")); sys.path.insert(0,str(root/"experiments"/"modeling"))
from backends import OptilandBackend
import vignette_metrics as vm
lens=json.load(open(root/"experiments/ep-patent/candidates/ep4148478b1-emb2-anchor.json"))
settings={"device":"cpu","pixel_pitch_um":1.0,"wavelength_um":0.5876,"pupil_grid":32,"curve":False}
for aimer in ("iterative","robust"):
    o=OptilandBackend().build(lens,settings)
    t0=time.time()
    res=vm.measure(o, len(lens["surfaces"])+1, fields=(0.3,0.5,0.8), n_rings=5, aimer=aimer)
    vm.report(f"EP emb2 anchor aimer={aimer} ({time.time()-t0:.1f}s)", res)
