"""Verify the fixed AD intersection against the modeling robust chief-ray IH."""
import json, pathlib, sys, time
import torch
ROOT = pathlib.Path(r'C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design')
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'experiments' / 'optimizer'))
from store import Store
from backends import settings_normalize
import ad
import opt_core as C

DB = r'C:\Users\oxyfl\.dsh\optical-design\library.sqlite3'
store = Store(DB)
rows = store.list(limit=10000)
st = settings_normalize({'device': 'cuda', 'wavelength_um': 0.55, 'pixel_pitch_um': 1.0,
                         'pupil_grid': 32, 'curve': False, 'ray_aiming': 'robust'})
C.DEFAULT_ROBUST_ASPHERE = True
results = []
t0 = time.perf_counter()
for row in rows:
    lens = store.get(row['id'])['lens']
    rec = {'id': row['id'], 'name': lens['name']}
    try:
        m = ad.batched_analyze(lens, st, 'first_order')
        # batched_analyze has no field-1.0 image height in first_order mode; use mtf mode.
        m = ad.batched_analyze(lens, st, 'mtf', [0.0, 0.3, 0.5, 0.8])
        rec['ad_ih'] = m['image_height_real_mm']
        o = C.build_optic(lens, wavelengths=(0.55,), fields=(0, 0.3, 0.5, 0.7, 1.0),
                          stop_aimer=True, robust_asphere=True)
        rec['model_ih'] = C.image_height_real(o, lens, 0.55)['image_height_real_mm']
        if rec['ad_ih'] is not None and rec['model_ih'] is not None:
            rec['abs_diff'] = abs(rec['ad_ih'] - rec['model_ih'])
        rec['ad_mtf'] = [(r['field'], round(r['sagittal'], 4), round(r['tangential'], 4)) for r in m['mtf']]
    except Exception as e:
        rec['error'] = f'{type(e).__name__}: {e}'
    results.append(rec)
    print(rec, flush=True)
out = {'elapsed_s': time.perf_counter() - t0, 'results': results}
p = ROOT / 'experiments/starts512/verify_ih_fix.json'
p.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding='utf-8')
print('wrote', p, 'elapsed', round(out['elapsed_s'], 1), flush=True)
