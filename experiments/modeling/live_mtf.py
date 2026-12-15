"""Valid-pupil (vignetting-aware) MTF for 7P candidates.

Solver / aimer options:
  * default: engine build + engine robust aimer + standard EvenAsphere solver;
  * robust_intersection=True: installs the optimizer's vectorized even-asphere
    fallback on the in-memory optic;
  * stop_aimer=True: uses the optimizer's stop-surface aimer builder, per
    wavelength.  `robust_intersection=True, stop_aimer=True` reproduces the
    optimizer's "robust_stop" evaluations.

Method:
  1. Sample a uniform square grid inside the normalized pupil (default 32x32,
     masked to the unit disk), exactly like Optiland's UniformDistribution.
  2. Trace the grid at a field/wavelength with the candidate's actual apertures.
     trace-valid means the ray state is finite across surfaces; live means
     trace-valid AND image-plane intensity > 0.  pupil_fill = live / in-disk.
  3. Build a Wavefront with chief_ray (fixed image-plane reference) when it is
     available; centroid/best_fit are fallbacks that re-reference/re-focus and
     are NOT target-comparable.  Dead samples are excluded.
  4. Fit a Zernike basis to the live OPD samples with weights = intensity
     (weighted least squares).  Fitted phase is used at shifted pupil
     coordinates; measured OPD is used at unshifted samples.
  5. Compute the OTF as the sampled autocorrelation of the live-pupil function:
        OTF(f) = sum_live P1(x,y) * conj(P2(x-dx,y-dy)) / sum_live |P1|^2
     The base passband is the exact unit circle; when vignetted, a thresholded
     interpolation of the measured live mask is applied at the shifted arm.
     Frequency shift follows Optiland's SampledMTF convention:
     delta_norm = xpl * lambda * f / (xpd/2).
  6. Report MTF at 125 lp/mm, pupil_fill, NA_eff = NA_nom*sqrt(pupil_fill),
     trace-valid, fit residual/condition, and the full-NA caveat.

This is an **effective-pupil MTF**: the live pupil is vignetted.  It is NOT the
full-NA MTF of the unvignetted design and must not be compared one-to-one with
the full-NA target without reporting pupil_fill / NA_eff.  centroid/best_fit
are diagnostic only.  Standard EvenAsphere base-conic Newton can produce false
NaNs at high field; use robust_intersection/stop_aimer for high-field scoring.
"""
from __future__ import annotations

import json
import math
import pathlib
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parents[2]
OPTIMIZER_DIR = ROOT / "experiments" / "optimizer"
sys.path.insert(0, str(ROOT / "engine"))

from backends import OptilandBackend  # noqa: E402
from optiland.distribution import UniformDistribution  # noqa: E402
from optiland.wavefront import Wavefront  # noqa: E402
from optiland.zernike import ZernikeFringe  # noqa: E402

DEFAULT_SETTINGS = {
    "device": "cpu",
    "pixel_pitch_um": 1.0,
    "wavelength_um": 0.5876,
    "pupil_grid": 32,
    "curve": False,
}


def install_robust_intersection(optic, samples=401):
    """Install the predictor's vectorized robust even-asphere fallback.

    The implementation is the optimizer-local copy at
    experiments/optimizer/robust_intersection.py, imported read-only.  The
    fallback only replaces geometry.distance on the in-memory optic; it does
    not modify engine/ or the Optiland installation.
    """
    if str(OPTIMIZER_DIR) not in sys.path:
        sys.path.insert(0, str(OPTIMIZER_DIR))
    from robust_intersection import install_robust_distance
    return install_robust_distance(optic, samples=samples)


def build_optic(lens, settings=None, *, robust_intersection=False, stop_aimer=False):
    """Build an optic either with the engine adapter or the optimizer builder.

    Parameters
    ----------
    robust_intersection : bool
        Install the vectorized even-asphere fallback on the in-memory optic.
    stop_aimer : bool
        Use the optimizer's StopSurfaceAimer builder (the same builder used by
        experiments/optimizer/eval_live_mtf.py).  When False, use the engine
        adapter and the engine's own aimers.
    """
    settings = dict(DEFAULT_SETTINGS if settings is None else settings)
    if stop_aimer:
        if str(OPTIMIZER_DIR) not in sys.path:
            sys.path.insert(0, str(OPTIMIZER_DIR))
        import opt_core as C
        wl = float(settings.get("wavelength_um", 0.588))
        return C.build_optic(
            lens,
            wavelengths=(wl,),
            fields=(0.0, 0.3, 0.5, 0.7, 1.0),
            stop_aimer=True,
            robust_asphere=bool(robust_intersection),
        )
    optic = OptilandBackend().build(lens, settings)
    if robust_intersection:
        install_robust_intersection(optic)
    return optic


