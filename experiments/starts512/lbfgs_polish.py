"""LBFGS polish on the full plugin merit, using the corrected AD tracer.

Variable set mirrors the earlier off-axis asphere polish: all curvatures,
A4-A10 on S7/S8/S9/S10/S13/S14, and conics on S13/S14.
"""
import argparse, json, pathlib, sys, time
import numpy as np
import torch
ROOT = pathlib.Path(r'C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design')
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'experiments' / 'optimizer'))
from store import Store
from backends import settings_normalize
from model import geometry, validate, patch
from optimize import parse_variables, merit
import ad
import opt_core as C

DB = r'C:\Users\oxyfl\.dsh\optical-design\library.sqlite3'
TARGET = json.loads((ROOT / 'examples/7p-target.json').read_text(encoding='utf-8'))


def make_vars(lens, kind):
    variables = []
    def add_asphere(i, keys, factor):
        s = lens['surfaces'][i - 1]
        for key in keys:
            j = (int(key[1:]) - 4) // 2
            cur = s['asphere'][j] if j < len(s['asphere']) else 0.0
            delta = max(5e-5, abs(cur) * factor)
            variables.append({'surface': i, 'parameter': key,
                              'min': max(-100, cur - delta), 'max': min(100, cur + delta)})
    for i, s in enumerate(lens['surfaces'], 1):
        variables.append({'surface': i, 'parameter': 'curvature',
                          'min': max(-5, s['curvature'] - 0.05),
                          'max': min(5, s['curvature'] + 0.05)})
    if kind == 'offaxis':
        for i in (7, 8, 9, 10, 13, 14):
            add_asphere(i, ('A4', 'A6', 'A8', 'A10'), 0.4)
    elif kind == 'polish':
        for i, s in enumerate(lens['surfaces'], 1):
            variables.append({'surface': i, 'parameter': 'thickness_mm',
                              'min': max(0.001, s['thickness_mm'] - 0.05),
                              'max': min(100, s['thickness_mm'] + 0.05)})
        for i in (1, 2, 7, 8):
            add_asphere(i, ('A4', 'A6'), 0.4)
        for i in (13, 14):
            add_asphere(i, ('A8',), 0.4)
    elif kind == 'conic':
        for i in range(1, 13):
            s = lens['surfaces'][i - 1]
            variables.append({'surface': i, 'parameter': 'conic',
                              'min': max(-1000, s['conic'] - 0.5),
                              'max': min(1000, s['conic'] + 0.5)})
        for i in (1, 2, 7, 8, 13, 14):
            add_asphere(i, ('A4', 'A6'), 0.4)
    elif kind == 'high':
        for i in (7, 8, 13, 14):
            add_asphere(i, ('A4', 'A6', 'A8', 'A10', 'A12', 'A14'), 0.4)
    else:
        raise ValueError('unknown varset ' + kind)
    for i in (13, 14):
        s = lens['surfaces'][i - 1]
        variables.append({'surface': i, 'parameter': 'conic',
                          'min': max(-1000, s['conic'] - 0.5),
                          'max': min(1000, s['conic'] + 0.5)})
    return variables


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--parent-id', required=True)
    ap.add_argument('--tag', required=True)
    ap.add_argument('--weight', type=float, default=1.0)
    ap.add_argument('--varset', choices=['offaxis', 'polish', 'conic', 'high'], default='offaxis')
    ap.add_argument('--outer', type=int, default=15)
    ap.add_argument('--max-iter', type=int, default=20)
    ap.add_argument('--lr', type=float, default=1.0)
    ap.add_argument('--out-dir', default=str(ROOT / 'experiments/starts512/runs'))
    args = ap.parse_args()

    lens = Store(DB).get(args.parent_id)['lens']
    variables = make_vars(lens, args.varset)
    specs = parse_variables(lens, variables)
    P = len(specs)
    print('parent', args.parent_id, lens['name'], 'vars', P, 'weight', args.weight, flush=True)
    settings = settings_normalize({'device': 'cuda', 'wavelength_um': 0.55, 'pixel_pitch_um': 1.0,
                                   'pupil_grid': 32, 'curve': False, 'ray_aiming': 'robust'})
    dev = torch.device('cuda')
    dtype = torch.float64
    N = len(lens['surfaces'])
    n_after = ad._material_indices(lens, 0.55)
    c0 = torch.tensor([s['curvature'] for s in lens['surfaces']], dtype=dtype, device=dev)
    k0 = torch.tensor([s['conic'] for s in lens['surfaces']], dtype=dtype, device=dev)
    coef0 = torch.zeros((N, ad.MAX_COEF), dtype=dtype, device=dev)
    for j, s in enumerate(lens['surfaces']):
        for i, v in enumerate(s.get('asphere', [])[:ad.MAX_COEF - 1]):
            coef0[j, i + 1] = float(v)
    thick0 = torch.tensor([s['thickness_mm'] for s in lens['surfaces']], dtype=dtype, device=dev)
    semi = [float(s['semi_diameter_mm']) for s in lens['surfaces']]
    epd = float(lens['epd_mm'])
    fov = float(lens['fov_deg'])
    degree = 0
    for s in lens['surfaces']:
        for i, v in enumerate(s.get('asphere', [])):
            if v != 0:
                degree = max(degree, i + 1)
    for _i, key, _lo, _hi in specs:
        if key in ad.DEG_PER_ASPHERE:
            degree = max(degree, ad.DEG_PER_ASPHERE[key])
    u0 = np.array([(float(ad.get_parameter(lens, surf, key)) - lo) / (hi - lo)
                   for surf, key, lo, hi in specs], dtype=np.float64)
    theta = torch.nn.Parameter(torch.tensor(u0, dtype=dtype, device=dev))
    base = (c0, k0, coef0, thick0)
    fields = (0.0, 0.3, 0.5, 0.8, 1.0)
    target_idx = [0, 1, 2, 3]
    freq = 125.0
    grid = 32
    Px1 = torch.zeros(1, dtype=dtype, device=dev)
    Py1 = torch.zeros(1, dtype=dtype, device=dev)

    def lossf(th):
        c, k, coef, thick = ad._apply_theta(base, th.unsqueeze(0), specs, 1, lens)
        par = ad._paraxial(c, k, coef, thick, epd, n_after)
        geo = ad._geometry_penalty(c, k, coef, thick, semi, degree)
        sag3, tan3, pen, bar = ad._custom_mtf(c, k, coef, thick, epd, fov, n_after, 0.55,
                                              fields, grid, degree, semi, par, freq, target_idx)
        sag = sag3[0, :, 0]
        tan = tan3[0, :, 0]
        trc = ad._trace_full(c, k, coef, thick, epd, fov, (1.0,), Px1, Py1, n_after,
                             degree, compute_opd=False)
        img = torch.abs(trc['y'][0, 0, 0])
        rows = [(row, sag[j], tan[j]) for j, row in enumerate(TARGET['mtf'])]
        v = ad._merit_terms(par, {'image_height': img, 'mtf_rows': rows}, TARGET, 'mtf', None,
                            image_height_weight=args.weight)[0]
        return v + 2000 * pen[0] + 200 * bar[0] + 1e6 * geo[0]

    opt = torch.optim.LBFGS([theta], lr=args.lr, max_iter=args.max_iter, history_size=20,
                            line_search_fn='strong_wolfe')
    best = 1e18
    best_th = theta.detach().clone()
    t0 = time.perf_counter()
    for k in range(args.outer):
        def closure():
            opt.zero_grad()
            l = lossf(theta)
            l.backward()
            return l
        opt.step(closure)
        with torch.no_grad():
            l = float(lossf(theta))
        print('outer', k + 1, 'loss', round(l, 4), 't', round(time.perf_counter() - t0, 1), flush=True)
        if l < best:
            best = l
            best_th = theta.detach().clone()
        if l < 5.0:
            break

    u = best_th.cpu().numpy()
    changes = [{'surface': surf, 'parameter': key, 'value': float(lo + u[j] * (hi - lo))}
               for j, (surf, key, lo, hi) in enumerate(specs)]
    new = patch(lens, changes)
    new['name'] = args.tag
    validate(new)
    g = geometry(new)
    st = settings_normalize({'device': 'cpu', 'wavelength_um': 0.55, 'pixel_pitch_um': 1.0,
                             'pupil_grid': 32, 'curve': False, 'ray_aiming': 'robust'})
    final = ad.batched_analyze(new, st, 'mtf', [0.0, 0.3, 0.5, 0.8])
    final['settings'] = st
    score = merit(final, TARGET, 'mtf')
    C.DEFAULT_ROBUST_ASPHERE = True
    o = C.build_optic(new, wavelengths=(0.55,), fields=(0, 0.3, 0.5, 0.7, 1.0),
                      stop_aimer=True, robust_asphere=True)
    ih = C.image_height_real(o, new, 0.55)
    print('final merit', round(score, 4), 'geom', g['valid'], round(g['min_gap_mm'], 5),
          'IH', ih, flush=True)
    print('mtf', [(r['field'], round(r['sagittal'], 4), round(r['tangential'], 4)) for r in final['mtf']],
          flush=True)
    outdir = pathlib.Path(args.out_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    cand_path = outdir / f'{args.tag}.lens.json'
    cand_path.write_text(json.dumps(new, indent=2, ensure_ascii=False), encoding='utf-8')
    rec = {'parent_id': args.parent_id, 'tag': args.tag, 'weight': args.weight,
           'variables': variables, 'geometry': {k: g[k] for k in ('ttl_mm', 'min_gap_mm', 'valid')},
           'final_merit': score, 'final_model_ih': ih,
           'final_metrics': {k: final[k] for k in ('efl_mm', 'f_number', 'paraxial_focus_offset_mm', 'mtf')},
           'candidate_path': str(cand_path)}
    (outdir / f'{args.tag}.result.json').write_text(json.dumps(rec, indent=2, ensure_ascii=False),
                                                    encoding='utf-8')
    print('saved', outdir / f'{args.tag}.result.json', flush=True)


if __name__ == '__main__':
    main()
