"""Validate stop_lab against known anchor / faithful baselines."""
from __future__ import annotations

import json
import pathlib
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "modeling"))
import lab  # noqa: E402
from robust_trace import _install_robust_distance  # noqa: E402


def show(label, o, info, robust=False):
    if robust:
        _install_robust_distance(o)
    o.ray_tracer.set_aiming("robust")
    print(f"\n=== {label} ===")
    print("EFL/FNO/TTL:", round(float(o.paraxial.f2()), 5), round(float(o.paraxial.FNO()), 5),
          round(info["ttl_mm"], 5), "stop_idx", info["stop_index"], "img", info["image_index"])
    for wl in (0.55, 0.555, 0.5876):
        lab.set_wavelength(o, wl)
        try:
            m = lab.mtf_at(o, 0.0, wl)
            print(f" axis MTF @{wl}: S={m['sagittal']:.4f} T={m['tangential']:.4f} fill={m['pupil_fill']:.3f}")
        except Exception as exc:  # noqa: BLE001
            print(f" axis MTF @{wl}: ERROR {exc}")
    lab.set_wavelength(o, 0.5876)
    for f in (0.0, 0.3, 0.5, 0.8):
        m = lab.trace_metrics(o, f, 0.5876)
        h, a = m.get("hex", {}), m.get("area", {})
        print(f" f={f}: hex live={h.get('live')}/{h.get('n')} finite={h.get('finite')} rms={h.get('live_rms_um')} "
              f"area_live={a.get('live_area_fraction')} NAeff={a.get('na_effective')}")


def main():
    import optiland.backend as be
    be.set_backend("numpy")
    # engine-style IR reproduction
    o, info = lab.build_ep2(stop_mode="lens", stop_offset_mm=0.0, filter_present=False,
                            s1_on=False, s2_on=False, semis=lab.anchor_semis())
    show("engine-style (stop@L1, no filter, no S1/S2)", o, info)
    # faithful baseline, patent S2 inside L4
    o, info = lab.build_ep2(stop_mode="plane", stop_offset_mm=0.586, filter_present=True,
                            s1_on=True, s2_on=True, s2_patent_inside=True,
                            semis=lab.anchor_semis())
    show("faithful (ST plane 0.586, S1/S2, filter, S2 patent-inside)", o, info, robust=True)


if __name__ == "__main__":
    main()