def _zernike_fit(x, y, opd, weights, num_terms):
    r = np.sqrt(x * x + y * y)
    phi = np.arctan2(y, x)
    basis = ZernikeFringe(np.ones(num_terms))
    A = np.column_stack([np.asarray(t) for t in basis.terms(r, phi)])
    w = np.asarray(weights, dtype=float)
    w = np.maximum(w, 0.0)
    if not np.any(w > 0):
        raise ValueError("all live weights are zero")
    sw = np.sqrt(w / w.max())
    coeffs, *_ = np.linalg.lstsq(A * sw[:, None], np.asarray(opd) * sw, rcond=None)
    fit = ZernikeFringe(coeffs)
    return fit, coeffs, A, sw


def _bilinear_grid(grid, xs, ys):
    """Bilinear sample of an N x N grid defined over [-1,1] x [-1,1]."""
    N = grid.shape[0]
    h = 2.0 / (N - 1)
    fx = np.clip((xs + 1.0) / h, 0.0, N - 1.0)
    fy = np.clip((ys + 1.0) / h, 0.0, N - 1.0)
    x0 = np.floor(fx).astype(int)
    y0 = np.floor(fy).astype(int)
    x1 = np.minimum(x0 + 1, N - 1)
    y1 = np.minimum(y0 + 1, N - 1)
    wx = fx - x0
    wy = fy - y0
    v00 = grid[y0, x0]
    v10 = grid[y0, x1]
    v01 = grid[y1, x0]
    v11 = grid[y1, x1]
    val = (
        v00 * (1 - wx) * (1 - wy)
        + v10 * wx * (1 - wy)
        + v01 * (1 - wx) * wy
        + v11 * wx * wy
    )
    val = np.where((np.abs(xs) <= 1.0) & (np.abs(ys) <= 1.0), val, 0.0)
    return val


