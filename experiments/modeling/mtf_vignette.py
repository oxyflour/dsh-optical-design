"""Probe SampledMTF on the EP Emb2 anchor under vignetting.

Runs with default paraxial aiming and robust aiming, records MTF at 125 lp/mm
and the fraction of the MTF pupil samples that have intensity > 0.
"""
import json
import pathlib
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
root = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "engine"))
from backends import OptilandBackend  # noqa: E402
from optiland.mtf import SampledMTF  # noqa: E402

lens = json.loads((root / "experiments/ep-patent/candidates/ep4148478b1-emb2-anchor.json").read_text(encoding="utf8"))
settings = {"device": "cpu", "pixel_pitch_um": 1.0, "wavelength_um": 0.5876, "pupil_grid": 32, "curve": False}
freq = 125.0 / settings["pixel_pitch_um"]

for aimer in ("paraxial", "robust"):
    o = OptilandBackend().build(lens, settings)
    o.ray_tracer.set_aiming(aimer)
    print(f"\n=== EP emb2 anchor MTF, aimer={aimer}, freq={freq} lp/mm ===")
    for f in (0.0, 0.3, 0.5, 0.7, 0.8):
        try:
            mtf = SampledMTF(o, field=(0, f), wavelength="primary", num_rays=settings["pupil_grid"])
            vals = mtf.calculate_mtf([(freq, 0), (0, freq)])
            inten = np.asarray(mtf.intensity).ravel()
            fill = float(np.mean(inten > 0))
            finite = np.isfinite(np.asarray(vals))
            print(f" f={f:.1f}: sagittal={float(vals[0]):.4f} tangential={float(vals[1]):.4f} "
                  f"pupil_fill={fill:.3f} n_samples={inten.size} finite={finite}")
        except Exception as exc:  # noqa: BLE001
            print(f" f={f:.1f}: EXC {type(exc).__name__}: {exc}")
