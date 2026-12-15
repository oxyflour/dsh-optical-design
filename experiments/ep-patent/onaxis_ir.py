"""Axis MTF at 125 lp/mm (d-line) for each engine-compatible anchor candidate,
plus the existing library seed, evaluated directly with the shared engine's
single-stop Optiland model.  Only the axis field is used because the off-axis
SampledMTF is contaminated by the engine's vignetting convention (see report).
"""
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import ir_lab  # noqa: E402


def mtf_axis(lens, wavelength=0.5876, num_rays=16, freq=125.0):
    from optiland.mtf import SampledMTF
    o = ir_lab.lens_to_optic(lens, wavelength)
    m = SampledMTF(o, field=(0.0, 0.0), wavelength="primary", num_rays=num_rays)
    vals = m.calculate_mtf([(freq, 0.0), (0.0, freq)])
    return o, float(np.asarray(vals[0])), float(np.asarray(vals[1]))


def main():
    out = []
    files = [("seed_ep_emb2", ROOT.parent.parent / "examples" /
              "7p-ep4148478b1-emb2-seed.json")]
    files += [(f"anchor_emb{emb}", ROOT / "candidates" /
               f"ep4148478b1-emb{emb}-anchor.json") for emb in range(1, 9)]
    for label, path in files:
        lens = json.loads(path.read_text(encoding="utf8"))
        o, s, t = mtf_axis(lens)
        out.append({"label": label, "file": str(path),
                    "efl_mm": float(o.paraxial.f2()),
                    "f_number": float(o.paraxial.FNO()),
                    "ttl_mm": sum(s["thickness_mm"] for s in lens["surfaces"]),
                    "mtf_axis_125_sag": s, "mtf_axis_125_tan": t})
        print(json.dumps(out[-1], ensure_ascii=False))
    (ROOT / "onaxis_ir.json").write_text(json.dumps(out, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