def live_mtf_field(optic, field=0.0, wavelength_um=0.588, frequency_lp_mm=125.0,
                   num_rays=32, strategy="centroid", zernike_terms=37,
                   adaptive_terms=True):
    """Compute a live-pupil MTF row for one field/wavelength.

    Returns a dict.  Raises / records an error for fields with no live rays.
    """
    dist = UniformDistribution()
    dist.generate_points(num_rays)
    x = np.asarray(dist.x, dtype=float).ravel()
    y = np.asarray(dist.y, dtype=float).ravel()
    N = int(num_rays)
    # reconstruct order: UniformDistribution = meshgrid(linspace) masked to disk
    gx = np.linspace(-1.0, 1.0, N)
    X, Y = np.meshgrid(gx, gx)
    inside = (X * X + Y * Y) <= 1.0
    if x.size != int(inside.sum()):
        raise RuntimeError("distribution/grid reconstruction mismatch")
    if not (np.allclose(x, X[inside].ravel()) and np.allclose(y, Y[inside].ravel())):
        raise RuntimeError("distribution order does not match grid reconstruction")

    wf = Wavefront(
        optic,
        fields=[(0.0, float(field))],
        wavelengths=[float(wavelength_um)],
        num_rays=num_rays,
        distribution=dist,
        strategy=strategy,
    )
    data = wf.get_data((0.0, float(field)), float(wavelength_um))
    opd = np.asarray(data.opd, dtype=float).ravel()
    inten = np.asarray(data.intensity, dtype=float).ravel()
    pupil_x = np.asarray(data.pupil_x, dtype=float).ravel()
    pupil_y = np.asarray(data.pupil_y, dtype=float).ravel()
    if opd.shape != x.shape:
        raise RuntimeError("wavefront data shape mismatch")
    live = (
        np.isfinite(opd)
        & np.isfinite(inten)
        & (inten > 0)
        & np.isfinite(pupil_x)
        & np.isfinite(pupil_y)
    )
    n_total = int(x.size)
    n_live = int(live.sum())
    fill = float(n_live / n_total) if n_total else 0.0
    row = {
        "field": float(field),
        "wavelength_um": float(wavelength_um),
        "strategy": strategy,
        "num_rays": N,
        "total_samples": n_total,
        "live_samples": n_live,
        "pupil_fill": fill,
    }
    if n_live == 0:
        row["error"] = "no live rays (all samples clipped/NaN)"
        return row

    # Adaptive Zernike order: keep enough live samples per term and avoid an
    # ill-conditioned fit on a tiny crescent.  The order actually used is
    # reported; do not assume it is always 37.
    terms = int(zernike_terms)
    if adaptive_terms:
        while terms > 9 and (n_live < 2 * terms or terms > 37):
            terms -= 4
        # also avoid extreme conditioning; try reducing if needed
    try:
        fit, coeffs, A, sw = _zernike_fit(
            x[live], y[live], opd[live], inten[live], terms
        )
        rank = int(np.linalg.matrix_rank(A * sw[:, None]))
        cond = float(np.linalg.cond(A * sw[:, None]))
        resid = np.asarray(A @ coeffs - opd[live], dtype=float)
        w = np.maximum(inten[live], 0.0)
        w = w / w.sum() if w.sum() > 0 else np.ones_like(w) / len(w)
        row["zernike_terms"] = terms
        row["zernike_rank"] = rank
        row["zernike_condition"] = cond
        row["fit_residual_rms_waves"] = float(np.sqrt(np.sum(w * resid * resid)))
        row["fit_residual_max_waves"] = float(np.max(np.abs(resid)))
    except Exception as exc:  # noqa: BLE001
        row["error"] = f"Zernike fit failed: {type(exc).__name__}: {exc}"
        return row

    # amplitude grid for the live pupil: zero for dead/clipped samples.
    amp = np.zeros(n_total, dtype=float)
    amp[live] = np.sqrt(np.maximum(inten[live], 0.0))
    amp_grid = np.zeros((N, N), dtype=float)
    amp_grid[inside] = amp
    live_grid = np.zeros((N, N), dtype=float)
    live_grid[inside] = live.astype(float)
    # measured phase at the live samples
    k = 2.0 * math.pi
    amp1 = amp[live]
    phase1 = np.exp(1j * k * opd[live])
    P1 = amp1 * phase1
    denom = float(np.sum(amp1 * amp1))
    if denom <= 0:
        row["error"] = "zero live amplitude"
        return row

    # Optiland/SampledMTF frequency-to-pupil-shift mapping
    wl_mm = float(wavelength_um) * 1e-3
    xpd = float(np.asarray(optic.paraxial.XPD()).item())
    xpl = float(-np.asarray(optic.paraxial.XPL()).item())
    if xpd == 0 or not np.isfinite(xpd) or not np.isfinite(xpl):
        row["error"] = "non-finite exit-pupil parameters"
        return row
    delta_unit = xpl * wl_mm * float(frequency_lp_mm) / (xpd / 2.0)

    xl = x[live]
    yl = y[live]

    def _otf(dx, dy, zero_phase=False):
        xs = xl - dx
        ys = yl - dy
        r2 = xs * xs + ys * ys
        # The base passband is the exact unit circle.  If the live pupil is
        # vignetted, additionally apply a hard (thresholded) interpolation of
        # the measured live mask.  Keeping the base circle exact avoids the
        # soft-edge bias of bilinear interpolation on an unvignetted pupil
        # (this reproduces the engine's hard unit-circle MTF on axis).
        amp2 = (r2 <= 1.0).astype(float)
        if n_live < n_total:
            vignette = _bilinear_grid(live_grid, xs, ys) >= 0.5
            amp2 = amp2 * vignette
        valid = (amp2 > 0) & (r2 <= 1.0)
        if not np.any(valid):
            return 0.0
        amp2v = amp2[valid]
        if zero_phase:
            p1v = amp1[valid].astype(complex)
            P2c = amp2v.astype(complex)
        else:
            rr = np.sqrt(r2[valid])
            pp = np.arctan2(ys[valid], xs[valid])
            opd2 = np.asarray(fit.poly(rr, pp), dtype=float)
            P2c = amp2v * np.exp(-1j * k * opd2)
            p1v = P1[valid]
        val = np.sum(p1v * P2c) / denom
        return float(np.abs(val))

    # (fx, fy) = (f,0) is sagittal, (0,f) is tangential in the engine convention
    row["mtf_live_sagittal"] = _otf(delta_unit, 0.0)
    row["mtf_live_tangential"] = _otf(0.0, delta_unit)
    # diffraction-only live-pupil MTF (same live mask, zero OPD), to separate
    # reduced-NA diffraction from aberration.
    row["mtf_live_diffraction_sagittal"] = _otf(delta_unit, 0.0, zero_phase=True)
    row["mtf_live_diffraction_tangential"] = _otf(0.0, delta_unit, zero_phase=True)
    row["mtf_live_over_diffraction_sagittal"] = (
        row["mtf_live_sagittal"] / row["mtf_live_diffraction_sagittal"]
        if row["mtf_live_diffraction_sagittal"] > 0 else None
    )
    row["mtf_live_over_diffraction_tangential"] = (
        row["mtf_live_tangential"] / row["mtf_live_diffraction_tangential"]
        if row["mtf_live_diffraction_tangential"] > 0 else None
    )

    # effective NA by area fraction (definition reported in the report).
    na_nom = 0.5 / float(np.asarray(optic.paraxial.FNO()).item())
    row["na_nominal"] = na_nom
    row["na_effective"] = na_nom * math.sqrt(fill) if fill > 0 else 0.0
    wl_um = float(wavelength_um)
    row["cutoff_effective_lp_mm"] = (
        2.0 * row["na_effective"] / (wl_um * 1e-3) if wl_um > 0 else None
    )
    row["xpd_mm"] = xpd
    row["xpl_mm"] = xpl
    row["shift_norm_at_frequency"] = delta_unit
    return row


