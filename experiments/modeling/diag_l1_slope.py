import sys, warnings, numpy as np
warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import ep_model as em
o, info = em.build_optic(scale=5.52/5.47, fno=1.78, front_stop="plane", internal_stops=True, lens_apertures=None)
geom=o.surfaces[2].geometry
s=info["scale"]
def sz(y): return 0.586*s + geom.sag(0,y)
for y in [1.55,1.60,1.65,1.658,1.70,1.75,1.8,1.9,2.0]:
    h=1e-4
    d=(sz(y+h)-sz(y-h))/(2*h)
    print(f"y={y:.3f} z={sz(y):.4f} dz/dy={d:.4f} ray_dz/dy(for slope .916)={1/0.916:.4f}")
# residual along z for the Py=0.3 ray
ystop=0.465; slope=np.tan(np.radians(42.5))
zs=np.linspace(0.0,2.0,41)
y=ystop+slope*zs
res=sz(y)-zs
print("residual sample:", [(round(float(z),2), round(float(r),4)) for z,r in zip(zs[::2],res[::2])])
# conic seed root
print("conic domain check: 1-(1+k)(c r)^2 at y=1.658:", 1-(1+geom.k)*(y/geom.radius)**2)
