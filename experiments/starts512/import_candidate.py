"""Import an optimized child into the live library through the service API as a branch."""
import argparse, json, pathlib, sys, urllib.request
ROOT = pathlib.Path(r'C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design')
sys.path.insert(0, str(ROOT / 'engine'))
from store import Store
DB = r'C:\Users\oxyfl\.dsh\optical-design\library.sqlite3'

ap = argparse.ArgumentParser()
ap.add_argument('--base', required=True)
ap.add_argument('--token', required=True)
ap.add_argument('--parent', required=True)
ap.add_argument('--lens', required=True)
ap.add_argument('--tag', required=True)
ap.add_argument('--name', required=True)
args = ap.parse_args()

parent = Store(DB).get(args.parent)['lens']
child = json.loads(pathlib.Path(args.lens).read_text(encoding='utf-8'))
changes = []
for i, (a, b) in enumerate(zip(parent['surfaces'], child['surfaces']), 1):
    for key in ('curvature', 'conic', 'thickness_mm'):
        if a[key] != b[key]:
            changes.append({'surface': i, 'parameter': key, 'value': b[key]})
    aa = a.get('asphere', [])
    bb = b.get('asphere', [])
    for j in range(max(len(aa), len(bb))):
        va = aa[j] if j < len(aa) else 0.0
        vb = bb[j] if j < len(bb) else 0.0
        if va != vb:
            changes.append({'surface': i, 'parameter': 'A' + str(4 + 2 * j), 'value': vb})
body = {'op': 'branch', 'args': {'id': args.parent, 'name': args.name, 'tag': args.tag,
                                  'changes': changes}}
req = urllib.request.Request(args.base.rstrip('/') + '/api',
                             data=json.dumps(body, ensure_ascii=False).encode('utf-8'),
                             headers={'Content-Type': 'application/json',
                                      'Authorization': 'Bearer ' + args.token},
                             method='POST')
with urllib.request.urlopen(req, timeout=120) as r:
    result = json.load(r)
if not result.get('ok'):
    raise SystemExit('import rejected: ' + str(result.get('error')))
data = result.get('data', {})
print(json.dumps({'id': data.get('id'), 'parent_id': data.get('parent_id'),
                  'name': data.get('name'), 'tag': data.get('tag'),
                  'changes': len(changes)}, ensure_ascii=False))
