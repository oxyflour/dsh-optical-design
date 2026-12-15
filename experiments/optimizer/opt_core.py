"""Standalone 7P evaluator with aimer-independent ray sampling.

Why this exists
---------------
`engine/backends.py` uses Optiland's default *paraxial* ray aimer.  For a stop
that is the curved first refracting surface, that aimer targets the stop vertex
*plane* (z=0), not the actual stop surface.  At large field angles the aimed
rays miss the stop by several percent and some fail to intersect later even
aspheres, producing NaNs.  Optiland 0.6.3's "robust" aimer corrects most of
this but fails to converge for some meridional rim rays.

This module replaces the aimer (only inside this process; engine/ is not
modified) with a direct stop-surface aimer: since the object is at infinity and
the stop is the first refracting surface, the incoming ray direction is fixed
by the field angle, and we place the ray exactly through the requested point
of the stop surface.  This is a physical, numerically stable definition of the
pupil.

Evaluation definitions
----------------------
* trace_valid   : every ray intersection x,y through all surfaces is finite.
* clear_valid   : every traced ray stays inside each surface's clear
                  semi-diameter (radial coordinate).  The engine never enforces
                  semi-diameters during ray tracing; we check them explicitly.
* strict        : trace_valid AND clear_valid for every sampled ray.
* tolerant      : metrics computed on the subset that is trace_valid AND
                  clear_valid; coverage = valid/total is always reported.
* failure_type  : 'none', 'aperture' (finite but outside clear semi-diameter),
                  'trace' (NaN/Inf: missed surface/TIR/asphere domain), or
                  'both'.  NaNs are never replaced by invented values.
"""
from __future__ import annotations

import copy
import json
import math
import pathlib
import sys
import time
import warnings

import numpy as np

# The tool uses warnings to surface non-fatal optical diagnostics; the
# optimizer collects those diagnostics explicitly, so keep stdout clean.
warnings.filterwarnings("ignore")

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

import optiland.backend as be  # noqa: E402

be.set_backend("numpy")

from optiland import optic as optic_module  # noqa: E402
from optiland.distribution import UniformDistribution, HexagonalDistribution  # noqa: E402
from optiland.materials.abbe import AbbeMaterial  # noqa: E402
from optiland.physical_apertures.radial import RadialAperture  # noqa: E402
from optiland.rays.ray_aiming.base import BaseRayAimer  # noqa: E402

from model import validate, geometry, patch, get_parameter, sag as ir_sag  # noqa: E402

TARGET_PATH = ROOT / "examples" / "7p-target.json"
SEED_PATHS = {
    "7p-seed": ROOT / "examples" / "7p-seed.json",
    "us11635587b2-ex1": ROOT / "examples" / "7p-us11635587b2-ex1-seed.json",
    "ep4148478b1-emb2": ROOT / "examples" / "7p-ep4148478b1-emb2-seed.json",
}

# Set True to use the vectorized robust even-asphere intersection fallback
# (robust_intersection.py) for optics built in this process.  The engine's
# default solver is kept available and is always reported separately for
# final candidates.
DEFAULT_ROBUST_ASPHERE = False
ROBUST_SAMPLES = 401


def load_target():
    return json.loads(TARGET_PATH.read_text(encoding="utf8"))


def load_seed(name):
    if name in SEED_PATHS:
        return json.loads(SEED_PATHS[name].read_text(encoding="utf8"))
    return json.loads(pathlib.Path(name).read_text(encoding="utf8"))


def dump_lens(lens, path):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(lens, indent=2, ensure_ascii=False), encoding="utf8")


