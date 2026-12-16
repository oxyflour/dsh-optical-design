"""Finite, one-at-a-time tolerance objective for centered prescriptions."""
import math
import torch
import ad


def scenarios(n, cfg, ref):
    eye = torch.eye(2*n, dtype=ref.dtype, device=ref.device)
    shifts = torch.cat([eye[:1]*0, eye, -eye])
    return shifts[:, :n]*cfg['radius_relative'], shifts[:, n:]*cfg['axial_mm']


def penalty(mtf, target):
    """[nominal then +/- perturbations, fields, S/T]."""
    cfg = target['sensitivity']
    floor = mtf.new_tensor([r['minimum'] for r in target['mtf']])[:, None]
    deficit = (floor - mtf[1:]).relu() / cfg['mtf_scale']
    drop = (mtf[0] - mtf[1:]).relu() / cfg['mtf_scale']
    return (cfg['mean_shortfall_weight'] * deficit.square().sum((-1,-2)).mean()
            + cfg['rms_drop_squared_weight'] * drop.square().mean()
            + cfg['worst_drop_squared_weight'] * drop.square().amax())


class Screen:
    def __init__(self, lens, target, settings):
        self.lens, self.target, self.settings = lens, target, settings
        ss = lens['surfaces']
        def tensor(values):
            return torch.tensor(values, device=settings['device'], dtype=torch.float64)
        self.base = (tensor([s['curvature'] for s in ss]), tensor([s['conic'] for s in ss]),
                     tensor([[0.] + s['asphere'] + [0.]*(14-len(s['asphere'])) for s in ss]),
                     tensor([s['thickness_mm'] for s in ss]))
        self.semi = [s['semi_diameter_mm'] for s in ss]
        self.index = ad._material_indices(lens, settings['wavelength_um'])
        self.dr, self.dt = scenarios(len(ss), target['sensitivity'], self.base[0])
        self.fields = [r['field'] for r in target['mtf']]

    def evaluate(self, params):
        c, k, a, t = params
        c = c / (1 + self.dr)
        t = t + self.dt
        k, a = k.expand_as(c), a.expand(len(c), -1, -1)
        epd, fov = self.lens['epd_mm'], self.lens['fov_deg']
        par = ad._paraxial(c, k, a, t, epd, self.index)
        geo = ad._geometry_penalty(c, k, a, t, self.semi, 14)
        s, u, invalid, barrier = ad._custom_mtf(
            c, k, a, t, epd, fov, self.index, self.settings['wavelength_um'],
            self.fields+[1.], self.settings['pupil_grid'], 14, self.semi, par,
            125/self.target['pixel_pitch_um'], list(range(len(self.fields))))
        mtf = torch.cat([s,u], dim=-1)
        z = c.new_zeros(1)
        chief = ad._trace_full(c[:1], k[:1], a[:1], t[:1], epd, fov, (1.,),
                               z, z, self.index, 14, compute_opd=False)
        rows = [(row, s[0,i,0], u[0,i,0]) for i,row in enumerate(self.target['mtf'])]
        nom = ad._merit_terms({key: val[0] for key,val in par.items()},
                              {'image_height': chief['y'][0,0,0].abs(), 'mtf_rows': rows},
                              self.target, 'mtf', None)
        risk = penalty(mtf, self.target)
        guard = 1e6*geo.max() + 2000*invalid.mean() + 200*barrier.mean()
        return nom + risk + guard, (nom, risk, guard, mtf, invalid, geo)


def optimize_robust(lens, target, settings, specs, steps):
    """Single-start projected L-BFGS. Retain only feasible measured improvements."""
    import time
    from model import get_parameter, patch, geometry
    from optimize import merit

    if type(steps) is not int or not 1 <= steps <= 200:
        raise ValueError('steps must be 1..200')
    if settings['pixel_pitch_um'] != target['pixel_pitch_um']:
        raise ValueError('robust MTF requires target pixel pitch')
    start = time.perf_counter()
    screen = Screen(lens, target, settings)
    initial = [(get_parameter(lens,i,key)-lo)/(hi-lo) for i,key,lo,hi in specs]
    x = torch.nn.Parameter(screen.base[0].new_tensor([initial]))
    solver = torch.optim.LBFGS([x], max_iter=steps, max_eval=steps*2,
                               history_size=20, line_search_fn='strong_wolfe')
    history = []
    best = None

    def closure():
        nonlocal best
        solver.zero_grad()
        u = x.clamp(0,1)
        params = ad._apply_theta(screen.base,u,specs,1,lens)
        loss,(nom,risk,guard,m,invalid,geo) = screen.evaluate(params)
        score = float(loss.detach())
        if not math.isfinite(score):
            raise ValueError('non-finite robust merit')
        if not history or score < history[0]['initial_merit']:
            if (best is None or score < best[0]) and float(geo.max().detach()) == 0 and not invalid.any():
                changes = [dict(surface=i,parameter=key,value=lo+v*(hi-lo))
                           for (i,key,lo,hi),v in zip(specs,u[0].detach().tolist())]
                try:
                    cand = patch(lens,changes)
                    if geometry(cand)['min_gap_mm'] >= .02:
                        best = (score,cand,float(risk.detach()),float(guard.detach()),
                                float((m[0]-m[1:]).detach().max()))
                except ValueError:
                    pass
        history.append(dict(evaluation=len(history)+1,initial_merit=history[0]['initial_merit'] if history else score,
                            best_merit=best[0] if best else score))
        loss.backward()
        return loss

    solver.step(closure)
    if best is None:
        raise ValueError('no feasible robust candidate within the selected bounds')
    score,cand,risk,guard,worst = best
    metrics = ad.batched_analyze(cand, settings, 'mtf', screen.fields)
    elapsed = time.perf_counter()-start
    metrics.update(settings=settings,mode='mtf',backend='batched AD',elapsed_s=elapsed,
                   geometry=geometry(cand),qualification='engineering_preview_not_certified')
    nominal = merit(metrics,target,'mtf')
    if not math.isclose(score,nominal+risk+guard,rel_tol=1e-6,abs_tol=1e-6):
        raise ValueError('robust nominal validation mismatch')
    metrics['notes'].append(f'单项扰动，无调焦。标称分 {nominal:.4f}，最大 MTF 下降 {worst:.4f}。')
    return cand, dict(algorithm='Robust MTF L-BFGS',initial_merit=history[0]['initial_merit'],
                      best_merit=score,nominal_merit=nominal,sensitivity=risk,guard=guard,
                      worst_drop=worst,history=history,metrics=metrics,elapsed_s=elapsed,
                      evaluations=len(history),tolerances=target['sensitivity'])
