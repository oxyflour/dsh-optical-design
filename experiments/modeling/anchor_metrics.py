"""Compute reproducible vignetting-aware metrics for the EP Emb2 anchor.

Writes experiments/modeling/anchor_metrics.json.
"""
import json
import pathlib
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "experiments" / "modeling"))
from backends import OptilandBackend  # noqa: E402
from optiland.mtf import SampledMTF  # noqa: E402
import vignette_metrics as vm  # noqa: E402

ANCHOR = ROOT / "experiments" / "ep-patent" / "candidates" / "ep4148478b1-emb2-anchor.json"
SETTINGS = {"device": "cpu", "pixel_pitch_um": 1.0, "wavelength_um": 0.5876,
            "pupil_grid": 32, "curve": False}
FREQ = 125.0 / SETTINGS["pixel_pitch_um"]
FIELDS = (0.0, 0.3, 0.5, 0.7, 0.8, 1.0)

lens = json.loads(ANCHOR.read_text(encoding="utf8"))
out = {"anchor_file": str(ANCHOR.relative_to(ROOT)), "frequency_lp_mm": FREQ,
       "note": "Engine IR shape: stop at L1, internal stops approximated by L3/L5 front clear apertures, "
               "filter omitted with air-equivalent back focus. Metrics are for the anchor as encoded, "
               "not the faithful three-stop/filter model.", "aimers": {}}

for aimer in ("paraxial", "robust"):
    o = OptilandBackend().build(lens, SETTINGS)
    o.ray_tracer.set_aiming(aimer)
    res = vm.measure(o, len(lens["surfaces"]) + 1, fields=FIELDS, n_rings=5, aimer=aimer)
    mtf = {}
    for f in (0.0, 0.3, 0.5, 0.7, 0.8):
        try:
            m = SampledMTF(o, field=(0, f), wavelength="primary", num_rays=SETTINGS["pupil_grid"])
            vals = m.calculate_mtf([(FREQ, 0), (0, FREQ)])
            inten = np.asarray(m.intensity).ravel()
            mtf[str(f)] = {"sagittal": float(vals[0]), "tangential": float(vals[1]),
                           "pupil_fill": float(np.mean(inten > 0)), "n_samples": int(inten.size)}
        except Exception as exc:  # noqa: BLE001
            mtf[str(f)] = {"error": f"{type(exc).__name__}: {exc}"}
    out["aimers"][aimer] = {"fields": {str(k): v for k, v in res.items()}, "mtf": mtf}

path = ROOT / "experiments" / "modeling" / "anchor_metrics.json"
path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
print("wrote", path)
print(json.dumps(out, indent=2, ensure_ascii=False)[:3000])
