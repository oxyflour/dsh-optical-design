"""How much of the 0.8F failure is solver/domain vs physical vignetting?

Repeats the IR with the standalone first-root intersection fallback installed.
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
import lab_ir  # noqa: E402
from robust_trace import _install_robust_distance  # noqa: E402


def run(label, lens, fallback=True, **kwargs):
    o, info = lab_ir.build_ir(lens, **kwargs)
    if fallback:
        _install_robust_distance(o)
    o.ray_tracer.set_aiming("robust")
    out = {"label": label, "fallback": fallback, "fields": {}}
    print(f"\n=== {label} fallback={fallback} ===")
    for f in (0.0, 0.3, 0.5, 0.8):
        m = lab.trace_metrics(o, f, 0.5876, n_rays=5, grid=21)
        a = m.get("area", {})
        h = m.get("hex", {})
        print(f"  f={f}: area_live={a.get('live_area_fraction')} live={a.get('live')}/{a.get('n')} "
              f"rms={a.get('live_rms_um')} hex_live={h.get('live')}/{h.get('n')} hex_finite={h.get('finite')} "
              f"strict={m.get('strict_full_pupil')}")
        out["fields"][str(f)] = {"area": a, "hex": h, "strict": m.get("strict_full_pupil")}
    return out


def main():
    import optiland.backend as be
    be.set_backend("numpy")
    anchor = lab_ir.load_candidate("ep4148478b1-emb2-anchor.json")
    opt2 = lab_ir.load_candidate("ep4148478b1-emb2-opt2.json")
    out = {}
    # engine IR, huge semis, with fallback
    out["anchor_huge_fb"] = run("anchor, semis huge, fallback", anchor,
                                 semis={j: 6.5 for j in range(1, 15)})
    out["opt2_huge_fb"] = run("opt2, semis huge, fallback", opt2,
                              semis={j: 6.5 for j in range(1, 15)})
    # domain-capped semis
    dom = {j + 1: lab_ir.domain_radius_ir(s) for j, s in enumerate(opt2["surfaces"])}
    big = {j: (min(dom[j], 6.5) if dom[j] != float("inf") else 6.5) for j in range(1, 15)}
    out["opt2_dom_fb"] = run("opt2, semis=min(domain,6.5), fallback", opt2, semis=big)
    out["anchor_dom_fb"] = run("anchor, semis=min(domain,6.5), fallback", anchor, semis=big)
    # plane stop 0.586 huge semis with fallback
    out["opt2_plane0586_huge_fb"] = run("opt2, plane stop 0.586, semis huge, fallback", opt2,
                                        stop_mode="plane", stop_offset_mm=0.586,
                                        semis={j: 6.5 for j in range(1, 15)})
    out["anchor_plane0586_huge_fb"] = run("anchor, plane stop 0.586, semis huge, fallback", anchor,
                                          stop_mode="plane", stop_offset_mm=0.586,
                                          semis={j: 6.5 for j in range(1, 15)})
    # plane stop at L1 (0 offset) huge semis with fallback
    out["opt2_plane0_huge_fb"] = run("opt2, plane stop at L1 vertex, semis huge, fallback", opt2,
                                     stop_mode="plane", stop_offset_mm=0.0,
                                     semis={j: 6.5 for j in range(1, 15)})
    (HERE / "test_fallback.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
    print("\nwrote test_fallback.json")


if __name__ == "__main__":
    main()
