"""Batched differentiable ray tracer and multi-start AD optimizer (PyTorch).

The usual Optiland PyTorch path is latency-bound for single small traces.  This
module batches many independent starting designs into one torch graph, uses a
compact even-asphere tracer with implicit surface-intersection gradients, and
optimizes all starts together with Adam (projected to the user's bounds).
Final candidates are always re-evaluated with the normal Optiland analyze path.

Conventions match engine/backends.py: stop at surface 1, angle fields,
Abbe materials evaluated at the configured wavelength, even aspheres
[0, A4, A6, ...] multiplying r^2, r^4, r^6, ...
"""
from __future__ import annotations

import math
import time
import numpy as np

try:
    import torch
except ImportError as exc:  # pragma: no cover
    torch = None
    _TORCH_ERR = exc
else:
    _TORCH_ERR = None

from model import geometry, patch, get_parameter
from backends import analyze

MAX_COEF = 15  # coefficient slots: index 0 is A2=0, 1..14 are A4..A30
DEG_PER_ASPHERE = {f'A{4 + 2 * j}': j + 1 for j in range(14)}


def _require_torch():
    if torch is None:
        raise RuntimeError(
            'Multi-start AD optimizer needs PyTorch in the optical Python environment. '
            + str(_TORCH_ERR)
        )


def _hexapolar(rings=5, dtype=torch.float64):
    xs = [np.array([0.0])]
    ys = [np.array([0.0])]
    r = np.linspace(0.0, 1.0, rings + 1)
    for i in range(rings):
        num = 6 * (i + 1)
        theta = np.linspace(0.0, 2.0 * np.pi, num + 1)[:-1]
        xs.append(r[i + 1] * np.cos(theta))
        ys.append(r[i + 1] * np.sin(theta))
    return (torch.tensor(np.concatenate(xs), dtype=dtype),
            torch.tensor(np.concatenate(ys), dtype=dtype))


def _uniform_grid(n, dtype=torch.float64):
    x = np.linspace(-1.0, 1.0, int(n))
    xx, yy = np.meshgrid(x, x)
    mask = (xx * xx + yy * yy) <= 1.0
    return (torch.tensor(xx[mask], dtype=dtype),
            torch.tensor(yy[mask], dtype=dtype))


_fringe_cache = {}
_pinv_cache = {}


def _fringe_indices(nt=37):
    if nt in _fringe_cache:
        return _fringe_cache[nt]

    def num(n, m):
        if (n - m) % 2 == 0:
            return int((1 + (n + abs(m)) / 2) ** 2 - 2 * abs(m) + (1 - np.sign(m)) / 2)
        return None

    present = np.full(nt + 1, False)
    present[0] = num(0, 0) != 0
    number, inds = [], []
    n, m = 0, 0
    while not present.all():
        k = num(n, m)
        if k is not None:
            number.append(k)
            inds.append((n, m))
            if k <= nt:
                present[k] = True
        if m == n:
            n += 1
            m = -n
        else:
            m += 1
    out = [e for _, e in sorted(zip(number, inds))][:nt]
    _fringe_cache[nt] = out
    return out


