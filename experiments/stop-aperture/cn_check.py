"""Quick CN114721126A Emb2 cross-check with the same metrics."""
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

CN = ROOT / "experiments" / "web-seeds" / "candidates" / "cn114721126a-emb2-adapted.json"


def axis(lens, fb):
    o, info = lab_ir.build_ir(lens)
    if fb:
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


def rows(lens, fb, fields=(0.0, 0.3, 0.5, 0.8), wls=(0.55, 0.588)):
    o, info = lab_ir.build_ir(lens)
    if fb:
        _install_robust_distance(o)
    o.ray_tracer.set_aiming("robust")
    out = []
    for wl in wls:
        lab.set_wavelength(o, wl)
        for f in fields:
            try:
                m = lab.trace_metrics(o, f, wl, n_rays=5, grid=21)
                a = m.get("area", {})
                out.append({"field": f, "wl": wl, "fill_area": a.get("live_area_fraction"),
                            "rms": a.get("live_rms_um"), "hex_live": (m.get("hex") or {}).get("live")})
            except Exception as exc:  # noqa: BLE001
                out.append({"field": f, "wl": wl, "error": str(exc)})
    return out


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
    print("axis engine:", axis(lens, False))
    print("axis fallback:", axis(lens, True))
    print("engine fields:", rows(lens, False))
    print("fallback fields:", rows(lens, True))
    # live MTF with fallback for 0.8F if possible
    o, info = lab_ir.build_ir(lens)
    _install_robust_distance(o)
    o.ray_tracer.set_aiming("robust")
    for wl in (0.55, 0.588):
        lab.set_wavelength(o, wl)
        for f in (0.3, 0.5, 0.8):
            r = live_mtf_field(o, field=f, wavelength_um=wl, frequency_lp_mm=125.0,
                               num_rays=32, strategy="centroid")
            print(f" liveMTF fb wl={wl} f={f}: fill={r.get('pupil_fill')} "
                  f"S/T={r.get('mtf_live_sagittal')}/{r.get('mtf_live_tangential')} err={r.get('error')}")


if __name__ == "__main__":
    main()
