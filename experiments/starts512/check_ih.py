"""Compare engine Optiland analysis vs batched tracer for image height."""
import json, pathlib, sys, time
ROOT = pathlib.Path(r'C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design')
sys.path.insert(0, str(ROOT / 'engine'))
from store import Store
from backends import analyze, settings_normalize
from optimize import merit
import ad

DB = r'C:\Users\oxyfl\.dsh\optical-design\library.sqlite3'
target = json.loads((ROOT / 'examples/7p-target.json').read_text(encoding='utf-8'))
store = Store(DB)
for did in ('eea0879f2bab4381', '4e404a48bdf04858', '7p-seed'):
    lens = store.get(did)['lens']
    out = {'id': did, 'name': lens['name']}
    for wl in (0.55, 0.588):
        st = settings_normalize({'device': 'cpu', 'wavelength_um': wl, 'pixel_pitch_um': 1.0,
                                 'pupil_grid': 32, 'curve': False, 'ray_aiming': 'robust'})
        t = time.perf_counter()
        try:
            m = analyze(lens, 'optiland', st, 'mtf', [0.0, 0.3, 0.5, 0.8])
            out[f'engine_{wl}'] = {
                'elapsed_s': time.perf_counter() - t,
                'merit': merit(m, target, 'mtf'),
                'efl_mm': m['efl_mm'], 'f_number': m['f_number'],
                'image_height_real_mm': m['image_height_real_mm'],
                'paraxial_focus_offset_mm': m['paraxial_focus_offset_mm'],
                'mtf': [{k: r[k] for k in ('field', 'sagittal', 'tangential')} for r in m['mtf']],
                'notes': m.get('notes'),
            }
        except Exception as e:
            out[f'engine_{wl}'] = {'error': f'{type(e).__name__}: {e}'}
        t = time.perf_counter()
        try:
            mb = ad.batched_analyze(lens, st, 'mtf', [0.0, 0.3, 0.5, 0.8])
            mb['settings'] = st
            out[f'batched_{wl}'] = {
                'elapsed_s': time.perf_counter() - t,
                'merit': merit(mb, target, 'mtf'),
                'efl_mm': mb['efl_mm'], 'f_number': mb['f_number'],
                'image_height_real_mm': mb['image_height_real_mm'],
                'paraxial_focus_offset_mm': mb['paraxial_focus_offset_mm'],
                'mtf': [{k: r[k] for k in ('field', 'sagittal', 'tangential')} for r in mb['mtf']],
            }
        except Exception as e:
            out[f'batched_{wl}'] = {'error': f'{type(e).__name__}: {e}'}
    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
    p = ROOT / 'experiments/starts512/check_ih.json'
    prev = json.loads(p.read_text(encoding='utf-8')) if p.exists() else []
    prev = [r for r in prev if r['id'] != did] + [out]
    p.write_text(json.dumps(prev, ensure_ascii=False, indent=2), encoding='utf-8')