class StopSurfaceAimer(BaseRayAimer):
    """Aim rays exactly through normalized pupil points on the actual stop surface.

    The pupil is the EPD-diameter disk projected onto the stop surface's local
    transverse plane; the stop radius used for ray aiming is EPD/2, consistent
    with the IR's epd_mm and the engine's EPD aperture.  The stop semi-diameter
    remains a separate clear-aperture check.
    """

    def __init__(self, optic):
        super().__init__(optic)
        self.epd = float(optic.paraxial.EPD())
        self.max_field = float(optic.fields.max_field)

    def aim_rays(self, fields, wavelengths, pupil_coords):  # noqa: ARG002
        Hx, Hy = fields
        Px, Py = pupil_coords
        Hx = np.atleast_1d(np.asarray(Hx, dtype=float))
        Hy = np.atleast_1d(np.asarray(Hy, dtype=float))
        Px = np.atleast_1d(np.asarray(Px, dtype=float))
        Py = np.atleast_1d(np.asarray(Py, dtype=float))
        n = max(len(Hx), len(Hy), len(Px), len(Py))
        if all(len(a) in (1, n) for a in (Hx, Hy, Px, Py)):
            Hx = np.broadcast_to(Hx, (n,)).astype(float)
            Hy = np.broadcast_to(Hy, (n,)).astype(float)
            Px = np.broadcast_to(Px, (n,)).astype(float)
            Py = np.broadcast_to(Py, (n,)).astype(float)
        else:
            raise ValueError("incompatible array sizes in custom aimer")

        # Normalized field -> component angles in degrees (same as AngleField).
        fx = self.max_field * Hx
        fy = self.max_field * Hy
        tx = np.tan(np.radians(fx))
        ty = np.tan(np.radians(fy))
        norm = np.sqrt(tx * tx + ty * ty + 1.0)
        L, M, N = tx / norm, ty / norm, 1.0 / norm

        stop_index = self.optic.surfaces.stop_index
        stop = self.optic.surfaces[stop_index]
        r = self.epd / 2.0
        xs = Px * r
        ys = Py * r
        with np.errstate(all="ignore"):
            zs = np.asarray(stop.geometry.sag(xs, ys), dtype=float)
        try:
            zs_pos = float(np.asarray(self.optic.surfaces.positions)[stop_index])
        except Exception:
            zs_pos = 0.0
        zs = zs + zs_pos

        # Launch far enough upstream that the ray enters through the stop
        # surface's front side.  For an infinite object the origin is arbitrary
        # along the incoming line.
        dist = max(2.0 * self.epd + 1.0, 1.0)
        x0 = xs - L * dist
        y0 = ys - M * dist
        z0 = zs - N * dist
        return x0, y0, z0, L, M, N


def install_stop_aimer(o):
    """Install the stop-surface aimer on an Optiland optic."""
    o.ray_tracer.ray_generator.aimer = StopSurfaceAimer(o)
    # Prevent RayGenerator from replacing our aimer on the next trace.
    o.ray_tracer.ray_generator._current_config = dict(o.ray_tracer.ray_aiming_config)
    return o


def build_optic(lens, wavelengths=(0.588,), fields=(0.0, 0.3, 0.5, 0.7, 1.0),
                stop_aimer=True, robust_asphere=None):
    """Build an Optiland optic from the canonical IR (engine build convention)."""
    validate(lens)
    o = optic_module.Optic()
    o.surfaces.add(index=0, radius=math.inf, thickness=math.inf)
    for i, s in enumerate(lens["surfaces"], 1):
        m = s["material_after"]
        material = "air" if m == "AIR" else AbbeMaterial(m["nd"], m["vd"], model="polynomial")
        o.surfaces.add(
            index=i,
            radius=1 / s["curvature"] if s["curvature"] else math.inf,
            thickness=s["thickness_mm"],
            material=material,
            is_stop=i == lens["stop_surface"],
            surface_type="even_asphere",
            conic=s["conic"],
            coefficients=[0.0] + list(s["asphere"]),
            aperture=RadialAperture(s["semi_diameter_mm"]),
        )
    o.surfaces.add(index=len(lens["surfaces"]) + 1)
    o.set_aperture(aperture_type="EPD", value=lens["epd_mm"])
    o.fields.set_type("angle")
    for f in fields:
        o.fields.add(y=f * lens["fov_deg"] / 2)
    for wl in wavelengths:
        o.wavelengths.add(value=wl, is_primary=(wl == wavelengths[0]))
    if stop_aimer:
        install_stop_aimer(o)
    if robust_asphere is None:
        robust_asphere = DEFAULT_ROBUST_ASPHERE
    if robust_asphere:
        from robust_intersection import install_robust_distance
        install_robust_distance(o, samples=ROBUST_SAMPLES)
    return o


def first_order(lens, o=None):
    if o is None:
        o = build_optic(lens)
    g = geometry(lens)
    return {
        "efl_mm": float(o.paraxial.f2()),
        "f_number": float(o.paraxial.FNO()),
        "ttl_mm": g["ttl_mm"],
        "min_gap_mm": g["min_gap_mm"],
        "geometry_valid": g["valid"],
        "paraxial_focus_offset_mm": float(o.paraxial.F2()),
    }


