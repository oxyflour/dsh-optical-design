import sys, warnings, numpy as np
warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import us_model as um
from robust_trace import _install_robust_distance
o, info = um.build_optic(front_stop="plane", lens_apertures=None)
_install_robust_distance(o)
f=1.0; py=np.array([0.2]); px=np.array([0.0])
o.trace_generic(0.0,f,px,py,0.5876)
s2=o.surfaces[2]; s3=o.surfaces[3]
print("surface2 finite:", [float(a[0]) for a in (s2.x,s2.y,s2.z,s2.L,s2.M,s2.N)])
print("surface3 finite:", [float(a[0]) for a in (s3.x,s3.y,s3.z,s3.L,s3.M,s3.N)])
geom3=s3.geometry
z3=float(geom3.cs.z)
print("z3",z3,"R",geom3.radius,"k",geom3.k)
# state after surface 2
x0=float(np.asarray(s2.x)[0]); y0=float(np.asarray(s2.y)[0]); z0=float(np.asarray(s2.z)[0])
L=float(np.asarray(s2.L)[0]); M=float(np.asarray(s2.M)[0]); N=float(np.asarray(s2.N)[0])
print("dir",L,M,N)
# scan t
ts=np.linspace(0,3.0,30001)
xs=x0+L*ts; ys=y0+M*ts; zs=z0+N*ts
with np.errstate(all='ignore'):
    F=geom3.sag(xs,ys) - (zs - z3)
idx=np.flatnonzero(np.isfinite(F))
print("finite F count",idx.size,"F range",np.nanmin(F),np.nanmax(F))
# roots sign changes
prod=F[:-1]*F[1:]
roots=np.flatnonzero(np.isfinite(prod)&(prod<=0))
print("root t first few",ts[roots[:5]] if roots.size else "none", "r at roots", [float(np.hypot(xs[i],ys[i])) for i in roots[:5]])
# radius of surface3 at the first root
if roots.size:
    i=roots[0]; print("root t",ts[i],"r",float(np.hypot(xs[i],ys[i])),"z_local",float(zs[i]-z3))
