"""Backend interface, a dependency-free paraxial diagnostic, and Optiland adapter."""
from abc import ABC,abstractmethod
import math, importlib.util, importlib.metadata, time
from model import validate,geometry

def scalar(v):
    if hasattr(v,'detach'): v=v.detach().cpu()
    if hasattr(v,'item'): v=v.item()
    x=float(v)
    if not math.isfinite(x): raise ValueError('non-finite optical result (invalid ray or system)')
    return x

class OpticalBackend(ABC):
    name='abstract'
    @abstractmethod
    def analyze(self,lens,settings,mode,mtf_fields=None): ...

class ParaxialBackend(OpticalBackend):
    name='paraxial'
    def analyze(self,lens,settings,mode,mtf_fields=None):
        if mode!='first_order': raise ValueError('paraxial diagnostic cannot compute MTF or real-ray spot')
        # Transfer matrix for (height, reduced slope n*u), at d-line.
        A,B,C,D=1.,0.,0.,1.; n=1.
        for s in lens['surfaces']:
            m=s['material_after']; n2=1. if m=='AIR' else m['nd']
            p=(n2-n)*s['curvature']; C,D=C-p*A,D-p*B
            t=s['thickness_mm']/n2; A,B=A+t*C,B+t*D; n=n2
        if abs(C)<1e-12: raise ValueError('afocal seed')
        f=-1/C
        return {'efl_mm':f,'f_number':abs(f)/lens['epd_mm'],'ttl_mm':geometry(lens)['ttl_mm'],'paraxial_focus_offset_mm':-A/C,'image_height_real_mm':None,'mtf':[],'notes':['Paraxial at 587.56 nm; not a real-ray or MTF analysis.']}

class OptilandBackend(OpticalBackend):
    name='optiland'
    def __init__(self): self.device=None
    def build(self,lens,settings):
        try:
            import optiland.backend as be
            from optiland import optic
            from optiland.materials.abbe import AbbeMaterial
            from optiland.physical_apertures.radial import RadialAperture
        except ImportError as e: raise RuntimeError('Optiland not installed or incompatible. Run pip install -r requirements.txt. '+str(e)) from e
        device=settings['device']
        if device!=self.device:
            if device=='cuda':
                import torch
                if not torch.cuda.is_available(): raise RuntimeError('CUDA requested but unavailable; select cpu explicitly.')
                be.set_backend('torch'); be.set_device('cuda'); be.set_precision('float64'); be.grad_mode.disable()
            else: be.set_backend('numpy')
            self.device=device
        o=optic.Optic()
        o.surfaces.add(index=0,radius=math.inf,thickness=math.inf)
        for i,s in enumerate(lens['surfaces'],1):
            m=s['material_after']; material='air' if m=='AIR' else AbbeMaterial(m['nd'],m['vd'])
            # Optiland starts its coefficient list at A2; our IR deliberately starts at A4.
            o.surfaces.add(index=i,radius=1/s['curvature'] if s['curvature'] else math.inf,
              thickness=s['thickness_mm'],material=material,is_stop=i==lens['stop_surface'],
              surface_type='even_asphere',conic=s['conic'],coefficients=[0.0]+s['asphere'],
              aperture=RadialAperture(s['semi_diameter_mm']))
        o.surfaces.add(index=len(lens['surfaces'])+1)
        o.set_aperture(aperture_type='EPD',value=lens['epd_mm'])
        o.fields.set_type('angle')
        for f in (0,.3,.5,.7,1): o.fields.add(y=f*lens['fov_deg']/2)
        o.wavelengths.add(value=settings['wavelength_um'],is_primary=True)
        o.ray_tracer.set_aiming(settings.get('ray_aiming','robust'),max_iter=50,tol=1e-6)
        return o
    def analyze(self,lens,settings,mode,mtf_fields=None):
        try:
            o=self.build(lens,settings)
            from optiland.optimization.operand.ray import RayOperand
            image=len(lens['surfaces'])+1
            out={'efl_mm':scalar(o.paraxial.f2()),'f_number':scalar(o.paraxial.FNO()),'ttl_mm':geometry(lens)['ttl_mm'],
              'paraxial_focus_offset_mm':scalar(o.paraxial.F2()),'image_height_real_mm':None,'mtf':[], 'notes':[]}
            # Fixed image surface: no autofocus / focus solve behind user's back.
            if mode in ('spot','mtf'):
                # RayOperand expects a numeric wavelength in microns, not 'primary'.
                wl=settings['wavelength_um']
                out['image_height_real_mm']=abs(scalar(RayOperand.y_intercept(o,image,0,1,0,0,wl)))
                out['spot_um']=[{'field':f,'rms_um':1000*scalar(RayOperand.rms_spot_size(o,image,0,f,5,wl,nan_policy='raise'))} for f in (0,.3,.5,.7,1)]
            if mode=='mtf':
                from optiland.mtf import SampledMTF
                freq=125/settings['pixel_pitch_um']; freqs=[freq] if not settings['curve'] else sorted(set([0.,freq/2,freq,2*freq,3*freq,4*freq]))
                field_list=(0,.3) if mtf_fields is None else list(dict.fromkeys([0.,.3,*[float(f) for f in mtf_fields]]))
                for f in field_list:
                    mtf=SampledMTF(o,field=(0,f),wavelength='primary',num_rays=settings['pupil_grid'])
                    vals=mtf.calculate_mtf([(x,0) for x in freqs]+[(0,x) for x in freqs])
                    for i,x in enumerate(freqs):
                        s,t=scalar(vals[i]),scalar(vals[i+len(freqs)])
                        if not (0<=s<=1.00001 and 0<=t<=1.00001): raise ValueError('MTF outside physical range')
                        out['mtf'].append({'field':f,'frequency_lp_mm':x,'sagittal':s,'tangential':t})
                out['notes'].append('Monochromatic sampled scalar MTF; ignores shifted pupil amplitude variation. Not production validation.')
            return out
        except Exception as e:
            msg=str(e)
            ray_failure=any(tok in msg.lower() for tok in ('nan ray','non-finite','no valid ray','invalid ray','nan intersection','total internal reflection'))
            if mode in ('spot','mtf') and ray_failure:
                try:
                    from ad import batched_analyze
                    out=batched_analyze(lens,settings,mode,mtf_fields)
                except Exception as e2:
                    raise ValueError(msg+'; batched fallback failed: '+str(e2)) from e
                out.setdefault('notes',[]).insert(0,'Optiland ray trace failed ('+msg[:180]+'); used batched differentiable even-asphere fallback with valid-ray/pupil-intensity metrics.')
                return out
            raise

