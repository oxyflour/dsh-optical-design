"""Live-pupil MTF for stop/aperture variants of EP2 anchor/opt2.

Uses experiments/modeling/live_mtf.py (intensity-weighted Zernike, live mask,
centroid reference sphere).  Applies the standalone robust first-root
intersection fallback to separate solver failures from vignetting.
"""
from __future__ import annotations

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

WL = 0.5876


def dom_capped(lens, cap=6.5):
    out = {}
    for j, s in enumerate(lens["surfaces"], start=1):
        d = lab_ir.domain_radius_ir(s)
        out[j] = min(d, cap) if d != float("inf") else cap
    return out


def evaluate(label, lens, fields=(0.0, 0.3, 0.5, 0.8), wls=(0.55, 0.588),
             fallback=True, **kwargs):
    o, info = lab_ir.build_ir(lens, **kwargs)
    if fallback:
        _install_robust_distance(o)
    o.ray_tracer.set_aiming("robust")
    rows = []
    for wl in wls:
        lab.set_wavelength(o, wl)
        for f in fields:
            try:
                row = live_mtf_field(o, field=f, wavelength_um=wl, frequency_lp_mm=125.0,
                                     num_rays=32, strategy="centroid")
            except Exception as exc:  # noqa: BLE001
                row = {"field": f, "wavelength_um": wl,
                       "error": f"{type(exc).__name__}: {exc}"}
            rows.append(row)
            if "error" in row:
                print(f"{label} wl={wl} f={f}: ERROR {row['error']}")
            else:
                print(f"{label} wl={wl} f={f}: fill={row['pupil_fill']:.3f} "
                      f"NAeff={row.get('na_effective'):.3f} live={row['live_samples']}/{row['total_samples']} "
                      f"S/T={row.get('mtf_live_sagittal')}/{row.get('mtf_live_tangential')} "
                      f"diffS/T={row.get('mtf_live_diffraction_sagittal'):.3f}/{row.get('mtf_live_diffraction_tangential'):.3f} "
                      f"resid={row.get('fit_residual_rms_waves')}")
    return {"label": label, "rows": rows}


def main():
    import optiland.backend as be
    be.set_backend("numpy")
    anchor = lab_ir.load_candidate("ep4148478b1-emb2-anchor.json")
    opt2 = lab_ir.load_candidate("ep4148478b1-emb2-opt2.json")
    big = dom_capped(opt2)
    out = {"results": []}
    out["results"].append(evaluate("opt2, semis=min(domain,6.5), stop@L1, fallback", opt2,
                                   semis=big, fallback=True))
    out["results"].append(evaluate("anchor, semis=min(domain,6.5), stop@L1, fallback", anchor,
                                   semis=big, fallback=True))
    out["results"].append(evaluate("opt2, semis=min(domain,6.5), stop plane 0.586, fallback", opt2,
                                   semis=big, fallback=True, stop_mode="plane", stop_offset_mm=0.586))
    out["results"].append(evaluate("opt2, semis=anchor, stop@L1, fallback", opt2,
                                   fallback=True))
    (HERE / "mtf_live_scan.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
    print("\nwrote mtf_live_scan.json")


if __name__ == "__main__":
    main()
