"""Evidence that the shared engine's spot metric includes vignetted rays.

For selected IR candidates, trace with the engine's 5-ring hexapolar pupil and
compare (a) the engine-style RMS over all finite image rays (what
RayOperand.rms_spot_size would use) with (b) the RMS over finite rays whose
intensity is still > 0 (live rays).  Results go to vignetting_evidence.json.
"""
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import ir_lab  # noqa: E402

FIELDS = [0.0, 0.3, 0.5, 0.7, 0.8, 1.0]


def main():
    out = []
    for emb in (2, 5):
        lens = json.loads((ROOT / "candidates" /
                           f"ep4148478b1-emb{emb}-anchor.json").read_text(encoding="utf8"))
        o = ir_lab.lens_to_optic(lens)
        img = len(lens["surfaces"]) + 1
        entry = {"embodiment": emb, "fields": {}}
        for f in FIELDS:
            o.trace(0.0, f, 0.5876, 5, "hexapolar")
            x = np.asarray(o.surfaces.x[img, :], dtype=float).ravel()
            y = np.asarray(o.surfaces.y[img, :], dtype=float).ravel()
            it = np.asarray(o.surfaces.intensity[img, :], dtype=float).ravel()
            finite = np.isfinite(x) & np.isfinite(y)
            live = finite & (it > 0)

            def rms(mask):
                if not mask.any():
                    return None
                xv, yv = x[mask], y[mask]
                cx, cy = xv.mean(), yv.mean()
                return float(1000 * np.sqrt(((xv - cx) ** 2 + (yv - cy) ** 2).mean()))

            entry["fields"][f"{f:.1f}"] = {
                "total_rays": int(x.size), "finite": int(finite.sum()),
                "live": int(live.sum()),
                "engine_style_rms_um": rms(finite),
                "live_rms_um": rms(live),
            }
        out.append(entry)
    (ROOT / "vignetting_evidence.json").write_text(json.dumps(out, indent=2), encoding="utf8")
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