BACKENDS={'optiland':OptilandBackend(),'paraxial':ParaxialBackend()}
def availability():
    try: v=importlib.metadata.version('optiland')
    except importlib.metadata.PackageNotFoundError: v=None
    return [{'id':'optiland','available':v is not None,'version':v,'modes':['first_order','spot','mtf'],'devices':['cpu','cuda']}, {'id':'paraxial','available':True,'version':'1','modes':['first_order'],'devices':['cpu']}]

def settings_normalize(s):
    from model import number
    out={'device':s.get('device','cpu'),'pixel_pitch_um':number(s.get('pixel_pitch_um',1),.1,20,'pitch'),'wavelength_um':number(s.get('wavelength_um',.55),.2,2,'wavelength'),'pupil_grid':s.get('pupil_grid',32),'curve':bool(s.get('curve',False)),'ray_aiming':s.get('ray_aiming','robust')}
    if out['device'] not in ('cpu','cuda'): raise ValueError('device must be cpu or cuda')
    if type(out['pupil_grid']) is not int or not 16<=out['pupil_grid']<=256: raise ValueError('pupil_grid 16..256')
    if out['ray_aiming'] not in ('paraxial','iterative','robust'): raise ValueError('ray_aiming must be paraxial, iterative or robust')
    return out

def analyze(lens,backend,settings,mode,mtf_fields=None):
    validate(lens); g=geometry(lens)
    if not g['valid']: raise ValueError('surface intersection detected; repair geometry first')
    if backend not in BACKENDS: raise ValueError('unknown backend')
    if mode not in ('first_order','spot','mtf'): raise ValueError('unknown analysis mode')
    if backend=='paraxial' and settings['device']!='cpu': raise ValueError('paraxial is CPU only')
    start=time.perf_counter(); out=BACKENDS[backend].analyze(lens,settings,mode,mtf_fields)
    return {**out,'backend':backend,'backend_version':next(x['version'] for x in availability() if x['id']==backend),'mode':mode,'settings':settings,'geometry':g,'elapsed_s':time.perf_counter()-start,'qualification':'engineering_preview_not_certified'}