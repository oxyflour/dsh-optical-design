"""On-axis MTF survey: front stop axial offset and stop diameter (F/#).

On-axis MTF only depends on the front stop position/size and lens prescription;
clear apertures and internal stops do not change it unless they clip the axial
pupil.  We use the faithful model (plane front stop, S1/S2 open, filter
present) and also report the engine-style no-filter variant.
"""
from __future__ import annotations

import json
import pathlib
import sys
import warnings

warnings.filterwarnings("ignore")
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "modeling"))
import lab  # noqa: E402

WLS = (0.55, 0.555, 0.5876, 0.588)
SEMIS_HUGE = {p: 50.0 for p in lab.PATENT_OF_IR}


def axis_mtf(offset, radius_factor=1.0, filter_present=True, stop_mode="plane"):
    epd = lab.EPD_TARGET
    o, info = lab.build_ep2(stop_mode=stop_mode, stop_offset_mm=offset,
                            stop_diameter_mm=epd * radius_factor,
                            filter_present=filter_present, s1_on=False, s2_on=False,
                            semis=SEMIS_HUGE)
    o.ray_tracer.set_aiming("robust")
    row = {"offset": offset, "radius_factor": radius_factor,
           "filter": filter_present, "stop_mode": stop_mode,
           "efl": float(o.paraxial.f2()), "fno": float(o.paraxial.FNO()),
           "epd": epd * radius_factor, "mtf": {}}
    for wl in WLS:
        lab.set_wavelength(o, wl)
        try:
            m = lab.mtf_at(o, 0.0, wl)
            row["mtf"][str(wl)] = {"S": round(m["sagittal"], 5), "fill": round(m["pupil_fill"], 3)}
        except Exception as exc:  # noqa: BLE001
            row["mtf"][str(wl)] = {"error": str(exc)}
    return row


def main():
    import optiland.backend as be
    be.set_backend("numpy")
    out = {"faithful_offset": [], "engine_offset": [], "radius_factor": []}
    offsets = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.586, 0.65, 0.7, 0.8, 0.9, 1.0, 1.25, 1.5)
    for off in offsets:
        r = axis_mtf(off, 1.0, filter_present=True)
        out["faithful_offset"].append(r)
        m = r["mtf"]
        print(f"faithful off={off:.3f} FNO={r['fno']:.4f}: "
              + " ".join(f"{wl}:{m[str(wl)].get('S', 'ERR')}" for wl in WLS))
    for off in (0.0, 0.586):
        r = axis_mtf(off, 1.0, filter_present=False)
        out["engine_offset"].append(r)
        m = r["mtf"]
        print(f"engine   off={off:.3f} FNO={r['fno']:.4f}: "
              + " ".join(f"{wl}:{m[str(wl)].get('S', 'ERR')}" for wl in WLS))
    for rf in (0.85, 0.9, 0.95, 1.0, 1.05, 1.1, 1.2):
        r = axis_mtf(0.586, rf, filter_present=True)
        out["radius_factor"].append(r)
        m = r["mtf"]
        print(f"radius_factor={rf:.2f} FNO={r['fno']:.4f}: "
              + " ".join(f"{wl}:{m[str(wl)].get('S', 'ERR')}" for wl in WLS))
    (HERE / "scan_axis.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
    print("wrote scan_axis.json")


if __name__ == "__main__":
    main()
