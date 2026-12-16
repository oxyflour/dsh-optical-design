"""Test different Newton initial guesses for AD asphere intersections."""
import json, pathlib, sys, time
import torch
ROOT = pathlib.Path(r'C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design')
sys.path.insert(0, str(ROOT / 'engine'))
from store import Store
from backends import settings_normalize
import ad

DB = r'C:\Users\oxyfl\.dsh\optical-design\library.sqlite3'
lens = Store(DB).get(sys.argv[1] if len(sys.argv) > 1 else '421c95467ae64df1')['lens']
st = settings_normalize({'device': 'cuda', 'wavelength_um': 0.55, 'pixel_pitch_um': 1.0,
                         'pupil_grid': 32, 'curve': False, 'ray_aiming': 'robust'})
target = json.loads((ROOT / 'examples/7p-target.json').read_text(encoding='utf-8'))


def make_intersect(init_factor, iters=6, clamp_low=False):
    def _intersect(x, y, z, L, M, N, z_s, c1, k1, coef1, degree, _iters=None):
        niter = iters if _iters is None else _iters
        tc = (z_s - z) / N
        t = tc * init_factor
        eps = 1e-9
        with torch.no_grad():
            td = t
            for _ in range(niter):
                xk = x + td * L
                yk = y + td * M
                sag, sx, sy, _v, _b = ad._sag_grad(xk, yk, c1, k1, coef1, degree)
                F = z + td * N - z_s - sag
                dF = N - (sx * L + sy * M)
                dF = torch.where(torch.abs(dF) < eps,
                                 torch.where(dF >= 0, torch.full_like(dF, eps), torch.full_like(dF, -eps)), dF)
                td = td - F / dF
                if clamp_low:
                    td = torch.clamp(td, min=0.0)
            td = td.detach()
        xk = x + td * L
        yk = y + td * M
        sag, sx, sy, sv, barrier = ad._sag_grad(xk, yk, c1, k1, coef1, degree)
        F = z + td * N - z_s - sag
        dF = (N - (sx * L + sy * M)).detach()
        dF = torch.where(torch.abs(dF) < eps,
                         torch.where(dF >= 0, torch.full_like(dF, eps), torch.full_like(dF, -eps)), dF)
        tt = td - F / dF
        return x + tt * L, y + tt * M, z + tt * N, tt, sv, barrier
    return _intersect


orig = ad._intersect
variants = [
    ('current', None),
    ('zero', (0.0, 6, False)),
    ('half', (0.5, 6, False)),
    ('quarter', (0.25, 6, False)),
    ('zero10', (0.0, 12, False)),
    ('zero_noclampneg', (0.0, 12, True)),
]
for name, spec in variants:
    ad._intersect = orig if spec is None else make_intersect(*spec)
    t0 = time.perf_counter()
    try:
        m = ad.batched_analyze(lens, st, 'mtf', [0.0, 0.3, 0.5, 0.8])
        print(name, 'IH', round(m['image_height_real_mm'], 5),
              'MTF', [(r['field'], round(r['sagittal'], 3), round(r['tangential'], 3)) for r in m['mtf']],
              'time', round(time.perf_counter() - t0, 2), flush=True)
    except Exception as e:
        print(name, 'ERROR', type(e).__name__, e, flush=True)
ad._intersect = orig
