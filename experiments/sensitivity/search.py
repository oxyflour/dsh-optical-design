import json, sys
from pathlib import Path
import torch
out = Path(__file__).resolve().parent
sys.path.insert(0,str(out.parents[1]/'engine'))
from sensitivity import Screen
from model import patch, geometry
target=json.loads((out.parents[1]/'examples/7p-target.json').read_text(encoding='utf8'))
settings=dict(device='cuda',wavelength_um=.55,pupil_grid=32,pixel_pitch_um=1,curve=False)
ids=['d483f13a1a4f420c','af41033ccee24d76','97fd55668584498e']

def read(uid):
    return json.loads((out/(uid+'.json')).read_text())

def search(parent,name,weight):
    lens=read(parent) if isinstance(parent,str) else parent
    screen=Screen(lens,target,settings)
    c,k,a,t=screen.base
    scale=c.new_tensor(screen.semi)[:,None] ** (-torch.arange(2,32,2,device=c.device))
    x=torch.nn.Parameter(c.new_zeros((14,6)))
    def params():
        da=torch.nn.functional.pad(x[:,2:],(1,10))*scale*.001
        return c+x[:,0]*.001,k,a+da,t+x[:,1]*.003
    opt=torch.optim.LBFGS([x],max_iter=10,history_size=35,line_search_fn='strong_wolfe')
    best=float('inf')
    def closure():
        opt.zero_grad()
        loss,(nom,risk,guard,*_)=screen.evaluate(params())
        loss=loss+(weight-1)*risk
        loss.backward()
        return loss
    for i in range(7):
        previous=best
        if i: opt.step(closure)
        with torch.no_grad():
            p=params()
            loss,(nom,risk,guard,m,inv,g)=screen.evaluate(p)
            print(name,i,*[round(float(v),6) for v in (loss,nom,risk,guard,inv.max(),g.max(),(m[0]-m[1:]).max(),x.abs().max())],flush=True)
            if i and loss<best and g.max()==0:
                values=torch.cat([p[0][:,None],p[3][:,None],p[2][:,1:5]],1).tolist()
                new=patch(lens,[dict(surface=j,parameter=key,value=v)
                    for j,row in enumerate(values,1)
                    for key,v in zip(['curvature','thickness_mm','A4','A6','A8','A10'],row)])
                new['name']='7P EP5 / '+name
                if geometry(new)['min_gap_mm']>=.02:
                    (out/(name+'.json')).write_text(json.dumps(new,indent=2))
                    best=float(loss)
            if i>1 and previous-best<1e-6: break

if __name__=='__main__':
    settings['pupil_grid']=64
    search(ids[0],'fine-A',1.)