def trace_valid_fraction(optic, field=0.0, wavelength_um=0.588, num_rays=32):
    """Fraction of a uniform pupil grid that traces finitely to the image.

    This is deliberately separate from the live mask: a ray can be trace-valid
    (no NaN intersection) but clipped by an aperture (intensity=0).  Keeping
    both numbers exposes false-NaN solver failures vs real vignetting.
    """
    dist = UniformDistribution()
    dist.generate_points(int(num_rays))
    try:
        optic.trace(0.0, float(field), float(wavelength_um), None, dist)
    except Exception as exc:  # noqa: BLE001
        return {"trace_valid_error": f"{type(exc).__name__}: {exc}"}
    n = int(np.asarray(optic.surfaces.x[-1]).size)
    finite = np.ones(n, dtype=bool)
    for i in range(len(optic.surfaces)):
        xi = np.asarray(optic.surfaces.x[i], dtype=float).ravel()
        yi = np.asarray(optic.surfaces.y[i], dtype=float).ravel()
        if xi.size != n or yi.size != n:
            return {"trace_valid_error": "surface snapshot size mismatch"}
        finite &= np.isfinite(xi) & np.isfinite(yi)
    return {
        "trace_valid_fraction": float(finite.mean()),
        "n_trace_valid": int(finite.sum()),
        "n_trace": int(n),
    }


def evaluate_candidate(path, fields=(0.0, 0.3, 0.5, 0.7, 0.8),
                       wavelengths=(0.55, 0.588),
                       strategies=("chief_ray", "centroid", "best_fit"),
                       num_rays=32, frequency_lp_mm=125.0,
                       robust_intersection=False, stop_aimer=False,
                       with_trace_valid=False):
    """Evaluate a candidate IR at several fields/wavelengths/strategies.

    robust_intersection installs the vectorized even-asphere fallback;
    stop_aimer uses the optimizer's stop-surface aimer builder (per wavelength).
    Both standard- and robust-solver results should be labelled explicitly.
    """
    lens = json.loads(pathlib.Path(path).read_text(encoding="utf8"))
    if stop_aimer:
        optics = {
            float(wl): build_optic(
                lens,
                {**DEFAULT_SETTINGS, "wavelength_um": float(wl)},
                robust_intersection=robust_intersection,
                stop_aimer=True,
            )
            for wl in wavelengths
        }
    else:
        optic = build_optic(lens, robust_intersection=robust_intersection)
        optic.ray_tracer.set_aiming("robust")
        optics = {float(wl): optic for wl in wavelengths}
    out = {
        "file": str(pathlib.Path(path).resolve()),
        "name": lens.get("name"),
        "stop_surface": lens.get("stop_surface"),
        "epd_mm": lens.get("epd_mm"),
        "field": "normalized",
        "frequency_lp_mm": frequency_lp_mm,
        "d_line_um": 0.588,
        "robust_intersection": bool(robust_intersection),
        "stop_aimer": bool(stop_aimer),
        "note": (
            "Effective-pupil/live-pupil MTF, not a full-NA MTF. The live mask is "
            "the image-plane intensity>0 mask at a 32x32 uniform pupil grid; the "
            "Zernike fit is intensity-weighted. chief_ray keeps the fixed image "
            "plane; centroid/best-fit are fallbacks that can re-reference/re-focus. "
            "Compare with pupil_fill and NA_eff, not directly with the full-NA target."
        ),
        "rows": [],
    }
    for strat in strategies:
        for wl in wavelengths:
            optic = optics[float(wl)]
            for f in fields:
                try:
                    row = live_mtf_field(
                        optic, field=f, wavelength_um=wl,
                        frequency_lp_mm=frequency_lp_mm, num_rays=num_rays,
                        strategy=strat,
                    )
                except Exception as exc:  # noqa: BLE001
                    row = {
                        "field": float(f), "wavelength_um": float(wl),
                        "strategy": strat, "error": f"{type(exc).__name__}: {exc}",
                    }
                if with_trace_valid:
                    tv = trace_valid_fraction(optic, field=f, wavelength_um=wl,
                                              num_rays=num_rays)
                    row.update(tv)
                out["rows"].append(row)
    return out


