"""Trimmed CN114721126A Emb2 cross-check (axis MTF + engine/fallback fills)."""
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
from model import validate, geometry  # noqa: E402
from robust_trace import _install_robust_distance  # noqa: E402

CN = ROOT / "experiments" / "web-seeds" / "candidates" / "cn114721126a-emb2-adapted.json"


def main():
    import optiland.backend as be
    be.set_backend("numpy")
    lens = json.loads(CN.read_text(encoding="utf8"))
    print("CN candidate:", lens["name"], "epd", lens["epd_mm"], "stop", lens.get("stop_surface"))
    try:
        validate(lens)
        g = geometry(lens)
        print("geometry valid:", g["valid"], "min_gap:", g["min_gap_mm"], "ttl:", g["ttl_mm"])
    except Exception as exc:  # noqa: BLE001
        print("geometry FAILED:", exc)
    print("semis:", [round(s["semi_diameter_mm"], 3) for s in lens["surfaces"]])
    print("domain radii:", {j + 1: (round(lab_ir.domain_radius_ir(s), 3)
                                   if lab_ir.domain_radius_ir(s) != float("inf") else "inf")
                             for j, s in enumerate(lens["surfaces"])})
    # axis MTF engine
    o, info = lab_ir.build_ir(lens)
    o.ray_tracer.set_aiming("robust")
    for wl in (0.55, 0.555, 0.5876, 0.588):
        lab.set_wavelength(o, wl)
        try:
            m = lab.mtf_at(o, 0.0, wl)
            print(f"axis @{wl}: S={m['sagittal']:.4f} fill={m['pupil_fill']:.3f}")
        except Exception as exc:  # noqa: BLE001
            print(f"axis @{wl}: ERROR {exc}")
    for fb in (False, True):
        o2, info2 = lab_ir.build_ir(lens)
        if fb:
            _install_robust_distance(o2)
        o2.ray_tracer.set_aiming("robust")
        rows = {}
        for f in (0.0, 0.3, 0.5, 0.8):
            m = lab.trace_metrics(o2, f, 0.5876, n_rays=5, grid=21)
            a = m.get("area", {})
            rows[str(f)] = {"fill": a.get("live_area_fraction"), "rms": a.get("live_rms_um"),
                            "live": a.get("live"), "n": a.get("n")}
        print(("fallback" if fb else "engine") + " fills:", rows)


if __name__ == "__main__":
    main()
