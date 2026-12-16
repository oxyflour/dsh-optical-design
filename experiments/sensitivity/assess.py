from search import ids, read, Screen, out, target, settings
import torch, json
from model import geometry
from optimize import merit
import ad

@torch.no_grad()
def assess(uid, grid):
    lens=read(uid)
    st=dict(settings,pupil_grid=grid)
    screen=Screen(lens,target,st)
    loss,(nom,risk,guard,m,inv,g)=screen.evaluate(screen.base)
    actual=ad.batched_analyze(lens,st,'mtf',screen.fields)
    actual['settings']=st
    base=merit(actual,target,'mtf')
    n=len(lens['surfaces'])
    labels=['R'+str(i+1) for i in range(n)]+['T'+str(i+1) for i in range(n)]
    delta=(m[0]-m[1:]).relu()
    worst=delta.flatten(1).amax(1)
    cases=[]
    for i,label in enumerate(labels*2):
        idx=int(delta[i].argmax())
        cases.append(dict(item=label,sign='+' if i<len(labels) else '-',drop=float(worst[i]),
                          field=screen.fields[idx//2],direction='ST'[idx%2],mtf=m[i+1].tolist()))
    cases.sort(key=lambda r:-r['drop'])
    result=dict(uid=uid,grid=grid,nominal=base,search_nominal=float(nom),risk=float(risk),
                guard=float(guard),score=base+float(risk+guard),rms=float(delta.square().mean().sqrt()),
                max_invalid=float(inv.max()),max_geometry_penalty=float(g.max()),
                min_gap_mm=geometry(lens)['min_gap_mm'],metrics=actual,cases=cases)
    print(uid,grid,*[round(result[k],6) for k in ('nominal','search_nominal','risk','guard','score','rms','max_invalid','max_geometry_penalty')],[(r['item']+r['sign'],round(r['drop'],4),r['field'],r['direction']) for r in cases[:3]],flush=True)
    (out/f'{uid}-{grid}.json').write_text(json.dumps(result,allow_nan=False))
    return result

if __name__=='__main__':
    for grid in (32,64,96):
        for uid in ids+['fine-A','fine-B']:
            if (out/(uid+'.json')).exists():
                assess(uid,grid)
