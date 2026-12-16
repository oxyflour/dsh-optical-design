import json, sys
from pathlib import Path
out = Path(__file__).resolve().parent
sys.path.insert(0,str(out.parents[1]/'engine'))
from store import Store
from gaps import build_gap

target=json.loads((out.parents[1]/'examples/7p-target.json').read_text(encoding='utf8'))
snapshot=out/'snapshot.sqlite3'
if not snapshot.exists():
    raise FileNotFoundError('Provide a pre-search library snapshot before ranking')
db=Store(snapshot)
rows=[]
for design in db.list(limit=10000):
    uid=design['id']
    lens=db.get(uid)['lens']
    gap=build_gap(lens,target,db.runs(uid))
    score=gap['summary']['merit']
    rows.append((score if score is not None else float('inf'),uid,gap['summary']['config_pass'],lens['name']))
print(len(rows))
for i,(score,uid,ok,name) in enumerate(sorted(rows)):
    print(score,uid,ok,name[:52])
    if i<3:
        (out/(uid+'.json')).write_text(json.dumps(db.get(uid)['lens'],indent=2))
