"""Generate the markdown tables used by report.md from the saved JSON results."""
from __future__ import annotations

import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
RESULTS = HERE / "results"
SEEDS = HERE / "seeds"
EX = json.loads((HERE / "us11635587-examples.json").read_text(encoding="utf8"))["examples"]


def load(name):
    return json.loads((RESULTS / name).read_text(encoding="utf8"))


def main():
    lines = []
    # 1. source + scaled first-order summary
    lines.append("### A. Source and scaled first-order parameters\n")
    lines.append("| Ex | source f | source Fno | source HFOV | source IH | source TTL | scale s | scaled f | target Fno | target EPD | scaled native IH | scaled native HFOV | adapted TTL | min gap | focus offset |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    rows = {r["example"]: r for r in load("baseline-summary.json") if r["scheme"] == "onaxis"}
    for e in EX:
        r = rows[e["index"]]
        s = 5.52 / e["f_mm"]
        lines.append(
            f"| {e['index']} | {e['f_mm']} | {e['fno']} | {e['hfov_deg']} | {e['ih_mm']} | "
            f"{e['ttl_mm']} | {s:.6f} | {r['optiland_efl_mm']:.4f} | {r['f_number']:.4f} | "
            f"{2.9837837837837835:.4f} | {e['ih_mm']*s:.3f} | {e['hfov_deg']} | "
            f"{r['ttl_mm']:.4f} | {r['min_gap_mm']:.4f} | {r['focus_offset_mm']:.5f} |")
    lines.append("\nStop printed d (object side of L1, magnitude) and scaled offset: ")
    lines.append("| Ex | printed d (mm) | scaled offset (mm) | last surface to image (mm, filter air-equivalent) |")
    lines.append("|---|---|---|---|")
    for e, r in zip(EX, [rows[k] for k in range(1, 7)]):
        s = 5.52 / e["f_mm"]
        info = json.loads((SEEDS / f"ex{e['index']}-onaxis.json").read_text(encoding="utf8"))
        # last thickness is stored in the lens; recompute offset info
        lines.append(f"| {e['index']} | {e['stop_printed_d_mm']} | {abs(e['stop_printed_d_mm'])*s:.4f} | {info['surfaces'][-1]['thickness_mm']:.4f} |")

    # 2. scaled prescriptions
    lines.append("\n### B. Scaled prescription (on-axis scheme; R=1/c, 0=flat)\n")
    for e in EX:
        s = 5.52 / e["f_mm"]
        lens = json.loads((SEEDS / f"ex{e['index']}-onaxis.json").read_text(encoding="utf8"))
        lines.append(f"\n**Example {e['index']}** (scale {s:.6f}; A4 shown; full A4–A20 in JSON)\n")
        lines.append("| S | R (mm) | d (mm) | nd | vd | conic k | A4 | semi-diameter (mm) |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for j, sf in enumerate(lens["surfaces"], 1):
            m = sf["material_after"]
            nd = "AIR" if m == "AIR" else f"{m['nd']:.3f}"
            vd = "-" if m == "AIR" else f"{m['vd']:.2f}"
            R = 0.0 if sf["curvature"] == 0 else 1.0 / sf["curvature"]
            lines.append(f"| S{j} | {R:.4f} | {sf['thickness_mm']:.4f} | {nd} | {vd} | "
                         f"{sf['conic']:.5g} | {sf['asphere'][0]:.6g} | {sf['semi_diameter_mm']:.4f} |")

    # 3. baseline summary table
    lines.append("\n### C. Baseline (on-axis CAs) and traceable-field results\n")
    lines.append("On-axis CAs = 1.05× on-axis marginal height. MTF is monochromatic SampledMTF at 125 lp/mm, 587.6 nm, pupil_grid 32.")
    lines.append("| Ex | on-axis RMS (um) | on-axis MTF sag/tan | 0.3 field MTF (field08) sag/tan | 0.5 field MTF (field08) sag/tan | 0.8 field MTF (field08) sag/tan | 0.8 field transmission (field08) |")
    lines.append("|---|---|---|---|---|---|---|")
    base = {r["example"]: r for r in load("baseline-summary.json") if r["scheme"] == "onaxis"}
    f08 = {r["example"]: r for r in load("baseline-summary.json") if r["scheme"] == "field08"}
    for k in range(1, 7):
        a, b = base[k], f08[k]
        def mtf(r, f):
            s = r.get(f"mtf_{f}_sag"); t = r.get(f"mtf_{f}_tan")
            return "ERR" if s is None else f"{s:.3f}/{t:.3f}"
        lines.append(f"| {k} | {a['rms_um_0.0']:.2f} | {a['mtf_0.0_sag']:.3f}/{a['mtf_0.0_tan']:.3f} | "
                     f"{mtf(b, '0.3')} | {mtf(b, '0.5')} | {mtf(b, '0.8')} | {b['trans_0.8']:.3f} |")
    lines.append("\nEngine analyze (optiland, default settings 587.6 nm, pitch 1.0, pupil_grid 32):")
    lines.append("| Ex | reuses seed? | first-order EFL | F-number | TTL | geometry valid | engine spot | engine MTF | error |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for k in range(1, 7):
        r = base[k]
        lines.append(f"| {k} | - | {r['optiland_efl_mm']:.4f} | {r['f_number']:.4f} | {r['ttl_mm']:.4f} | "
                     f"{r['geometry_valid']} | {r['engine_spot']} | {r['engine_mtf']} | {r.get('engine_error')} |")

    # 4. failure diagnosis
    lines.append("\n### D. Field-1.0 chief-ray failure diagnosis (field08 scheme)\n")
    inc = {r["example"]: r for r in load("fullfield-incidence.json")}
    diag = {r["example"]: r for r in load("fullfield-diagnosis.json")}
    lines.append("| Ex | mechanism | surface | chief height / CA at last finite surface (onaxis CA) | detail |")
    lines.append("|---|---|---|---|---|")
    for k in range(1, 7):
        i = inc[k]; d = diag[k]["onaxis"]
        if i["mechanism"].startswith("TIR"):
            detail = (f"y={i['y_mm']:.4f} mm, incidence {i['incidence_deg']:.2f}° > critical "
                      f"{i['critical_deg']:.2f}° (nd={i['glass_nd']})")
            surf = i["surface"]
        else:
            detail = (f"air ray angle {i['air_ray_angle_deg']:.2f}° after {i['last_finite_surface']}; "
                      f"estimated r at {i['failed_surface']} = {i['estimated_radius_at_failed_vertex_mm']:.3f} mm, "
                      f"sag≈{i['failed_surface_sag_at_estimate']} mm (asphere extrapolation)")
            surf = f"{i['last_finite_surface']}→{i['failed_surface']}"
        lines.append(f"| {k} | {i['mechanism']} | {surf} | {d['chief_over_ca']:.2f}× (y={d['chief_y_before_failure_mm']:.3f}, "
                     f"CA={d['ca_mm_at_surface_before_failure']:.3f}) | {detail} |")

    # 5. optimization
    lines.append("\n### E. Optimization attempts\n")
    lines.append("| attempt | variables | budget | merit initial → best | resulting on-axis MTF | note |")
    lines.append("|---|---|---|---|---|---|")
    lines.append("| Ex3 field08 first-order curvature polish | S1,3,5,7,9,11,13 curvature ±0.08 | 50 | 0.04310 → 0.04310 | 0.787 | no accepted step |")
    lines.append("| Ex3 field08 first-order back-focus polish | S14 thickness ±0.05 | 20 | 0.04310 → 0.00874 | 0.128 | first-order merit improves, MTF collapses |")
    lines.append("\nNo real-ray engine optimization was possible: the engine's `optimize` mode starts by evaluating the same field-1.0 image-height term that fails for every seed. A custom real-ray optimizer was not required by the task and no candidate met the strict target.")

    # 6. stop exploration
    lines.append("\n### F. Stop / clear-aperture exploration (Ex1)\n")
    lines.append("| model | surfaces | TTL | 0.3 field MTF | 0.5 field MTF | full-field chief |")
    lines.append("|---|---|---|---|---|---|")
    for name, label, f in [
        ("ex1-onaxis", "stop at S1/L1, on-axis CAs", "meta"),
        ("ex1-field08", "stop at S1/L1, field08 CAs", "meta"),
    ]:
        pass
    # fill from saved baseline rows
    for label, key in [("stop at S1/L1, on-axis CAs", (1, "onaxis")),
                       ("stop at S1/L1, field08 CAs", (1, "field08")),
                       ("stop window (near-air plate, 16 surfaces), field08 CAs", (1, "field08"))]:
        if key == (1, "field08") and "window" in label:
            data = json.loads((RESULTS / "stop-window-ex1-field08.json").read_text(encoding="utf8"))["evaluation"]
            nsurf = 16; ttl = data["geometry"]["ttl_mm"]
            m3 = next(m for m in data["mtf"] if m["field"] == 0.3)
            m5 = next(m for m in data["mtf"] if m["field"] == 0.5)
            tr = next(t for t in data["trace"] if t["field"] == 1.0)
            m3s = f"{m3['sagittal']:.3f}/{m3['tangential']:.3f}" if "sagittal" in m3 else "ERR"
            m5s = f"{m5['sagittal']:.3f}/{m5['tangential']:.3f}" if "sagittal" in m5 else "ERR"
            lines.append(f"| {label} | {nsurf} | {ttl:.3f} | {m3s} | {m5s} | {'finite' if tr['chief_finite'] else 'non-finite'} |")
        else:
            b = f08[1] if key[1] == "field08" else base[1]
            lines.append(f"| {label} | 14 | {b['ttl_mm']:.3f} | {b['mtf_0.3_sag']:.3f}/{b['mtf_0.3_tan']:.3f} | "
                         f"{b['mtf_0.5_sag']:.3f}/{b['mtf_0.5_tan']:.3f} | {'finite' if b.get('chief_1.0') else 'non-finite'} |")

    (HERE / "report_tables.md").write_text("\n".join(lines) + "\n", encoding="utf8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
