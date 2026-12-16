"""Dump selected library lenses to JSON files for modeling evaluation."""
import json, pathlib, sys
ROOT = pathlib.Path(r'C:\Projects\dsh-optical-design-v0.1.0\dsh-optical-design')
sys.path.insert(0, str(ROOT / 'engine'))
from store import Store
DB = r'C:\Users\oxyfl\.dsh\optical-design\library.sqlite3'
OUT = ROOT / 'experiments/starts512/lenses'
OUT.mkdir(parents=True, exist_ok=True)
store = Store(DB)
ids = sys.argv[1:] or ['eea0879f2bab4381', '421c95467ae64df1', 'fe3da64ecea444f6',
                       'c927175b14ce4f8e', '03974795be9a4935', '4e404a48bdf04858',
                       '7p-seed', '55148a548e964705']
for did in ids:
    lens = store.get(did)['lens']
    p = OUT / f'{did}.json'
    p.write_text(json.dumps(lens, indent=2, ensure_ascii=False), encoding='utf-8')
    print(did, '->', p, lens['name'])