CANDIDATES = [
    ("ep_emb2_anchor", ROOT / "experiments/ep-patent/candidates/ep4148478b1-emb2-anchor.json",
     ("chief_ray", "centroid", "best_fit")),
    ("ep_emb5_anchor", ROOT / "experiments/ep-patent/candidates/ep4148478b1-emb5-anchor.json",
     ("chief_ray", "centroid", "best_fit")),
    ("us_ex3_field08", ROOT / "experiments/us-patent/candidates/us11635587-ex3-field08-seed.json",
     ("chief_ray", "centroid", "best_fit")),
    ("us_ex3_field08_bfpolish", ROOT / "experiments/us-patent/candidates/ex3-field08-bfpolish.json",
     ("chief_ray", "centroid", "best_fit")),
    ("web_latest", ROOT / "experiments/web-seeds/candidates/cn114721126a-emb2-adapted.json",
     ("chief_ray", "centroid", "best_fit")),
    # optional validation candidates (latest optimized EP); chief-ray only
    ("ep_emb2_opt2", ROOT / "experiments/ep-patent/candidates/ep4148478b1-emb2-opt2.json",
     ("chief_ray",)),
    ("ep_emb5_opt2", ROOT / "experiments/ep-patent/candidates/ep4148478b1-emb5-opt2.json",
     ("chief_ray",)),
]


def main():
    results = []
    for label, path, strategies in CANDIDATES:
        if not path.exists():
            print("MISSING", label, path)
            continue
        print("evaluating", label, path)
        res = evaluate_candidate(path, strategies=strategies)
        res["label"] = label
        results.append(res)
    out_path = ROOT / "experiments/modeling/live_mtf_results.json"
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf8")
    print("wrote", out_path)
    # compact print of the primary centroid rows
    for res in results:
        print("\n", res["label"], res["name"])
        for row in res["rows"]:
            if row.get("strategy") != "centroid":
                continue
            if "error" in row and not row.get("pupil_fill", 0) > 0:
                print(f"  wl={row.get('wavelength_um')} f={row.get('field')}: {row['error']}")
                continue
            if "error" in row:
                print(f"  wl={row.get('wavelength_um')} f={row.get('field')}: {row['error']} "
                      f"(fill={row.get('pupil_fill')}, live={row.get('live_samples')})")
                continue
            print(f"  wl={row['wavelength_um']:.3f} f={row['field']:.2f}: "
                  f"fill={row['pupil_fill']:.3f} NAeff={row['na_effective']:.3f} "
                  f"live={row['live_samples']}/{row['total_samples']} "
                  f"S/T={row['mtf_live_sagittal']:.3f}/{row['mtf_live_tangential']:.3f} "
                  f"diffS/T={row['mtf_live_diffraction_sagittal']:.3f}/{row['mtf_live_diffraction_tangential']:.3f} "
                  f"cond={row['zernike_condition']:.1e} resid={row['fit_residual_rms_waves']:.3f}")


if __name__ == "__main__":
    main()
