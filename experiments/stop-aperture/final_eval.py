"""Final evaluation of the geometry-valid maximized-aperture opt2 candidate.

Saves the candidate IR (14 surfaces, stop on L1) and measures:
  * axis SampledMTF at 550/555/588 nm (engine convention and with/without
    robust-intersection fallback; on-axis should be identical);
  * live-pupil MTF (live_mtf.py centroid) at 0.3/0.5/0.8, 550/588 nm;
  * live pupil fill / effective NA (uniform 32x32 grid).
"""
from __future__ import annotations

import copy
import json
import pathlib
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "experiments" / "modeling"))
sys.path.insert(0, str(ROOT / "engine"))
import lab  # noqa: E402
import lab_ir  # noqa: E402
from robust_trace import _install_robust_distance  # noqa: E402
from live_mtf import live_mtf_field  # noqa: E402
from model import validate, geometry  # noqa: E402

OUTDIR = HERE / "candidates"
OUTDIR.mkdir(exist_ok=True)


def make_candidate(lens, semis):
    c = copy.deepcopy(lens)
    c["name"] = "7P EP4148478B1 Emb2 opt2 + stop/aperture-max"
    for j, semi in semis.items():
        c["surfaces"][j - 1]["semi_diameter_mm"] = float(semi)
    desc = (
        "EP4148478B1 Embodiment 2 opt2 (aspheres after A4/conic coordinate search, axis "
        "MTF ~0.8385 @550 nm in the engine IR) with clear semi-diameters increased to the "
        "largest values that still satisfy the v0.1 engine validate()/geometry() guards "
        "(real even-asphere sag at the semi; no adjacent surface intersection). Maximal set: "
        + ", ".join(f"S{j}={v:.3f}" for j, v in semis.items())
        + " mm. Several rear semis (S7,S8,S9,S13,S14) hit the 6.5 mm analysis cap and are "
        "larger than a compact phone module would use; they are geometry-valid but not a "
        "manufacturing claim. Engine IR convention: stop on L1 front, no internal stop "
        "planes, no filter, air-equivalent back focus; the patent's ST 0.586 mm offset, "
        "S1/S2 planes and 0.21 mm filter are not represented. Status: search seed, NOT "
        "target-passing. Current engine ray-intersection solver still returns NaN at L1f/"
        "L6b for most 0.8F rays, so the engine cannot score 0.8F MTF (fill ~0.13). With the "
        "standalone first-root robust-intersection fallback and these apertures the 0.8F "
        "live-pupil fill is ~0.90, and live-pupil MTF at 550/588 nm is ~0.4-0.6 (target "
        "0.66 at 0.8F); 0.3F/0.5F live MTF is also below target. Off-axis MTF is not "
        "certified. See experiments/stop-aperture/report.md."
    )
    c["source"] = dict(c.get("source", {}))
    c["source"]["description"] = desc
    c["source"]["stop_aperture_experiment"] = "experiments/stop-aperture/report.md"
    c["tag"] = "search-stop-ep2-opt2-maxap"
    return c


def axis_mtf(lens, fallback):
    o, info = lab_ir.build_ir(lens)
    if fallback:
        _install_robust_distance(o)
    o.ray_tracer.set_aiming("robust")
    out = {}
    for wl in (0.55, 0.555, 0.5876, 0.588):
        lab.set_wavelength(o, wl)
        try:
            m = lab.mtf_at(o, 0.0, wl)
            out[str(wl)] = {"S": m["sagittal"], "fill": m["pupil_fill"]}
        except Exception as exc:  # noqa: BLE001
            out[str(wl)] = {"error": str(exc)}
    return out


def live_rows(lens, fallback, fields=(0.3, 0.5, 0.8), wls=(0.55, 0.588)):
    o, info = lab_ir.build_ir(lens)
    if fallback:
        _install_robust_distance(o)
    o.ray_tracer.set_aiming("robust")
    rows = []
    for wl in wls:
        lab.set_wavelength(o, wl)
        for f in fields:
            row = live_mtf_field(o, field=f, wavelength_um=wl, frequency_lp_mm=125.0,
                                 num_rays=32, strategy="centroid")
            rows.append(row)
            if "error" in row:
                print(f" fallback={fallback} wl={wl} f={f}: ERROR {row['error']}")
            else:
                print(f" fallback={fallback} wl={wl} f={f}: fill={row['pupil_fill']:.3f} "
                      f"NAeff={row['na_effective']:.3f} S/T={row['mtf_live_sagittal']:.3f}/{row['mtf_live_tangential']:.3f} "
                      f"diff={row['mtf_live_diffraction_sagittal']:.3f}/{row['mtf_live_diffraction_tangential']:.3f} "
                      f"resid={row['fit_residual_rms_waves']:.3f}")
    return rows


def main():
    import optiland.backend as be
    be.set_backend("numpy")
    opt2 = lab_ir.load_candidate("ep4148478b1-emb2-opt2.json")
    maxinfo = json.loads((HERE / "maximized_apertures.json").read_text(encoding="utf8"))
    semis = maxinfo["ep4148478b1-emb2-opt2.json"]["enlarged_semis"]
    semis = {int(k): float(v) for k, v in semis.items()}
    cand = make_candidate(opt2, semis)
    validate(cand)
    g = geometry(cand)
    print("geometry valid:", g["valid"], "min_gap:", g["min_gap_mm"])
    path = OUTDIR / "ep4148478b1-emb2-opt2-maxap.json"
    path.write_text(json.dumps(cand, indent=2, ensure_ascii=False), encoding="utf8")
    print("wrote", path)
    out = {
        "candidate_file": str(path.relative_to(ROOT)),
        "semis": semis,
        "geometry": {"valid": g["valid"], "min_gap_mm": g["min_gap_mm"]},
        "axis_mtf": {"engine": axis_mtf(cand, False), "fallback": axis_mtf(cand, True)},
        "live_mtf_engine": live_rows(cand, False),
        "live_mtf_fallback": live_rows(cand, True),
    }
    (HERE / "final_eval.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
    print("\nwrote final_eval.json")


if __name__ == "__main__":
    main()
