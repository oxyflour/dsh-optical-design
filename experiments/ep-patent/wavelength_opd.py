"""Axis wavefront OPD RMS at 0.55/0.588 um for the Emb2/Emb5 anchor/opt2
candidates; explains the wavelength-dependent MTF difference."""
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import ir_lab  # noqa: E402
from optiland.wavefront import Wavefront  # noqa: E402

CANDS = [("emb2_anchor", 2, "anchor"), ("emb2_opt2", 2, "opt2"),
         ("emb5_anchor", 5, "anchor"), ("emb5_opt2", 5, "opt2")]
out = []
for name, emb, variant in CANDS:
    lens = json.loads((ROOT / "candidates" /
                       f"ep4148478b1-emb{emb}-{variant}.json").read_text(encoding="utf8"))
    entry = {"name": name, "opd": {}}
    for wl in (0.55, 0.588):
        o = ir_lab.lens_to_optic(lens, wl)
        o.set_ray_aiming("robust")
        wf = Wavefront(o, fields=[(0.0, 0.0)], wavelengths=[wl], num_rays=32)
        d = wf.get_data((0.0, 0.0), wl)
        opd = np.asarray(d.opd, dtype=float).ravel()
        inten = np.asarray(d.intensity, dtype=float).ravel()
        live = inten > 0
        entry["opd"][f"{wl}"] = {
            "samples": int(opd.size), "live": int(live.sum()),
            "rms_waves": float(np.sqrt(np.mean((opd[live] - opd[live].mean()) ** 2))),
            "pv_waves": float(opd[live].max() - opd[live].min()),
        }
    out.append(entry)
    print(json.dumps(entry, ensure_ascii=False))
(ROOT / "wavelength_opd.json").write_text(json.dumps(out, indent=2), encoding="utf8")
