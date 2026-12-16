"""Run one 512-start AD optimization round from a chosen starting lens.

This is the same optimizer used by the plugin's `optical_optimize` tool, called
directly so that we can control lr, seed, image-height weight and the output
directory during the 4-hour campaign.  It also records the modeling team's
robust-aimer/robust-solver chief-ray image height, because the batched AD tracer
disagrees with that reference on high-field rays.
"""
import argparse
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(r'C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design')
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'experiments' / 'optimizer'))

from store import Store
from backends import settings_normalize
from model import geometry, validate
from optimize import parse_variables, merit
import ad

DB = r'C:\Users\oxyfl\.dsh\optical-design\library.sqlite3'
TARGET = json.loads((ROOT / 'examples/7p-target.json').read_text(encoding='utf-8'))


def build_variables(lens, curvature_window, thickness_window, asphere_spec, conic_list,
                    conic_window, asphere_factor):
    variables = []
    for i, s in enumerate(lens['surfaces'], 1):
        variables.append({'surface': i, 'parameter': 'curvature',
                          'min': max(-5, s['curvature'] - curvature_window),
                          'max': min(5, s['curvature'] + curvature_window)})
    if thickness_window > 0:
        for i, s in enumerate(lens['surfaces'], 1):
            variables.append({'surface': i, 'parameter': 'thickness_mm',
                              'min': max(0.001, s['thickness_mm'] - thickness_window),
                              'max': min(100, s['thickness_mm'] + thickness_window)})
    for i, keys in asphere_spec:
        s = lens['surfaces'][i - 1]
        for key in keys:
            j = (int(key[1:]) - 4) // 2
            cur = s['asphere'][j] if j < len(s['asphere']) else 0.0
            delta = max(5e-5, abs(cur) * asphere_factor)
            variables.append({'surface': i, 'parameter': key,
                              'min': max(-100, cur - delta), 'max': min(100, cur + delta)})
    for i in conic_list:
        s = lens['surfaces'][i - 1]
        variables.append({'surface': i, 'parameter': 'conic',
                          'min': max(-1000, s['conic'] - conic_window),
                          'max': min(1000, s['conic'] + conic_window)})
    return variables


def components(m, target):
    v = {}
    v['efl'] = ((m['efl_mm'] - target['efl_mm']) / 0.10) ** 2
    v['f_number'] = ((m['f_number'] - target['f_number']) / 0.05) ** 2
    v['ttl'] = (max(0, m['ttl_mm'] - target['ttl_mm']) / 0.05) ** 2
    v['focus'] = (m['paraxial_focus_offset_mm'] / 0.10) ** 2
    v['image_height'] = ((m['image_height_real_mm'] - target['image_height_mm']) / 0.15) ** 2
    freq = 125 / m['settings']['pixel_pitch_um']
    mtf = 0.0
    for t in target['mtf']:
        row = next((s for s in m['mtf']
                    if s['field'] == t['field'] and abs(s['frequency_lp_mm'] - freq) < 1e-7), None)
        if row is None:
            raise ValueError('missing MTF row')
        mtf += sum((max(0, t['minimum'] - row[k]) / 0.03) ** 2 for k in ('sagittal', 'tangential'))
    v['mtf'] = mtf
    v['total'] = sum(v.values())
    return v


