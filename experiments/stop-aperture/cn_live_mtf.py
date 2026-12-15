"""CN Emb2 live-pupil MTF (no fallback needed; its engine fills are already high)."""
from __future__ import annotations

import json
import pathlib
import sys
import warnings

warnings.filterwarnings("ignore")
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "experiments" / "modeling"))
sys.path.insert(0, str(ROOT / "engine"))
import lab  # noqa: E402
import lab_ir  # noqa: E402
from live_mtf import live_mtf_field  # noqa: E402

CN = ROOT / "experiments" / "web-seeds" / "candidates" / "cn114721126a-emb2-adapted.json"


def main():
    import optiland.backend as be
    be.set_backend("numpy")
    lens = json.loads(CN.read_text(encoding="utf8"))
    o, info = lab_ir.build_ir(lens)
    o.ray_tracer.set_aiming("robust")
    out = []
    for wl in (0.55, 0.588):
        lab.set_wavelength(o, wl)
        for f in (0.0, 0.3, 0.5, 0.8):
            r = live_mtf_field(o, field=f, wavelength_um=wl, frequency_lp_mm=125.0,
                               num_rays=32, strategy="centroid")
            out.append(r)
            if "error" in r:
                print(f"CN wl={wl} f={f}: ERROR {r['error']}")
            else:
                print(f"CN wl={wl} f={f}: fill={r['pupil_fill']:.3f} NAeff={r['na_effective']:.3f} "
                      f"S/T={r['mtf_live_sagittal']:.3f}/{r['mtf_live_tangential']:.3f} "
                      f"diff={r['mtf_live_diffraction_sagittal']:.3f}/{r['mtf_live_diffraction_tangential']:.3f}")
    (HERE / "cn_live_mtf.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
    print("wrote cn_live_mtf.json")


if __name__ == "__main__":
    main()