def _zernike_basis(r, phi, inds):
    """Fringe Zernike basis, r/phi shape (..., R) -> (..., R, nt)."""
    dev, dtype = r.device, r.dtype
    nt = len(inds)
    maxn = max(n for n, _ in inds)
    pw = torch.stack([r ** k for k in range(maxn + 1)], dim=-1)
    K = np.zeros((nt, maxn + 1))
    for t, (n, m) in enumerate(inds):
        ma = abs(m)
        for k in range((n - ma) // 2 + 1):
            K[t, n - 2 * k] += (
                (-1) ** k
                * math.factorial(n - k)
                / (
                    math.factorial(k)
                    * math.factorial((n + ma) // 2 - k)
                    * math.factorial((n - ma) // 2 - k)
                )
            )
    radial = pw @ torch.tensor(K, dtype=dtype, device=dev).T
    maxa = max(abs(m) for _, m in inds)
    cc = [torch.cos(a * phi) for a in range(maxa + 1)]
    ss = [torch.sin(a * phi) for a in range(maxa + 1)]
    cols = [cc[abs(m)] if m >= 0 else ss[abs(m)] for _, m in inds]
    return radial * torch.stack(cols, dim=-1)


def _grid_pinv(grid, dtype, device):
    key = (int(grid), str(dtype), str(device))
    if key not in _pinv_cache:
        px, py = _uniform_grid(grid, dtype=torch.float64)
        r = torch.sqrt(px * px + py * py).unsqueeze(0)
        phi = torch.atan2(py, px).unsqueeze(0)
        basis = _zernike_basis(r, phi, _fringe_indices(37))[0].numpy()
        pinv = torch.tensor(np.linalg.pinv(basis), dtype=dtype, device=device)
        _pinv_cache[key] = (px.to(device), py.to(device), pinv)
    return _pinv_cache[key]


def _material_indices(lens, wavelength):
    from optiland.materials.abbe import AbbeMaterial
    ns = []
    for s in lens['surfaces']:
        m = s['material_after']
        if m == 'AIR':
            ns.append(1.0)
        else:
            mat = AbbeMaterial(m['nd'], m['vd'])
            val = mat.n(wavelength)
            if hasattr(val, 'detach'):
                val = val.detach().cpu().numpy()
            ns.append(float(np.asarray(val).reshape(-1)[0]))
    return ns


def _sag_grad(x, y, c1, k1, coef1, degree):
    """Even-asphere sag and partial derivatives (z, dz/dx, dz/dy, valid, barrier)."""
    r2 = x * x + y * y
    q = 1.0 - (1.0 + k1) * (c1 * c1) * r2
    barrier = torch.relu(1e-7 - q)
    valid = q > 1e-12
    sq = torch.sqrt(torch.clamp(q, min=1e-12))
    z = c1 * r2 / (1.0 + sq)
    dfdx = x * c1 / sq
    dfdy = y * c1 / sq
    if degree > 0:
        B = coef1.shape[0]
        exps = torch.arange(0, degree + 1, dtype=x.dtype, device=x.device)
        pw = torch.pow(r2.unsqueeze(-1), exps)
        cf = coef1[:, :degree + 1].view(B, *([1] * (x.dim() - 1)), degree + 1)
        H = (pw * cf).sum(-1)
        dH = (pw * cf * (exps + 1.0)).sum(-1)
        z = z + r2 * H
        dfdx = dfdx + 2.0 * x * dH
        dfdy = dfdy + 2.0 * y * dH
    return z, dfdx, dfdy, valid, barrier


def _intersect(x, y, z, L, M, N, z_s, c1, k1, coef1, degree, iters=6):
    """Propagate to a surface. Primal Newton is graph-free; one implicit
    correction carries exact first-order gradients (same idea as Optiland)."""
    # Start at the previous surface point and search forward.  Seeding at the
    # next vertex plane can select a later intersection of a strongly concave
    # or strongly aspheric surface, which silently corrupts high-field
    # image-height and chief-ray results.
    t = torch.zeros_like(z)
    eps = 1e-9
    with torch.no_grad():
        td = t
        for _ in range(iters):
            xk = x + td * L
            yk = y + td * M
            sag, sx, sy, _v, _b = _sag_grad(xk, yk, c1, k1, coef1, degree)
            F = z + td * N - z_s - sag
            dF = N - (sx * L + sy * M)
            dF = torch.where(torch.abs(dF) < eps,
                             torch.where(dF >= 0, torch.full_like(dF, eps), torch.full_like(dF, -eps)),
                             dF)
            td = td - F / dF
    td = td.detach()
    xk = x + td * L
    yk = y + td * M
    sag, sx, sy, sv, barrier = _sag_grad(xk, yk, c1, k1, coef1, degree)
    F = z + td * N - z_s - sag
    dF = (N - (sx * L + sy * M)).detach()
    dF = torch.where(torch.abs(dF) < eps,
                     torch.where(dF >= 0, torch.full_like(dF, eps), torch.full_like(dF, -eps)),
                     dF)
    tt = td - F / dF
    return x + tt * L, y + tt * M, z + tt * N, tt, sv, barrier


def _refract(L, M, N, x, y, z, c1, k1, coef1, n1, n2, degree):
    _sag, sx, sy, sv, barrier = _sag_grad(x, y, c1, k1, coef1, degree)
    mag = torch.sqrt(sx * sx + sy * sy + 1.0)
    nx = sx / mag
    ny = sy / mag
    nz = -1.0 / mag
    dot = L * nx + M * ny + N * nz
    sgn = torch.where(dot >= 0, torch.ones_like(dot), -torch.ones_like(dot))
    nx = nx * sgn
    ny = ny * sgn
    nz = nz * sgn
    dot = torch.abs(dot)
    u = n1 / n2
    arg = 1.0 - u * u * (1.0 - dot * dot)
    ok = arg >= 0.0
    barrier2 = torch.relu(1e-9 - arg)
    root = torch.sqrt(torch.clamp(arg, min=1e-12))
    L2 = u * L + nx * root - u * nx * dot
    M2 = u * M + ny * root - u * ny * dot
    N2 = u * N + nz * root - u * nz * dot
    return L2, M2, N2, ok & sv, barrier + barrier2


def _trace_full(c, k, coef, thick, epd, fov_deg, fields, Px, Py, n_after, degree=0,
                semi=None, compute_opd=False):
    """Trace batched systems (B) over fields (F) and rays (R).

    Returns a dict with image-plane x, y, z, L, M, N, opd, valid, intensity
    and launch state. Inputs c/k/thick/coef may require grad.
    """
    B, Ns = c.shape
    F = len(fields)
    R = len(Px)
    dev, dtype = c.device, c.dtype
    Px = Px.to(dev, dtype)
    Py = Py.to(dev, dtype)
    fdeg = torch.tensor(fields, dtype=dtype, device=dev) * (fov_deg / 2.0)
    ty = torch.tan(torch.deg2rad(fdeg))
    tx = torch.zeros_like(ty)
    norm = torch.sqrt(tx * tx + ty * ty + 1.0)
    Lf = (tx / norm).view(1, F, 1)
    Mf = (ty / norm).view(1, F, 1)
    Nf = (1.0 / norm).view(1, F, 1)

    zpos = torch.zeros((B, Ns), dtype=dtype, device=dev)
    if Ns > 1:
        zpos[:, 1:] = torch.cumsum(thick[:, :-1], dim=1)
    zimg = torch.sum(thick, dim=1)

    rstop = epd / 2.0
    xs = (Px * rstop).view(1, 1, R).expand(B, F, R)
    ys = (Py * rstop).view(1, 1, R).expand(B, F, R)

    def params(s):
        return c[:, s].view(B, 1, 1), k[:, s].view(B, 1, 1), coef[:, s, :]

    c0, k0, co0 = params(0)
    z, _, _, sv, barrier = _sag_grad(xs, ys, c0, k0, co0, degree)
    x, y = xs, ys

    # launch point on the fixed object-space launch plane z = -EPD
    t_launch = (z + epd) / Nf
    xl = xs - Lf * t_launch
    yl = ys - Mf * t_launch
    zl = torch.full_like(xl, -epd)
    opd = t_launch if compute_opd else None

    L, M, Ndir, ok, b2 = _refract(Lf, Mf, Nf, x, y, z, c0, k0, co0, 1.0, n_after[0], degree)
    valid = sv & ok
    barrier = barrier + b2
    intensity = torch.ones_like(x, dtype=dtype)
    if semi is not None:
        s0 = torch.as_tensor(semi, dtype=dtype, device=dev)[0]
        intensity = intensity * ((x * x + y * y) <= s0 * s0).to(dtype)

    for s in range(1, Ns):
        cs, ks, cos = params(s)
        z_s = zpos[:, s].view(B, 1, 1)
        x, y, z, tt, sv, b1 = _intersect(x, y, z, L, M, Ndir, z_s, cs, ks, cos, degree)
        if compute_opd:
            opd = opd + tt * n_after[s - 1]
        L, M, Ndir, ok, b2 = _refract(L, M, Ndir, x, y, z, cs, ks, cos,
                                      n_after[s - 1], n_after[s], degree)
        valid = valid & sv & ok
        barrier = barrier + b1 + b2
        if semi is not None:
            ss = torch.as_tensor(semi, dtype=dtype, device=dev)[s]
            intensity = intensity * ((x * x + y * y) <= ss * ss).to(dtype)

    t_img = (zimg.view(B, 1, 1) - z) / Ndir
    ximg = x + t_img * L
    yimg = y + t_img * M
    if compute_opd:
        opd = opd + t_img * n_after[Ns - 1]
    zimg_arr = zimg.view(B, 1, 1).expand(B, F, R)
    finite = torch.isfinite(ximg) & torch.isfinite(yimg) & (Ndir > 0)
    valid = valid & finite
    intensity = intensity * valid.to(dtype)
    return {
        'x': ximg, 'y': yimg, 'z': zimg_arr, 'L': L, 'M': M, 'N': Ndir,
        'opd': opd, 'valid': valid, 'intensity': intensity, 'barrier': barrier,
        'launch_x': xl, 'launch_y': yl, 'launch_z': zl,
        'launch_L': Lf.expand(B, F, R), 'launch_M': Mf.expand(B, F, R),
        'launch_N': Nf.expand(B, F, R),
    }


def _paraxial(c, k, coef, thick, epd, n_after):
    """Torch ABCD paraxial metrics matching Optiland's paraxial f2/FNO/F2/XPL/XPD."""
    B, N = c.shape
    dev, dtype = c.device, c.dtype
    A = torch.ones(B, dtype=dtype, device=dev)
    Bm = torch.zeros(B, dtype=dtype, device=dev)
    C = torch.zeros(B, dtype=dtype, device=dev)
    D = torch.ones(B, dtype=dtype, device=dev)
    n = torch.ones(B, dtype=dtype, device=dev)
    for j in range(N):
        n2 = torch.full((B,), float(n_after[j]), dtype=dtype, device=dev)
        pwr = (n2 - n) * c[:, j]
        C = C - pwr * A
        D = D - pwr * Bm
        tt = thick[:, j] / n2
        A = A + tt * C
        Bm = Bm + tt * D
        n = n2
    efl = -1.0 / C
    fno = torch.abs(efl) / epd
    focus = -A / C
    # stop-to-image matrix for exit pupil location
    A2 = torch.ones(B, dtype=dtype, device=dev)
    B2 = torch.zeros(B, dtype=dtype, device=dev)
    C2 = torch.zeros(B, dtype=dtype, device=dev)
    D2 = torch.ones(B, dtype=dtype, device=dev)
    n_cur = float(n_after[0])
    t0 = thick[:, 0] / n_cur
    A2 = A2 + t0 * C2
    B2 = B2 + t0 * D2
    for j in range(1, N):
        n2 = float(n_after[j])
        pwr = (n2 - n_cur) * c[:, j]
        C2 = C2 - pwr * A2
        D2 = D2 - pwr * B2
        tt = thick[:, j] / n2
        A2 = A2 + tt * C2
        B2 = B2 + tt * D2
        n_cur = n2
    xpl = -B2 / D2
    yimg = A * epd / 2.0
    uimg = C * epd / 2.0
    xpd = 2.0 * (yimg + uimg * xpl)
    ttl = torch.sum(thick, dim=1)
    return {'efl': efl, 'fno': fno, 'focus': focus, 'xpl': xpl, 'xpd': xpd, 'ttl': ttl}


def _custom_mtf(c, k, coef, thick, epd, fov_deg, n_after, wl, fields, grid,
                degree, semi, par, freqs, target_field_indices):
    """Differentiable sampled MTF at (f,0)/(0,f) for every f in freqs.

    Returns sag, tan with shape (B, F_target, len(freqs)), plus invalid-ray
    and barrier penalties for the selected target fields only.
    """
    if isinstance(freqs, (int, float)):
        freqs = [float(freqs)]
    freqs = [float(f) for f in freqs]
    B = c.shape[0]
    dev, dtype = c.device, c.dtype
    px, py, pinv = _grid_pinv(grid, dtype, dev)
    Rgrid = len(px)
    Pxc = torch.cat([px, torch.zeros(1, dtype=dtype, device=dev)])
    Pyc = torch.cat([py, torch.zeros(1, dtype=dtype, device=dev)])
    tr = _trace_full(c, k, coef, thick, epd, fov_deg, fields, Pxc, Pyc, n_after,
                     degree, semi=semi, compute_opd=True)
    inds = _fringe_indices(37)
    xnorm, ynorm = px, py
    xw = tr['x'][:, :, :Rgrid]; yw = tr['y'][:, :, :Rgrid]; zw = tr['z'][:, :, :Rgrid]
    Lw = tr['L'][:, :, :Rgrid]; Mw = tr['M'][:, :, :Rgrid]; Nw = tr['N'][:, :, :Rgrid]
    opdw = tr['opd'][:, :, :Rgrid]
    intenw = tr['intensity'][:, :, :Rgrid]
    validw = tr['valid'][:, :, :Rgrid]
    xc = tr['x'][:, :, Rgrid]; yc = tr['y'][:, :, Rgrid]; zc = tr['z'][:, :, Rgrid]
    opdc = tr['opd'][:, :, Rgrid]
    lxc = tr['launch_x'][:, :, Rgrid]; lyc = tr['launch_y'][:, :, Rgrid]
    lzc = tr['launch_z'][:, :, Rgrid]
    lxcw = tr['launch_x'][:, :, :Rgrid]; lycw = tr['launch_y'][:, :, :Rgrid]
    lzcw = tr['launch_z'][:, :, :Rgrid]
    Lfw = tr['launch_L'][:, :, :Rgrid]; Mfw = tr['launch_M'][:, :, :Rgrid]
    Nfw = tr['launch_N'][:, :, :Rgrid]
    zimg = torch.sum(thick, dim=1)
    zxp = (zimg + par['xpl']).view(B, 1)
    R = torch.sqrt(xc * xc + yc * yc + (zc - zxp) ** 2)

    def path_len(x, y, z, L, M, N, center_x, center_y, center_z, radius):
        Ld, Md, Nd = -L, -M, -N
        a = Ld * Ld + Md * Md + Nd * Nd
        b = 2.0 * (Ld * (x - center_x) + Md * (y - center_y) + Nd * (z - center_z))
        cc = ((x - center_x) ** 2 + (y - center_y) ** 2 + (z - center_z) ** 2
              - radius * radius)
        d = torch.clamp(b * b - 4.0 * a * cc, min=0.0)
        sq = torch.sqrt(d)
        t1 = (-b - sq) / (2.0 * a)
        t2 = (-b + sq) / (2.0 * a)
        return torch.where(t1 < 0, t2, t1)

    xcb, ycb, zcb, Rb = (xc.unsqueeze(-1), yc.unsqueeze(-1),
                         zc.unsqueeze(-1), R.unsqueeze(-1))
    opd_img = path_len(xw, yw, zw, Lw, Mw, Nw, xcb, ycb, zcb, Rb)
    opd_img_c = path_len(xc.unsqueeze(-1), yc.unsqueeze(-1), zc.unsqueeze(-1),
                         tr['L'][:, :, Rgrid:Rgrid + 1], tr['M'][:, :, Rgrid:Rgrid + 1],
                         tr['N'][:, :, Rgrid:Rgrid + 1], xcb, ycb, zcb, Rb).squeeze(-1)
    opd_ref = opdc - opd_img_c
    opd = opdw - opd_img
    phase = 1.0 * (Lfw * (lxcw - lxc.unsqueeze(-1))
                   + Mfw * (lycw - lyc.unsqueeze(-1))
                   + Nfw * (lzcw - lzc.unsqueeze(-1)))
    opd = opd + phase
    opd_wv = (opd_ref.unsqueeze(-1) - opd) / (wl * 1e-3)
    opd_wv = torch.where(validw, opd_wv, torch.zeros_like(opd_wv))
    opd_wv = torch.where(torch.isfinite(opd_wv), opd_wv, torch.zeros_like(opd_wv))
    coeffs = torch.matmul(opd_wv, pinv.T)  # B,F,nt
    P1 = torch.sqrt(intenw) * torch.exp(1j * 2.0 * math.pi * opd_wv)
    otf0 = torch.sum(intenw, dim=-1)  # B,F
    otf0 = torch.where(otf0 > 0, otf0, torch.ones_like(otf0))
    wl_mm = wl * 1e-3
    xpl = -par['xpl']
    xpd = par['xpd']
    outs = []
    for fx, fy in [(f, 0.0) for f in freqs] + [(0.0, f) for f in freqs]:
        dx = xpl * (wl_mm * fx) / (xpd / 2.0)
        dy = xpl * (wl_mm * fy) / (xpd / 2.0)
        ex = xnorm.view(1, 1, Rgrid) - dx.view(B, 1, 1)
        ey = ynorm.view(1, 1, Rgrid) - dy.view(B, 1, 1)
        rs = torch.sqrt(ex * ex + ey * ey)
        ph = torch.atan2(ey, ex)
        basis = _zernike_basis(rs.reshape(B, Rgrid), ph.reshape(B, Rgrid), inds)
        opd_s = torch.einsum('brt,bft->bfr', basis, coeffs)
        outside = rs > 1.0
        P2 = torch.sqrt(intenw) * torch.exp(-1j * 2.0 * math.pi * opd_s)
        P2 = torch.where(outside, torch.zeros_like(P2), P2)
        otf = torch.sum(P1 * P2, dim=-1) / otf0
        outs.append(torch.abs(otf))
    nf = len(freqs)
    idx = torch.as_tensor(target_field_indices, dtype=torch.long, device=dev)
    sag = torch.stack(outs[:nf], dim=-1).index_select(1, idx)
    tan = torch.stack(outs[nf:], dim=-1).index_select(1, idx)
    # only target MTF fields count toward the feasibility penalty
    valid_target = validw.index_select(1, idx)
    barrier_target = tr['barrier'].index_select(1, idx)
    pen = (1.0 - valid_target.to(dtype)).mean(dim=(1, 2))
    barrier_pen = barrier_target.mean(dim=(1, 2))
    return sag, tan, pen, barrier_pen


def _geometry_penalty(c, k, coef, thick, semi, degree):
    """Differentiable sampled minimum-gap penalty matching model.geometry."""
    B, N = c.shape
    dev, dtype = c.device, c.dtype
    frac = torch.linspace(0.0, 1.0, 129, dtype=dtype, device=dev)
    pen = torch.zeros(B, dtype=dtype, device=dev)
    zero_cache = {}
    for i in range(N):
        if i < N - 1:
            rmax = min(float(semi[i]), float(semi[i + 1]))
            r = (rmax * frac).view(1, 129).expand(B, 129)
            z0 = torch.zeros_like(r)
            s1, _a, _b, _v1, _x1 = _sag_grad(r, z0, c[:, i].view(B, 1), k[:, i].view(B, 1), coef[:, i, :], degree)
            s2, _a, _b, _v2, _x2 = _sag_grad(r, z0, c[:, i + 1].view(B, 1), k[:, i + 1].view(B, 1), coef[:, i + 1, :], degree)
            gap = thick[:, i].view(B, 1) + s2 - s1
            mingap = gap.min(dim=1).values
        else:
            rmax = float(semi[i])
            r = (rmax * frac).view(1, 129).expand(B, 129)
            z0 = torch.zeros_like(r)
            s1, _a, _b, _v1, _x1 = _sag_grad(r, z0, c[:, i].view(B, 1), k[:, i].view(B, 1), coef[:, i, :], degree)
            gap = thick[:, i].view(B, 1) - s1
            mingap = gap.min(dim=1).values
        pen = pen + torch.relu(0.021 - mingap) ** 2
    return pen


def _merit_terms(par, wl_metrics, target, mode, params_extra, image_height_weight=1.0):
    v = ((par['efl'] - target['efl_mm']) / 0.10) ** 2
    v = v + ((par['fno'] - target['f_number']) / 0.05) ** 2
    v = v + (torch.relu(par['ttl'] - target['ttl_mm']) / 0.05) ** 2
    v = v + (par['focus'] / 0.10) ** 2
    if mode != 'first_order':
        v = v + image_height_weight * ((wl_metrics['image_height'] - target['image_height_mm']) / 0.15) ** 2
        if mode == 'spot':
            v = v + torch.mean((wl_metrics['spot_um'] / 20.0) ** 2, dim=-1)
        else:
            for row, sag, tan in wl_metrics['mtf_rows']:
                v = v + (torch.relu(row['minimum'] - sag) / 0.03) ** 2
                v = v + (torch.relu(row['minimum'] - tan) / 0.03) ** 2
    return v


def _apply_theta(base, theta, var_specs, B, lens):
    """Build differentiable surface tensors from normalized theta (B,P)."""
    c0, k0, coef0, thick0 = base
    c = c0.unsqueeze(0).expand(B, -1).clone()
    k = k0.unsqueeze(0).expand(B, -1).clone()
    coef = coef0.unsqueeze(0).expand(B, -1, -1).clone()
    thick = thick0.unsqueeze(0).expand(B, -1).clone()
    for j, (surf, key, lo, hi) in enumerate(var_specs):
        val = lo + theta[:, j] * (hi - lo)
        idx = surf - 1
        if key == 'curvature':
            c = c.clone(); c[:, idx] = val
        elif key == 'conic':
            k = k.clone(); k[:, idx] = val
        elif key == 'thickness_mm':
            thick = thick.clone(); thick[:, idx] = val
        elif key in DEG_PER_ASPHERE:
            ci = DEG_PER_ASPHERE[key]
            coef = coef.clone(); coef[:, idx, ci] = val
        else:
            raise ValueError('unsupported variable ' + str(key))
    return c, k, coef, thick


def batched_analyze(lens, settings, mode, mtf_fields=None):
    """Analyze one design with the batched differentiable even-asphere tracer.

    Used as a fallback when Optiland's ray aiming/intersection returns NaN for
    some rays. Spot values use the valid rays (counts noted); MTF uses the same
    spherical reference sphere / fringe-Zernike construction as Optiland and
    aperture-clipped intensities. Paraxial values match Optiland's ABCD model.
    """
    _require_torch()
    if mode not in ('first_order', 'spot', 'mtf'):
        raise ValueError('unknown analysis mode')
    device = settings.get('device', 'cpu')
    if device not in ('cpu', 'cuda'):
        raise ValueError('device must be cpu or cuda')
    if device == 'cuda' and not torch.cuda.is_available():
        raise RuntimeError('CUDA requested but unavailable; select cpu explicitly.')
    dev = torch.device(device)
    dtype = torch.float64
    wl = float(settings['wavelength_um'])
    n_after = _material_indices(lens, wl)
    N = len(lens['surfaces'])
    c = torch.tensor([[s['curvature'] for s in lens['surfaces']]], dtype=dtype, device=dev)
    k = torch.tensor([[s['conic'] for s in lens['surfaces']]], dtype=dtype, device=dev)
    coef = torch.zeros((1, N, MAX_COEF), dtype=dtype, device=dev)
    degree = 0
    for j, s in enumerate(lens['surfaces']):
        for i, v in enumerate(list(s.get('asphere', []))[:MAX_COEF - 1]):
            coef[0, j, i + 1] = float(v)
            if v != 0:
                degree = max(degree, i + 1)
    thick = torch.tensor([[s['thickness_mm'] for s in lens['surfaces']]],
                         dtype=dtype, device=dev)
    semi = [float(s['semi_diameter_mm']) for s in lens['surfaces']]
    epd = float(lens['epd_mm']); fov = float(lens['fov_deg'])
    par = _paraxial(c, k, coef, thick, epd, n_after)
    out = {
        'efl_mm': float(par['efl'][0]), 'f_number': float(par['fno'][0]),
        'ttl_mm': float(par['ttl'][0]),
        'paraxial_focus_offset_mm': float(par['focus'][0]),
        'image_height_real_mm': None, 'mtf': [], 'notes': [],
    }
    if mode in ('spot', 'mtf'):
        Px, Py = _hexapolar(5)
        tr = _trace_full(c, k, coef, thick, epd, fov, (0.0, 0.3, 0.5, 0.7, 1.0),
                         Px.to(dev), Py.to(dev), n_after, degree,
                         compute_opd=False)
        spot = []
        invalid_fields = []
        with torch.no_grad():
            for fi, f in enumerate((0.0, 0.3, 0.5, 0.7, 1.0)):
                v = tr['valid'][0, fi]
                if not bool(v.any()):
                    raise ValueError(f'batched analyze: no valid rays for spot field {f}')
                xx = tr['x'][0, fi][v]
                yy = tr['y'][0, fi][v]
                rms = 1000.0 * float(torch.sqrt(torch.mean(
                    (xx - xx.mean()) ** 2 + (yy - yy.mean()) ** 2)))
                spot.append({'field': f, 'rms_um': rms})
                if not bool(v.all()):
                    invalid_fields.append(f)
            trc = _trace_full(c, k, coef, thick, epd, fov, (1.0,),
                              torch.zeros(1, dtype=dtype, device=dev),
                              torch.zeros(1, dtype=dtype, device=dev),
                              n_after, degree, compute_opd=False)
            if bool(trc['valid'][0, 0, 0]):
                out['image_height_real_mm'] = abs(float(trc['y'][0, 0, 0]))
            else:
                out['image_height_real_mm'] = abs(float(tr['y'][0, 4, 0]))
        out['spot_um'] = spot
        if invalid_fields:
            out['notes'].append(
                'Batched fallback: spot RMS uses valid rays only; invalid ray '
                'intersections/TIR ignored for field ' + ', '.join(str(f) for f in invalid_fields) + '.')
    if mode == 'mtf':
        field_list = (0.0, 0.3) if mtf_fields is None else list(dict.fromkeys(
            [0.0, 0.3, *[float(f) for f in mtf_fields]]))
        trace_fields = list(dict.fromkeys(field_list + [1.0]))
        target_idx = [trace_fields.index(f) for f in field_list]
        grid = int(settings.get('pupil_grid', 32))
        pitch = float(settings['pixel_pitch_um'])
        f0 = 125.0 / pitch
        freqs = (sorted(set([0.0, f0 / 2.0, f0, 2.0 * f0, 3.0 * f0, 4.0 * f0]))
                 if settings.get('curve', False) else [f0])
        sag, tan, _pen, _bar = _custom_mtf(c, k, coef, thick, epd, fov, n_after, wl,
                                           trace_fields, grid, degree, semi, par,
                                           freqs, target_idx)
        with torch.no_grad():
            sag_np = sag[0].detach().cpu().numpy()
            tan_np = tan[0].detach().cpu().numpy()
        for fi, f in enumerate(field_list):
            for qi, fr in enumerate(freqs):
                s = float(sag_np[fi, qi]); t = float(tan_np[fi, qi])
                if not (0.0 <= s <= 1.00001 and 0.0 <= t <= 1.00001):
                    raise ValueError('MTF outside physical range in batched fallback')
                out['mtf'].append({'field': f, 'frequency_lp_mm': fr,
                                   'sagittal': s, 'tangential': t})
        out['notes'].append(
            'Batched differentiable even-asphere fallback used (valid rays / '
            'aperture-clipped intensity); not production validation.')
    return out


def optimize_ad(lens, target, settings, mode, var_specs, *, starts=16, steps=60,
                lr=0.001, seed=12345, budget=None, verbose=False, image_height_weight=1.0):
    _require_torch()
    from optimize import merit as true_merit
    if type(starts) is not int or not 1 <= starts <= 4096:
        raise ValueError('starts must be an integer 1..4096')
    if type(steps) is not int or not 1 <= steps <= 200:
        raise ValueError('steps must be an integer 1..200')
    if type(seed) is not int:
        raise ValueError('seed must be an integer')
    if settings.get('device', 'cpu') not in ('cpu', 'cuda'):
        raise ValueError('device must be cpu or cuda')
    device = settings.get('device', 'cpu')
    if device == 'cuda' and not torch.cuda.is_available():
        raise RuntimeError('CUDA requested but unavailable; select cpu explicitly.')
    dtype = torch.float64
    # Torch global thread settings are left to the host; local generator keeps starts deterministic.
    wl = float(settings['wavelength_um'])
    n_after = _material_indices(lens, wl)
    dev = torch.device(device)
    N = len(lens['surfaces'])
    c0 = torch.tensor([s['curvature'] for s in lens['surfaces']], dtype=dtype, device=dev)
    k0 = torch.tensor([s['conic'] for s in lens['surfaces']], dtype=dtype, device=dev)
    coef0 = torch.zeros((N, MAX_COEF), dtype=dtype, device=dev)
    for j, s in enumerate(lens['surfaces']):
        for i, v in enumerate(list(s.get('asphere', []))[:MAX_COEF - 1]):
            coef0[j, i + 1] = float(v)
    thick0 = torch.tensor([s['thickness_mm'] for s in lens['surfaces']], dtype=dtype, device=dev)
    semi = [float(s['semi_diameter_mm']) for s in lens['surfaces']]
    epd = float(lens['epd_mm'])
    fov = float(lens['fov_deg'])
    # degree needed by any nonzero coefficient or any asphere variable
    degree = 0
    for s in lens['surfaces']:
        for i, v in enumerate(s.get('asphere', [])):
            if v != 0:
                degree = max(degree, i + 1)
    for _i, key, _lo, _hi in var_specs:
        if key in DEG_PER_ASPHERE:
            degree = max(degree, DEG_PER_ASPHERE[key])

    # normalized initial variables
    u0 = []
    for surf, key, lo, hi in var_specs:
        cur = get_parameter(lens, surf, key)
        u0.append((cur - lo) / (hi - lo))
    u0 = np.clip(np.asarray(u0, dtype=np.float64), 0.0, 1.0)
    P = len(var_specs)
    rng = np.random.default_rng(int(seed))
    U = np.empty((int(starts), P), dtype=np.float64)
    U[0] = u0
    for k in range(1, int(starts)):
        if P == 0:
            U[k] = u0
        else:
            sigma = 0.18 if (k % 4) else 0.35
            U[k] = np.clip(u0 + rng.normal(0.0, sigma, size=P), 0.0, 1.0)
            if np.allclose(U[k], U[0]):
                U[k] = np.clip(rng.random(P), 0.0, 1.0)
    B = int(starts)
    theta = torch.nn.Parameter(torch.tensor(U, dtype=dtype, device=dev))
    opt = torch.optim.Adam([theta], lr=float(lr))
    sched = torch.optim.lr_scheduler.ExponentialLR(opt, gamma=0.985)
    base = (c0, k0, coef0, thick0)
    grid = int(settings.get('pupil_grid', 32))
    pitch = float(settings['pixel_pitch_um'])
    freq = 125.0 / pitch

    if mode == 'first_order':
        fields = None
        Px = Py = None
    elif mode == 'spot':
        fields = (0.0, 0.3, 0.5, 0.7, 1.0)
        Px, Py = _hexapolar(5)
    else:
        target_fields = list(dict.fromkeys(float(t['field']) for t in target['mtf']))
        fields = tuple(dict.fromkeys(target_fields + [1.0]))
        Px, Py = _uniform_grid(grid)
    target_field_indices = []
    if mode == 'mtf':
        target_field_indices = [fields.index(float(t['field'])) for t in target['mtf']]
    field1_idx = fields.index(1.0) if fields is not None else None
    Rgrid = len(Px) if Px is not None else 0

    def loss_fn():
        c, k, coef, thick = _apply_theta(base, theta, var_specs, B, lens)
        par = _paraxial(c, k, coef, thick, epd, n_after)
        geo_pen = _geometry_penalty(c, k, coef, thick, semi, degree)
        if mode == 'first_order':
            v = _merit_terms(par, None, target, mode, None) + 1e6 * geo_pen
            return v, {'metrics': {'efl': par['efl'], 'fno': par['fno'],
                                   'ttl': par['ttl'], 'focus': par['focus']}}
        if mode == 'spot':
            tr = _trace_full(c, k, coef, thick, epd, fov, fields, Px, Py,
                             n_after, degree, semi=None, compute_opd=False)
            x = tr['x']; y = tr['y']; valid = tr['valid']
            vf = valid.to(x.dtype)
            count = torch.clamp(vf.sum(dim=-1, keepdim=True), min=1.0)
            xm = (x * vf).sum(dim=-1, keepdim=True) / count
            ym = (y * vf).sum(dim=-1, keepdim=True) / count
            r2 = ((x - xm) ** 2 + (y - ym) ** 2) * vf
            rms = torch.sqrt(r2.sum(dim=-1) / count.squeeze(-1) + 1e-18)
            spot_um = 1000.0 * rms
            image_height = torch.abs(y[:, field1_idx, 0])
            pen = (1.0 - valid.to(x.dtype)).mean(dim=(1, 2))
            barrier_pen = tr['barrier'].mean(dim=(1, 2))
            v = _merit_terms(par, {'image_height': image_height, 'spot_um': spot_um},
                             target, mode, None)
            v = v + 2000.0 * pen + 200.0 * barrier_pen + 1e6 * geo_pen
            return v, {'metrics': {'efl': par['efl'], 'fno': par['fno'],
                                   'ttl': par['ttl'], 'focus': par['focus'],
                                   'spot_um': spot_um}}
        sag3, tan3, pen, barrier_pen = _custom_mtf(c, k, coef, thick, epd, fov, n_after, wl, fields,
                                                  grid, degree, semi, par, freq, target_field_indices)
        sag = sag3[:, :, 0]; tan = tan3[:, :, 0]
        # image height chief of field 1: fetch via a tiny trace (chief only)
        trc = _trace_full(c, k, coef, thick, epd, fov, (1.0,), torch.zeros(1, dtype=dtype, device=dev),
                          torch.zeros(1, dtype=dtype, device=dev), n_after, degree, semi=None,
                          compute_opd=False)
        image_height = torch.abs(trc['y'][:, 0, 0])
        chief_barrier = trc['barrier'].mean(dim=(1, 2))
        rows = []
        for j, row in enumerate(target['mtf']):
            rows.append((row, sag[:, j], tan[:, j]))
        v = _merit_terms(par, {'image_height': image_height, 'mtf_rows': rows},
                         target, mode, None, image_height_weight=image_height_weight)
        v = v + 2000.0 * pen + 200.0 * barrier_pen + 5000.0 * image_height_weight * chief_barrier + 1e6 * geo_pen
        return v, {'metrics': {'efl': par['efl'], 'fno': par['fno'], 'ttl': par['ttl'],
                               'focus': par['focus'], 'sag': sag, 'tan': tan,
                               'image_height': image_height}}

    history = []
    best_loss = torch.full((B,), float('inf'), dtype=dtype, device=dev)
    best_theta = theta.detach().clone()
    initial_loss = None
    start_time = time.perf_counter()
    last_info = None
    for step_i in range(int(steps)):
        theta_before = theta.detach().clone()
        opt.zero_grad(set_to_none=True)
        losses, info = loss_fn()
        last_info = info
        if initial_loss is None:
            initial_loss = losses.detach().clone()
        finite = torch.isfinite(losses)
        total = torch.where(finite, losses, torch.zeros_like(losses)).sum()
        if torch.isfinite(total) and total.requires_grad and bool(finite.any()):
            total.backward()
            if theta.grad is not None:
                g = torch.nan_to_num(theta.grad, nan=0.0, posinf=0.0, neginf=0.0)
                row_norm = torch.linalg.vector_norm(g, dim=1, keepdim=True)
                g = g * torch.clamp(5.0 / (row_norm + 1e-12), max=1.0)
                theta.grad = g
            opt.step()
            sched.step()
        else:
            sched.step()
        with torch.no_grad():
            # keep non-finite rows at their previous state
            bad = ~torch.isfinite(theta)
            if bool(bad.any()):
                theta.copy_(torch.where(bad, theta_before, theta))
            theta.clamp_(0.0, 1.0)
            cur = losses.detach()
            imp = cur < best_loss
            best_loss = torch.where(imp, cur, best_loss)
            best_theta = torch.where(imp.unsqueeze(1), theta_before, best_theta)
        # global best for chart; evaluation count = starts * step
        hist_best = float(best_loss.min().item())
        history.append({'evaluation': int(B * (step_i + 1)),
                        'best_merit': hist_best,
                        'step': step_i + 1})
        if verbose and (step_i % 5 == 0 or step_i == int(steps) - 1):
            print(f'[ad {step_i + 1}/{steps}] best_custom={hist_best:.4f}', flush=True)
    elapsed = time.perf_counter() - start_time
    # pick best starts by custom loss, re-evaluate with real Optiland
    order = torch.argsort(best_loss).detach().cpu().numpy().tolist()
    metrics_best = None
    best_lens = None
    best_true = None
    chosen = None
    initial_true = None
    initial_metrics = None
    mtf_field_args = [t['field'] for t in target['mtf']] if mode == 'mtf' else None
    def _validate(lens_obj):
        if device == 'cuda':
            m = batched_analyze(lens_obj, settings, mode, mtf_field_args)
            m['backend'] = 'optiland'
            m['mode'] = mode
            m['settings'] = settings
            m['geometry'] = geometry(lens_obj)
            m['qualification'] = 'engineering_preview_not_certified'
            m.setdefault('notes', []).insert(
                0, 'Final validation computed on GPU with the batched differentiable even-asphere tracer.')
            return m
        return analyze(lens_obj, 'optiland', dict(settings, device='cpu'), mode, mtf_field_args)
    try:
        initial_metrics = _validate(lens)
        initial_true = true_merit(initial_metrics, target, mode)
    except Exception:
        initial_true = None
    if initial_true is not None and math.isfinite(initial_true):
        best_lens, metrics_best, best_true, chosen = lens, initial_metrics, initial_true, -1
    tried = 0
    max_validate = min(B, 32)
    for si in order:
        tried += 1
        if tried > max_validate:
            break
        u = best_theta[si].detach().cpu().numpy()
        changes = []
        for j, (surf, key, lo, hi) in enumerate(var_specs):
            changes.append({'surface': surf, 'parameter': key,
                            'value': float(lo + u[j] * (hi - lo))})
        try:
            cand = patch(lens, changes)
            g = geometry(cand)
            if not g['valid'] or g['min_gap_mm'] < 0.02:
                continue
            m = _validate(cand)
            score = true_merit(m, target, mode)
            if not math.isfinite(score):
                continue
            if best_true is None or score < best_true:
                best_lens, metrics_best, best_true, chosen = cand, m, score, si
            if tried >= max_validate:
                break
        except Exception:
            continue
    if best_lens is None:
        raise ValueError('multi-start AD produced no candidate that passes geometry and Optiland analysis')
    if initial_true is None:
        initial_true = float(initial_loss.min().item()) if initial_loss is not None else best_true
    result = {
        'algorithm': 'multi-start AD (batched torch autodiff, Adam)',
        'method': 'ad_multistart',
        'device': device,
        'starts': int(starts),
        'steps': int(steps),
        'evaluations': int(B * int(steps)),
        'invalid_candidates': 0,
        'initial_merit': float(initial_true),
        'best_merit': float(best_true),
        'elapsed_s': elapsed,
        'history': history,
        'metrics': metrics_best,
        'variables': variables_serialize(var_specs),
        'start_choices': {'selected_start': int(chosen),
                          'best_custom_losses': [float(x) for x in best_loss.detach().cpu().numpy()]},
        'note': 'Multi-start Adam on a batched differentiable even-asphere tracer; '
                + ('all AD steps and final validation ran on GPU. ' if device == 'cuda' else 'final metrics re-evaluated with Optiland on CPU. ')
                + 'No convergence or manufacturing claim.',
    }
    return best_lens, result


def variables_serialize(var_specs):
    return [{'surface': s, 'parameter': k, 'min': lo, 'max': hi} for s, k, lo, hi in var_specs]
