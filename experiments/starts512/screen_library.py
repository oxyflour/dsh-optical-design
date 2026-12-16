"""Screen all library designs with the batched GPU tracer for a new start point."""
import json, pathlib, sys, time
ROOT = pathlib.Path(r'C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design')
sys.path.insert(0, str(ROOT / 'engine'))
from store import Store
from backends import settings_normalize
from model import geometry
from optimize import merit
import ad

DB = r'C:\Users\oxyfl\.dsh\optical-design\library.sqlite3'
target = json.loads((ROOT / 'examples/7p-target.json').read_text(encoding='utf-8'))
st = settings_normalize({'device': 'cuda', 'wavelength_um': 0.55, 'pixel_pitch_um': 1.0,
                         'pupil_grid': 32, 'curve': False, 'ray_aiming': 'robust'})
store = Store(DB)
rows = store.list(limit=10000)
out = []
t0 = time.perf_counter()
for row in rows:
    lens = store.get(row['id'])['lens']
    rec = {'id': row['id'], 'name': lens['name'], 'tag': row['tag'], 'created': row['created']}
    try:
        g = geometry(lens)
        rec['geometry_valid'] = g['valid']
        rec['min_gap_mm'] = g['min_gap_mm']
        rec['ttl_mm'] = g['ttl_mm']
        if not g['valid']:
            rec['error'] = 'invalid geometry'
            out.append(rec)
            continue
        m = ad.batched_analyze(lens, st, 'mtf', [0.0, 0.3, 0.5, 0.8])
        m['settings'] = st
        rec['merit'] = merit(m, target, 'mtf')
        rec['efl_mm'] = m['efl_mm']
        rec['f_number'] = m['f_number']
        rec['image_height_real_mm'] = m['image_height_real_mm']
        rec['paraxial_focus_offset_mm'] = m['paraxial_focus_offset_mm']
        rec['mtf'] = [{k: r[k] for k in ('field', 'sagittal', 'tangential')} for r in m['mtf']]
    except Exception as e:
        rec['error'] = f'{type(e).__name__}: {e}'
    out.append(rec)
    print(f"{row['id']} merit={rec.get('merit')} ih={rec.get('image_height_real_mm')} {lens['name'][:60]}", flush=True)
res = {'target': '7p-target.json', 'settings': st, 'elapsed_s': time.perf_counter() - t0, 'designs': out}
p = ROOT / 'experiments/starts512/screen_library.json'
p.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding='utf-8')
print('wrote', p, 'elapsed', round(res['elapsed_s'], 1), flush=True)