def _ray_snapshot(o, n_surf):
    """Return x,y arrays shape (n_surf, n_rays) for surfaces 1..n_surf."""
    xs = []
    ys = []
    for s in range(1, n_surf + 1):
        try:
            xs.append(np.asarray(o.surfaces.x[s], dtype=float))
            ys.append(np.asarray(o.surfaces.y[s], dtype=float))
        except Exception:
            xs.append(np.full(1, np.nan))
            ys.append(np.full(1, np.nan))
    return np.stack(xs), np.stack(ys)


def trace_field(o, field, distribution, wavelength=0.588, lens=None):
    """Trace one field with an explicit distribution and return validity masks.

    Returns counts and indices; never raises for optical NaN (except aimer
    setup errors, which are reported separately by the caller).
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            o.trace(0.0, float(field), float(wavelength), None, distribution)
        except Exception as exc:  # Optiland can raise for failed initial guesses
            return {"error": f"{type(exc).__name__}: {exc}", "n_rays": None}
    n_lens = len(lens["surfaces"])
    n_surf = n_lens + 1  # refracting surfaces plus image surface
    xs, ys = _ray_snapshot(o, n_surf)
    finite = np.isfinite(xs) & np.isfinite(ys)
    trace_valid = finite.all(axis=0)
    fail_counts = (~finite).sum(axis=1)
    first_fail = int(np.flatnonzero(fail_counts > 0)[0] + 1) if (fail_counts > 0).any() else None
    semi = np.array(
        [lens["surfaces"][i]["semi_diameter_mm"] for i in range(n_lens)] + [math.inf]
    )[:, None]
    # RadialAperture.clip() only sets intensity to zero; it does not stop the
    # ray.  Track live (intensity>0) rays separately from finite (no-NaN) rays.
    try:
        intensity = np.asarray(o.surfaces.intensity[-1, :], dtype=float)
        live = np.isfinite(intensity) & (intensity > 0)
    except Exception:
        intensity = np.full(xs.shape[1], np.nan)
        live = np.zeros(xs.shape[1], dtype=bool)
    radial = np.sqrt(np.where(finite, xs * xs + ys * ys, np.nan))
    with np.errstate(invalid="ignore"):
        rel_excess = np.where(finite, radial / semi - 1.0, np.nan)
    # A NaN ray fails trace validity.  Aperture validity is judged on the
    # finite intersections only; trace failure and aperture violation are
    # tracked separately so that "both" is meaningful.
    finite_clear = np.where(finite, radial <= semi, True)
    clear_valid = finite_clear.all(axis=0)
    valid = trace_valid & clear_valid & live
    aperture_fail = trace_valid & ~clear_valid
    intensity_fail = trace_valid & clear_valid & ~live
    trace_fail = ~trace_valid
    aperture_bad = aperture_fail | intensity_fail
    if trace_fail.any() and aperture_bad.any():
        failure = "both"
    elif trace_fail.any():
        failure = "trace"
    elif aperture_bad.any():
        failure = "aperture"
    else:
        failure = "none"
    return {
        "field": float(field),
        "n_rays": int(xs.shape[1]),
        "n_trace_valid": int(trace_valid.sum()),
        "n_clear_valid": int(clear_valid.sum()),
        "n_valid": int(valid.sum()),
        "coverage": float(valid.mean()) if xs.shape[1] else 0.0,
        "coverage_trace": float(trace_valid.mean()) if xs.shape[1] else 0.0,
        "coverage_clear": float(clear_valid.mean()) if xs.shape[1] else 0.0,
        "coverage_live": float(live.mean()) if xs.shape[1] else 0.0,
        "n_live": int(live.sum()),
        "n_intensity_fail": int(intensity_fail.sum()),
        "n_trace_fail": int(trace_fail.sum()),
        "first_trace_fail_surface": first_fail,
        "trace_fail_counts_by_surface": [int(v) for v in fail_counts],
        "n_aperture_fail": int(aperture_fail.sum()),
        "failure": failure,
        "intensity": intensity,
        "max_relative_excess": float(np.nanmax(rel_excess)) if np.isfinite(rel_excess).any() else None,
        "min_relative_excess": float(np.nanmin(rel_excess)) if np.isfinite(rel_excess).any() else None,
        "x": xs,
        "y": ys,
        "valid": valid,
        "trace_valid": trace_valid,
        "clear_valid": clear_valid,
        "live": live,
    }


def _distribution(kind, num_rays):
    if kind == "hexapolar":
        d = HexagonalDistribution()
        d.generate_points(int(num_rays))
        return d
    if kind == "uniform":
        d = UniformDistribution()
        d.generate_points(int(num_rays))
        return d
    raise ValueError(kind)


def _failure_label(tr):
    return tr.get("failure", "none")


def spot_metrics(o, lens, fields=(0.0, 0.3, 0.5, 0.7, 0.8, 1.0), num_rings=5, wavelength=0.588):
    """Per-field spot metrics.

    rms_um is computed from *live* rays only: trace-valid, inside every clear
    semi-diameter, and final intensity > 0.  rms_um_finite_all is the value the
    engine's RayOperand would see with nan_policy='omit' (all finite rays,
    including rays whose intensity was zeroed by an aperture).  The latter is
    reported for comparison and is never used to claim an improvement.
    """
    out = []
    for f in fields:
        dist = _distribution("hexapolar", num_rings)
        tr = trace_field(o, f, dist, wavelength, lens)
        if "error" in tr:
            out.append({"field": f, "error": tr["error"], "strict": False,
                        "rms_um": None, "coverage": 0.0})
            continue
        x = tr["x"][-1, :]
        y = tr["y"][-1, :]
        valid = tr["valid"] & np.isfinite(x) & np.isfinite(y)
        finite_all = tr["trace_valid"] & np.isfinite(x) & np.isfinite(y)

        def _rms(mask):
            n = int(mask.sum())
            if n < 1:
                return None
            cx, cy = x[mask].mean(), y[mask].mean()
            return 1000.0 * math.sqrt(float(np.mean((x[mask] - cx) ** 2 + (y[mask] - cy) ** 2)))

        rms_um = _rms(valid)
        rms_um_finite_all = _rms(finite_all)
        strict = bool(tr["n_valid"] == tr["n_rays"] and tr["n_trace_valid"] == tr["n_rays"]
                      and tr["n_clear_valid"] == tr["n_rays"] and tr["n_live"] == tr["n_rays"])
        out.append({
            "field": f,
            "rms_um": rms_um,
            "rms_um_finite_all": rms_um_finite_all,
            "n_rays": tr["n_rays"],
            "n_valid": tr["n_valid"],
            "n_live": tr["n_live"],
            "coverage": tr["coverage"],
            "coverage_trace": tr["coverage_trace"],
            "coverage_clear": tr["coverage_clear"],
            "coverage_live": tr["coverage_live"],
            "max_relative_excess": tr["max_relative_excess"],
            "strict": strict,
            "strict_no_nan": bool(tr["n_trace_valid"] == tr["n_rays"]),
            "clear_aperture_all": bool(tr["n_clear_valid"] == tr["n_rays"]),
            "live_all": bool(tr["n_live"] == tr["n_rays"]),
            "failure": _failure_label(tr),
        })
    return out


def _mtf_engine_like(o, lens, field, freq, grid, wavelength=0.588):
    """One SampledMTF row, mirroring engine/backends.py but with our aimer."""
    from optiland.mtf import SampledMTF
    mtf = SampledMTF(o, field=(0.0, float(field)), wavelength="primary",
                     num_rays=int(grid), distribution="uniform")
    vals = mtf.calculate_mtf([(float(freq), 0.0), (0.0, float(freq))])
    return float(vals[0]), float(vals[1])


def _mtf_masked(o, field, freq, distribution, valid_mask, trace_valid_mask, wavelength=0.588):
    """Sampled-MTF equivalent with invalid/vignetted samples removed from the fit.

    The engine's SampledMTF fits the Zernike wavefront to the full grid even
    when some rays failed (those samples have OPD=0 and intensity=0).  Here we
    fit the wavefront only on live samples (trace-valid, inside every clear
    semi-diameter, final intensity > 0), then integrate the OTF over that same
    masked pupil.  With all samples live this reproduces the engine's
    convention; with vignetting it is an explicitly labelled tolerant metric,
    never a strict pass.  Separate OPD RMS values are returned for live samples
    and for the wider no-NaN sample set (which may include aperture-clipped
    rays with intensity 0); these are never conflated.
    """
    from optiland.wavefront import Wavefront
    from optiland.zernike import ZernikeFit

    wl = float(wavelength)
    f = float(field)
    wf = Wavefront(o, fields=[(0.0, f)], wavelengths=[wl], num_rays=None,
                   distribution=distribution, strategy="chief_ray")
    data = wf.get_data((0.0, f), wl)
    x_norm = np.asarray(wf.distribution.x, dtype=float)
    y_norm = np.asarray(wf.distribution.y, dtype=float)
    opd = np.asarray(data.opd, dtype=float)
    inten = np.asarray(data.intensity, dtype=float)
    mask = (np.asarray(valid_mask, dtype=bool) & np.isfinite(opd) &
            np.isfinite(inten) & (inten > 0))
    no_nan = (np.asarray(trace_valid_mask, dtype=bool) & np.isfinite(opd) &
              np.isfinite(inten))

    def _rms(m):
        vals = opd[m]
        return float(np.sqrt(np.mean((vals - vals.mean()) ** 2))) if vals.size else None

    stats = {
        "n_live_samples": int(mask.sum()),
        "n_trace_valid_samples": int(no_nan.sum()),
        "opd_rms_waves_live": _rms(mask),
        "opd_rms_waves_no_nan": _rms(no_nan),
        "opd_pv_waves_live": float(np.ptp(opd[mask])) if mask.any() else None,
        "opd_convention": "OPD RMS in waves, piston (mean) removed, tilt retained; live=valid+intensity>0; no_nan=all trace-valid samples",
    }
    result = {"sagittal": None, "tangential": None, "n_masked_samples": int(mask.sum()),
              **stats}
    if mask.sum() < 37:
        result["error"] = f"only {int(mask.sum())} live MTF pupil samples (need >= 37)"
        return result
    fit = ZernikeFit(x_norm[mask], y_norm[mask], opd[mask], "fringe", 37)
    inten_m = np.where(mask, inten, 0.0)
    opd_m = np.where(mask, opd, 0.0)
    P1 = np.sqrt(inten_m) * np.exp(1j * 2 * np.pi * opd_m)
    otf_at_zero = float(np.sum(inten_m))
    if otf_at_zero <= 0:
        result["error"] = "zero live pupil intensity"
        return result
    xpd = float(o.paraxial.XPD())
    xpl = -float(o.paraxial.XPL())
    wl_mm = wl * 1e-3
    out = []
    for fx, fy in ((float(freq), 0.0), (0.0, float(freq))):
        if xpd == 0.0:
            out.append(1.0 if (fx == 0.0 and fy == 0.0) else 0.0)
            continue
        dx = xpl * wl_mm * fx / (xpd / 2.0)
        dy = xpl * wl_mm * fy / (xpd / 2.0)
        ex = x_norm - dx
        ey = y_norm - dy
        r = np.sqrt(ex * ex + ey * ey)
        phi = np.arctan2(ey, ex)
        opd_shift = np.asarray(fit.zernike.poly(r, phi), dtype=float)
        P2c = np.sqrt(inten_m) * np.exp(-1j * 2 * np.pi * opd_shift)
        P2c = np.where(r > 1.0, 0.0 + 0.0j, P2c)
        otf = np.sum(P1 * P2c) / otf_at_zero
        out.append(float(abs(otf)))
    result["sagittal"], result["tangential"] = out[0], out[1]
    return result


def mtf_metrics(o, lens, fields=(0.0, 0.3, 0.5, 0.8), grid=32, freq=125.0, wavelength=0.588,
                engine_like=False):
    """MTF at Ny/4 with strict and tolerant validity bookkeeping.

    Validity is checked on the same uniform pupil grid that SampledMTF uses.
    Strict requires every one of those rays to be trace-valid, inside every
    clear semi-diameter and live (intensity > 0).  Tolerant fits the wavefront
    and integrates the OTF only over live samples; coverage is reported and is
    NOT interpreted as an MTF pass.
    """
    out = []
    for f in fields:
        dist = _distribution("uniform", grid)
        tr = trace_field(o, f, dist, wavelength, lens)
        if "error" in tr:
            out.append({"field": f, "error": tr["error"], "sagittal": None, "tangential": None,
                        "strict": False, "coverage": 0.0})
            continue
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                mres = _mtf_masked(o, f, freq, dist, tr["valid"], tr["trace_valid"], wavelength)
                if engine_like:
                    s_eng, t_eng = _mtf_engine_like(o, lens, f, freq, grid, wavelength)
                else:
                    s_eng, t_eng = None, None
        except Exception as exc:
            out.append({"field": f, "error": f"{type(exc).__name__}: {exc}", "sagittal": None,
                        "tangential": None, "strict": False, "coverage": tr["coverage"],
                        "n_rays": tr["n_rays"], "n_valid": tr["n_valid"]})
            continue
        s = mres.get("sagittal")
        t = mres.get("tangential")
        n_masked = mres.get("n_masked_samples")
        strict = bool(tr["n_valid"] == tr["n_rays"] and tr["n_trace_valid"] == tr["n_rays"]
                      and tr["n_clear_valid"] == tr["n_rays"] and tr["n_live"] == tr["n_rays"]
                      and s is not None and t is not None and math.isfinite(s) and math.isfinite(t))
        entry = {
            "field": f, "frequency_lp_mm": freq,
            "sagittal": s, "tangential": t, "n_masked_samples": n_masked,
            "sagittal_engine_like": s_eng, "tangential_engine_like": t_eng,
            "mtf_convention": ("SampledMTF-equivalent; Zernike fit and OTF integral use only "
                               "trace-valid samples inside clear semi-diameters; strict requires 100% coverage"),
            "sagittal_ok": bool(s is not None and math.isfinite(s) and 0 <= s <= 1.00001),
            "tangential_ok": bool(t is not None and math.isfinite(t) and 0 <= t <= 1.00001),
            "n_rays": tr["n_rays"],
            "n_valid": tr["n_valid"],
            "n_live": tr["n_live"],
            "coverage": tr["coverage"],
            "coverage_trace": tr["coverage_trace"],
            "coverage_clear": tr["coverage_clear"],
            "coverage_live": tr["coverage_live"],
            "strict": strict,
            "strict_no_nan": bool(tr["n_trace_valid"] == tr["n_rays"]),
            "clear_aperture_all": bool(tr["n_clear_valid"] == tr["n_rays"]),
            "live_all": bool(tr["n_live"] == tr["n_rays"]),
            "failure": _failure_label(tr),
            **{k: mres.get(k) for k in ("opd_rms_waves_live", "opd_rms_waves_no_nan",
                                        "opd_pv_waves_live", "opd_convention")},
        }
        if "error" in mres:
            entry["mtf_error"] = mres["error"]
        out.append(entry)
    return out


def image_height_real(o, lens, wheel=0.588):
    """Real chief-ray image height at full field (H=1) via our aimer."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            o.trace_generic(0.0, 1.0, 0.0, 0.0, wheel)
        n_img = len(lens["surfaces"]) + 1
        y = float(np.asarray(o.surfaces.y[n_img, 0]))
        return {"image_height_real_mm": abs(y) if math.isfinite(y) else None,
                "chief_ray_valid": bool(math.isfinite(y))}
    except Exception as exc:
        return {"image_height_real_mm": None, "chief_ray_valid": False,
                "error": f"{type(exc).__name__}: {exc}"}


def evaluate(lens, with_mtf=False, mtf_grid=32, mtf_fields=(0.0, 0.3, 0.5, 0.8),
             spot_fields=(0.0, 0.3, 0.5, 0.7, 0.8, 1.0), spot_rings=5, wavelength=0.588,
             include_arrays=False):
    """Full evaluation of an IR against the fixed target."""
    t0 = time.perf_counter()
    try:
        validate(lens)
        g = geometry(lens)
        o = build_optic(lens, wavelengths=(wavelength,), fields=(0.0, 0.3, 0.5, 0.7, 1.0))
        fo = first_order(lens, o)
        ih = image_height_real(o, lens, wavelength)
        spot = spot_metrics(o, lens, spot_fields, spot_rings, wavelength)
        mtf = mtf_metrics(o, lens, mtf_fields, mtf_grid, 125.0, wavelength) if with_mtf else []
        error = None
    except Exception as exc:  # hard validation/build failure
        fo, ih, spot, mtf = {}, {}, [], []
        error = f"{type(exc).__name__}: {exc}"
    return {
        "error": error,
        "first_order": fo,
        "image_height": ih,
        "spot": spot,
        "mtf": mtf,
        "elapsed_s": time.perf_counter() - t0,
    }
