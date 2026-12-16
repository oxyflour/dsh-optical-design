"""Bounded local search plus batched multi-start AD optimizer."""
import math, copy, time, importlib.util
from model import patch, get_parameter, geometry, number
from backends import analyze

def merit(m,target,mode):
    # Dimensionless residuals; provisional scales, not an acceptance standard.
    v=((m['efl_mm']-target['efl_mm'])/.10)**2+((m['f_number']-target['f_number'])/.05)**2+(max(0,m['ttl_mm']-target['ttl_mm'])/.05)**2
    v+=(m['paraxial_focus_offset_mm']/.10)**2
    if mode!='first_order':
        v+=((m['image_height_real_mm']-target['image_height_mm'])/.15)**2
        if mode=='spot':v+=sum((s['rms_um']/20)**2 for s in m['spot_um'])/len(m['spot_um'])
        else:
            freq=125/m['settings']['pixel_pitch_um']
            for t in target['mtf']:
                row=next((s for s in m['mtf'] if s['field']==t['field'] and abs(s['frequency_lp_mm']-freq)<1e-7),None)
                if row is None:raise ValueError(f"MTF result missing for target field {t['field']} at {freq:g} lp/mm")
                v+=sum((max(0,t['minimum']-row[k])/.03)**2 for k in ('sagittal','tangential'))
    return v

def parse_variables(lens,variables):
    if not 1<=len(variables)<=40:raise ValueError('provide 1..40 variables')
    keys=set(); parsed=[]
    for v in variables:
        i,key=v['surface'],v['parameter']; k=(i,key)
        if k in keys or key not in ('curvature','conic','thickness_mm','A4','A6','A8','A10','A12','A14','A16','A18','A20','A22','A24','A26','A28','A30') or type(i)is not int or not 1<=i<=len(lens['surfaces']):raise ValueError('invalid or repeated variable')
        keys.add(k); lo=number(v['min'],-100,100,'min'); hi=number(v['max'],-100,100,'max'); cur=get_parameter(lens,i,key)
        if not lo<hi or not lo<=cur<=hi:raise ValueError('initial value outside bounds')
        parsed.append((i,key,lo,hi))
    return parsed

def _torch_available():
    try:return importlib.util.find_spec('torch') is not None
    except Exception:return False

def optimize(lens,target,backend,settings,mode,variables,budget,method='auto',starts=16,steps=60,seed=12345):
    if type(budget) is not int or not 2<=budget<=200:raise ValueError('budget must be 2..200 evaluations')
    parsed=parse_variables(lens,variables)
    if method is None:method='auto'
    if method=='ad_robust':
        if backend!='optiland' or mode!='mtf':
            raise ValueError('ad_robust requires optiland and mtf')
        from sensitivity import optimize_robust
        child,result=optimize_robust(lens,target,settings,parsed,steps)
        result['variables']=variables
        return child,result
    if method not in ('auto','coordinate','ad','ad_multistart'):raise ValueError('method must be auto, coordinate, ad_multistart, ad_robust')
    use_ad = method in ('ad','ad_multistart') or (method=='auto' and backend=='optiland' and _torch_available())
    if use_ad:
        if backend!='optiland':
            if method=='auto': use_ad=False
            else: raise ValueError('multi-start AD optimizer requires the optiland backend')
        else:
            try:
                from ad import optimize_ad
                new,result=optimize_ad(lens,target,settings,mode,parsed,starts=starts,steps=steps,seed=seed,budget=budget)
            except ImportError:
                if method=='auto': use_ad=False
                else: raise
            else:
                result['variables']=variables
                return new,result
    settings={**settings,'curve':False}; start=time.perf_counter(); best=copy.deepcopy(lens)
    mtf_fields=[t['field'] for t in target['mtf']] if mode=='mtf' else None
    best_m=analyze(best,backend,settings,mode,mtf_fields); best_score=merit(best_m,target,mode); initial=best_score
    history=[{'evaluation':1,'best_merit':best_score}]; evals=1; invalid=0; scale=.15
    while evals<budget and scale>1e-5:
        improved=False; before=evals
        for i,key,lo,hi in parsed:
            for direction in (-1,1):
                if evals>=budget:break
                cur=get_parameter(best,i,key); value=max(lo,min(hi,cur+direction*(hi-lo)*scale))
                if abs(value-cur)<1e-15:continue
                evals+=1
                try:
                    cand=patch(best,[{'surface':i,'parameter':key,'value':value}]); g=geometry(cand)
                    if g['min_gap_mm']<.02:raise ValueError('provisional min gap 0.02 mm')
                    m=analyze(cand,backend,settings,mode,mtf_fields); score=merit(m,target,mode)
                    if math.isfinite(score) and score<best_score:
                        best,best_m,best_score=cand,m,score;improved=True
                except (ValueError,RuntimeError,ArithmeticError):invalid+=1
                history.append({'evaluation':evals,'best_merit':best_score})
        if not improved or evals==before:scale*=.5
    return best,{'algorithm':'bounded coordinate search','initial_merit':initial,'best_merit':best_score,'evaluations':evals,'invalid_candidates':invalid,'elapsed_s':time.perf_counter()-start,'history':history,'metrics':best_m,'variables':variables,'note':'No claim of convergence or manufacturing readiness; coordinate-search baseline.'}