def model_ih(lens, wl=0.55):
    import opt_core as C
    C.DEFAULT_ROBUST_ASPHERE = True
    o = C.build_optic(lens, wavelengths=(wl,), fields=(0, 0.3, 0.5, 0.7, 1.0),
                      stop_aimer=True, robust_asphere=True)
    return C.image_height_real(o, lens, wl)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--parent-id', required=True)
    ap.add_argument('--tag', required=True)
    ap.add_argument('--starts', type=int, default=512)
    ap.add_argument('--steps', type=int, default=120)
    ap.add_argument('--lr', type=float, default=1e-4)
    ap.add_argument('--seed', type=int, default=20261224)
    ap.add_argument('--weight', type=float, default=0.0)
    ap.add_argument('--curv-window', type=float, default=0.04)
    ap.add_argument('--thick-window', type=float, default=0.025)
    ap.add_argument('--conic-window', type=float, default=0.5)
    ap.add_argument('--asphere-factor', type=float, default=0.35)
    ap.add_argument('--asphere-vars', default='1:A4,A6;2:A4,A6;7:A4,A6;8:A4,A6;13:A8;14:A8')
    ap.add_argument('--conic-surfaces', default='13,14')
    ap.add_argument('--out-dir', default=str(ROOT / 'experiments/starts512/runs'))
    args = ap.parse_args()

    lens = Store(DB).get(args.parent_id)['lens']
    target = TARGET
    asphere_spec = []
    for part in args.asphere_vars.split(';'):
        if not part:
            continue
        surf, keys = part.split(':', 1)
        asphere_spec.append((int(surf), [k for k in keys.split(',') if k]))
    vars_ = build_variables(lens, args.curv_window, args.thick_window,
                            asphere_spec,
                            [int(x) for x in args.conic_surfaces.split(',') if x],
                            args.conic_window, args.asphere_factor)
    specs = parse_variables(lens, vars_)
    settings = settings_normalize({'device': 'cuda', 'wavelength_um': 0.55, 'pixel_pitch_um': 1.0,
                                   'pupil_grid': 32, 'curve': False, 'ray_aiming': 'robust'})
    print('parent', args.parent_id, lens['name'], flush=True)
    print('variables', len(vars_), 'starts', args.starts, 'steps', args.steps,
          'lr', args.lr, 'seed', args.seed, 'weight', args.weight, flush=True)
    t0 = time.perf_counter()
    initial = ad.batched_analyze(lens, settings, 'mtf', [0.0, 0.3, 0.5, 0.8])
    initial['settings'] = settings
    comp0 = components(initial, target)
    ih0 = model_ih(lens)
    print('initial plugin merit', round(comp0['total'], 4), 'components', comp0, flush=True)
    print('initial model IH', ih0, flush=True)

    new, res = ad.optimize_ad(lens, target, settings, 'mtf', specs, starts=args.starts,
                              steps=args.steps, seed=args.seed, verbose=True, lr=args.lr,
                              image_height_weight=args.weight)
    elapsed = time.perf_counter() - t0
    new['name'] = args.tag
    validate(new)
    g = geometry(new)
    m = res['metrics']
    final = ad.batched_analyze(new, settings, 'mtf', [0.0, 0.3, 0.5, 0.8])
    final['settings'] = settings
    comp1 = components(final, target)
    ih1 = model_ih(new)
    print('done', round(elapsed, 1), 's; plugin merit', round(comp1['total'], 4),
          f"(initial {comp0['total']:.4f}); geometry valid={g['valid']} min_gap={g['min_gap_mm']:.4f}",
          flush=True)
    print('final components', comp1, flush=True)
    print('final model IH', ih1, flush=True)
    print('final mtf', [(r['field'], round(r['sagittal'], 4), round(r['tangential'], 4)) for r in final['mtf']],
          flush=True)

    outdir = pathlib.Path(args.out_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    candidate_path = outdir / f'{args.tag}.lens.json'
    candidate_path.write_text(json.dumps(new, indent=2, ensure_ascii=False), encoding='utf-8')
    record = {
        'parent_id': args.parent_id, 'tag': args.tag, 'starts': args.starts, 'steps': args.steps,
        'lr': args.lr, 'seed': args.seed, 'image_height_weight': args.weight,
        'elapsed_s': elapsed, 'geometry': {k: g[k] for k in ('ttl_mm', 'min_gap_mm', 'valid')},
        'initial': {'components': comp0, 'model_image_height': ih0,
                    'mtf': [{k: r[k] for k in ('field', 'sagittal', 'tangential')} for r in initial['mtf']]},
        'final': {'components': comp1, 'model_image_height': ih1,
                  'efl_mm': final['efl_mm'], 'f_number': final['f_number'],
                  'paraxial_focus_offset_mm': final['paraxial_focus_offset_mm'],
                  'mtf': [{k: r[k] for k in ('field', 'sagittal', 'tangential')} for r in final['mtf']]},
        'optimizer_result': {k: res[k] for k in (
            'algorithm', 'device', 'starts', 'steps', 'evaluations', 'initial_merit', 'best_merit',
            'elapsed_s', 'start_choices', 'note') if k in res},
        'variables': vars_, 'candidate_path': str(candidate_path),
    }
    record_path = outdir / f'{args.tag}.result.json'
    record_path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding='utf-8')
    print('saved', record_path, flush=True)
    print('candidate', candidate_path, flush=True)


if __name__ == '__main__':
    main()
