import sys, json, pathlib, warnings, numpy as np
warnings.filterwarnings("ignore")
root=pathlib.Path(r"C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design")
sys.path.insert(0,str(root/"engine")); sys.path.insert(0,str(root/"experiments"/"modeling")); sys.path.insert(0,str(root/"experiments"/"ep-patent"))
from backends import OptilandBackend
from lenslab import *  # noqa
import vignette_metrics as vm
lens=json.load(open(root/"experiments/ep-patent/candidates/ep4148478b1-emb2-anchor.json"))
settings={"device":"cpu","pixel_pitch_um":1.0,"wavelength_um":0.5876,"pupil_grid":32,"curve":False}
for aimer in ("paraxial","robust"):
    o=OptilandBackend().build(lens,settings)
    res=vm.measure(o, len(lens["surfaces"])+1, fields=(0,0.3,0.5,0.7,0.8,1.0), n_rings=5, aimer=aimer)
    vm.report(f"EP emb2 anchor aimer={aimer}", res)
