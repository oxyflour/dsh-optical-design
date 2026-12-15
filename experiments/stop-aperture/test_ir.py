"""Apply stop/aperture variations to the opt2 (and anchor) engine IRs."""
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
import lab_ir  # noqa: E402

WLS = (0.55, 0.555, 0.5876, 0.588)


def axis_mtf(o):
    out = {}
    for wl in WLS:
        lab.set_wavelength(o, wl)
        m = lab.mtf_at(o, 0.0, wl)
        out[str(wl)] = round(m["sagittal"], 4)
    return out


def field_metrics(o, fields=(0.3, 0.5, 0.8), grid=21):
    out = {}
    for f in fields:
        m = lab.trace_metrics(o, f, 0.5876, n_rays=5, grid=grid)
        a = m.get("area", {})
        out[str(f)] = {"area_live": a.get("live_area_fraction"), "live": a.get("live"),
                       "n": a.get("n"), "rms": a.get("live_rms_um"),
                       "na_eff": a.get("na_effective"),
                       "hex_live": (m.get("hex") or {}).get("live"),
                       "hex_finite": (m.get("hex") or {}).get("finite"),
                       "strict": m.get("strict_full_pupil")}
    return out


def run(label, lens, **kwargs):
    o, info = lab_ir.build_ir(lens, **kwargs)
    o.ray_tracer.set_aiming("robust")
    res = {"label": label, "efl": float(o.paraxial.f2()), "fno": float(o.paraxial.FNO()),
           "axis_mtf": axis_mtf(o), "fields": field_metrics(o)}
    print(f"\n=== {label} EFL={res['efl']:.5f} FNO={res['fno']:.5f} axis={res['axis_mtf']} ===")
    for f, r in res["fields"].items():
        print(f"  f={f}: area_live={r['area_live']} live={r['live']}/{r['n']} rms={r['rms']} "
              f"NAeff={r['na_eff']} hex_live={r['hex_live']}/{r['hex_finite']} strict={r['strict']}")
    return res


def main():
    import optiland.backend as be
    be.set_backend("numpy")
    opt2 = lab_ir.load_candidate("ep4148478b1-emb2-opt2.json")
    anchor = lab_ir.load_candidate("ep4148478b1-emb2-anchor.json")
    out = {}
    out["opt2_engine"] = run("opt2 engine IR (stop@L1, no filter, current semis)", opt2)
    out["anchor_engine"] = run("anchor engine IR", anchor)
    out["opt2_plane_stop_0586"] = run("opt2 with plane stop 0.586 before L1", opt2,
                                      stop_mode="plane", stop_offset_mm=0.586)
    # enlarge clear apertures
    for fac in (1.2, 1.5, 2.0):
        out[f"opt2_scale_{fac}"] = run(f"opt2 semis x{fac} (stop@L1)", opt2, semi_scale=fac)
    # domain-capped semis
    dom = {j + 1: lab_ir.domain_radius_ir(s) for j, s in enumerate(opt2["surfaces"])}
    big = {j: (min(dom[j], 6.5) if dom[j] != float("inf") else 6.5) for j in range(1, 15)}
    out["opt2_dommax"] = run("opt2 semis = min(domain,6.5)", opt2, semis=big)
    # internal stops sized to max-live envelope approximated from huge apertures
    out["opt2_big_s1s2"] = run("opt2 huge semis + S1/S2 planes r=1.5/2.1", opt2,
                               semis={j: 6.5 for j in range(1, 15)},
                               s1_on=True, s1_radius_mm=1.5, s2_on=True, s2_radius_mm=2.1)
    (HERE / "test_ir.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
    print("\nwrote test_ir.json")


if __name__ == "__main__":
    main()
