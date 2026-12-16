"""Trace the full-field chief ray with both the modeling robust solver and the AD tracer."""
import json, pathlib, sys, math
import numpy as np
import torch
ROOT = pathlib.Path(r'C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design')
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'experiments' / 'optimizer'))
from store import Store
import opt_core as C
import ad
from model import sag as ir_sag

DB = r'C:\Users\oxyfl\.dsh\optical-design\library.sqlite3'
lens = Store(DB).get(sys.argv[1] if len(sys.argv) > 1 else '421c95467ae64df1')['lens']
wl = 0.55
# Modeling robust trace
C.DEFAULT_ROBUST_ASPHERE = True
o = C.build_optic(lens, wavelengths=(wl,), fields=(0, 0.3, 0.5, 0.7, 1.0),
                  stop_aimer=True, robust_asphere=True)
with np.errstate(all='ignore'):
    o.trace_generic(0.0, 1.0, 0.0, 0.0, wl)
print('MODEL surface y/x/z (chief 1.0F)')
for s in range(1, len(lens['surfaces']) + 2):
    try:
        print(s, float(o.surfaces.x[s, 0]), float(o.surfaces.y[s, 0]), float(o.surfaces.z[s, 0]))
    except Exception as e:
        print(s, 'ERR', e)

# AD tracer chief ray
N = len(lens['surfaces'])
dtype = torch.float64
dev = torch.device('cpu')
c = torch.tensor([s['curvature'] for s in lens['surfaces']], dtype=dtype).view(1, -1)
k = torch.tensor([s['conic'] for s in lens['surfaces']], dtype=dtype).view(1, -1)
coef = torch.zeros((1, N, ad.MAX_COEF), dtype=dtype)
for j, s in enumerate(lens['surfaces']):
    for i, v in enumerate(list(s.get('asphere', []))[:ad.MAX_COEF - 1]):
        coef[0, j, i + 1] = float(v)
thick = torch.tensor([s['thickness_mm'] for s in lens['surfaces']], dtype=dtype).view(1, -1)
degree = 0
for s in lens['surfaces']:
    for i, v in enumerate(s.get('asphere', [])):
        if v != 0:
            degree = max(degree, i + 1)
n_after = ad._material_indices(lens, wl)
zpos = torch.zeros((1, N), dtype=dtype)
zpos[0, 1:] = torch.cumsum(thick[0, :-1], dim=0)
zimg = torch.sum(thick, dim=1)
fdeg = 1.0 * lens['fov_deg'] / 2.0
ty = math.tan(math.radians(fdeg))
norm = math.sqrt(ty * ty + 1.0)
L = torch.tensor([0.0], dtype=dtype)
M = torch.tensor([ty / norm], dtype=dtype)
Nd = torch.tensor([1.0 / norm], dtype=dtype)
Px = torch.zeros(1, dtype=dtype); Py = torch.zeros(1, dtype=dtype)
rstop = lens['epd_mm'] / 2.0
xs = (Px * rstop).view(1, 1, 1); ys = (Py * rstop).view(1, 1, 1)
c0, k0, co0 = c[:, 0].view(1, 1, 1), k[:, 0].view(1, 1, 1), coef[:, 0, :]
z, _, _, sv, barrier = ad._sag_grad(xs, ys, c0, k0, co0, degree)
x, y = xs, ys
Lf = L.view(1, 1, 1); Mf = M.view(1, 1, 1); Nf = Nd.view(1, 1, 1)
L, M, Nd, ok, b2 = ad._refract(Lf, Mf, Nf, x, y, z, c0, k0, co0, 1.0, n_after[0], degree)
print('AD after S1', float(x), float(y), float(z), 'dir', float(L), float(M), float(Nd))
for s in range(1, N):
    cs = c[:, s].view(1, 1, 1); ks = k[:, s].view(1, 1, 1); cos = coef[:, s, :]
    z_s = zpos[:, s].view(1, 1, 1)
    x, y, z, tt, sv2, b1 = ad._intersect(x, y, z, L, M, Nd, z_s, cs, ks, cos, degree)
    print('AD at S%d' % (s + 1), float(x), float(y), float(z), 't', float(tt))
    L, M, Nd, ok, b2 = ad._refract(L, M, Nd, x, y, z, cs, ks, cos,
                                   n_after[s - 1], n_after[s], degree)
t_img = (zimg.view(1, 1, 1) - z) / Nd
ximg = x + t_img * L; yimg = y + t_img * M
print('AD image', float(ximg), float(yimg), 'z', float(zimg))
