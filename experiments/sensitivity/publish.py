"""Append selected prescriptions with measured 32-grid metrics to the local library."""
import sys, json
from pathlib import Path
out = Path(__file__).resolve().parent
sys.path.insert(0,str(out.parents[1]/'engine'))
from store import Store
from model import digest, geometry
from gaps import build_gap

def load(name):
    return json.loads((out/(name+'.json')).read_text(encoding='utf8'))

def publish(names):
    db = Store(Path.home()/'.dsh/optical-design/library.sqlite3')
    target=load('../../examples/7p-target')
    for parent,name in zip(['d483f13a1a4f420c','97fd55668584498e'],names,strict=True):
        lens=load(name)
        assert db.get(parent)['lens']==load(parent)
        reports=[load(f'{name}-{grid}') for grid in (32,64,96)]
        assert all(r['max_invalid']==0 and r['max_geometry_penalty']==0 for r in reports)
        r=reports[0]
        m=r['metrics']
        m.update(mode='mtf',backend='batched AD',geometry=geometry(lens),
                 qualification='engineering_preview_not_certified')
        m['notes'].append('550 nm, no refocus. 96-grid worst MTF drop %.5f, RMS %.5f.' %
                          (reports[-1]['cases'][0]['drop'],reports[-1]['rms']))
        with db.connect() as conn:
            found=conn.execute('select id from designs where hash=?',(digest(lens),)).fetchone()
        uid=found[0] if found else db.add(lens,parent,'sensitivity-preview')['id']
        result=dict(metrics=m,lens_hash=digest(lens),best_merit=r['score'],algorithm='Robust MTF L-BFGS',
                    tolerances=target['sensitivity'],sensitivity_summary=[
                    {k:v for k,v in report.items() if k not in ('metrics','cases')} |
                    {'worst':report['cases'][0]} for report in reports])
        if not db.runs(uid):
            db.run(uid,'optimize','ok',result)
        summary=build_gap(db.get(uid)['lens'],target,db.runs(uid))['summary']
        assert abs(summary['merit']-r['nominal'])<1e-6
        print(uid,name,summary['merit'],summary['mtf_rows_pass'])

if __name__=='__main__':
    publish(sys.argv[1:])
