"""Canonical centered sequential lens IR. All lengths mm except wavelengths (um)."""
import math, copy, hashlib, json

def canonical(x):
    return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def digest(x): return hashlib.sha256(canonical(x).encode()).hexdigest()
def number(v,lo,hi,name):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not lo<=v<=hi: raise ValueError(f'{name}: expected finite number in [{lo},{hi}]')
    return float(v)
def sag(s,r):
    c=s['curvature']; k=s['conic']; q=1-(1+k)*(c*r)**2
    if q<0: raise ValueError('conic sag outside real domain')
    return c*r*r/(1+math.sqrt(q))+sum(a*r**(4+2*j) for j,a in enumerate(s['asphere']))
def validate(lens):
    if lens.get('schema_version')!=1: raise ValueError('Lens IR schema_version must be 1')
    if not isinstance(lens.get('name'),str) or not lens['name'].strip(): raise ValueError('missing lens name')
    ss=lens['surfaces']; n=len(ss)
    if not 2<=n<=60 or n%2: raise ValueError('expected 2–60 refracting surfaces in air-spaced pairs')
    if lens.get('stop_surface')!=1: raise ValueError('v0.1 supports stop at first refracting surface only')
    number(lens['epd_mm'],0.05,50,'EPD')
    number(lens['fov_deg'],1,150,'FOV')
    number(lens['image_height_mm'],0.05,50,'sensor half diagonal')
    for j,s in enumerate(ss):
        if s.get('id')!=f'S{j+1}': raise ValueError('surface IDs must be S1, S2, ... in order')
        number(s['curvature'],-5,5,'curvature'); number(s['conic'],-1000,1000,'conic')
        number(s['thickness_mm'],0.001,100,'thickness'); number(s['semi_diameter_mm'],0.025,50,'semi diameter')
        if len(s['asphere'])>14: raise ValueError('A4…A30 only')
        for a in s['asphere']: number(a,-100,100,'asphere coefficient')
        m=s['material_after']
        if j%2==0:
            if not isinstance(m,dict): raise ValueError('each lens front requires nd/vd material')
            number(m['nd'],1.01,3,'nd'); number(m['vd'],5,100,'vd')
        elif m!='AIR': raise ValueError('lens back must be followed by AIR')
        sag(s,s['semi_diameter_mm'])
    if lens['epd_mm']/2>ss[0]['semi_diameter_mm']+1e-9: raise ValueError('EPD exceeds front clear aperture')
    canonical(lens)
    return lens

def geometry(lens):
    ss=lens['surfaces']; gaps=[]
    for i,(a,b) in enumerate(zip(ss,ss[1:])):
        # Common clear aperture only. Sampling is not a manufacturing certificate.
        rmax=min(a['semi_diameter_mm'],b['semi_diameter_mm'])
        gap=min(a['thickness_mm']+sag(b,rmax*j/128)-sag(a,rmax*j/128) for j in range(129))
        gaps.append({'after':a['id'],'kind':'plastic' if i%2==0 else 'air','min_mm':gap})
    a=ss[-1]; gap=min(a['thickness_mm']-sag(a,a['semi_diameter_mm']*j/128) for j in range(129))
    gaps.append({'after':a['id'],'kind':'image_space','min_mm':gap})
    return {'ttl_mm':sum(s['thickness_mm'] for s in ss),'min_gap_mm':min(g['min_mm'] for g in gaps),'gaps':gaps,'valid':all(g['min_mm']>0 for g in gaps)}

def patch(lens,changes):
    new=copy.deepcopy(lens)
    for change in changes:
        i=change['surface']; key=change['parameter']; v=change['value']
        if not isinstance(i,int) or not 1<=i<=len(new['surfaces']): raise ValueError('surface is 1-based')
        s=new['surfaces'][i-1]
        if key in ('curvature','conic','thickness_mm','semi_diameter_mm','material_after'): s[key]=v
        elif key in ('A4','A6','A8','A10','A12','A14','A16','A18','A20','A22','A24','A26','A28','A30'):
            j=(int(key[1:])-4)//2
            s['asphere']=(s['asphere']+[0.0]*14)[:max(j+1,len(s['asphere']))]; s['asphere'][j]=v
        else: raise ValueError('unsupported patch parameter '+str(key))
    validate(new)
    return new

def get_parameter(lens,i,key):
    s=lens['surfaces'][i-1]
    if key.startswith('A'):
        j=(int(key[1:])-4)//2
        return (s['asphere']+[0.0]*14)[j]
    return s[key]
