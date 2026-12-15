"""Generate markdown tables for report.md from the experiment JSON files."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent
anchors = {a["embodiment"]: a for a in json.loads((ROOT / "anchors.json").read_text())}
exact = {r["embodiment"]: r for r in json.loads((ROOT / "exact_results.json").read_text())}
cands = {r["embodiment"]: r for r in json.loads((ROOT / "candidate_engine_summary.json").read_text())}
trace = {r["embodiment"]: r for r in json.loads((ROOT / "trace_matrix.json").read_text())}
examples = {e["embodiment"]: e for e in json.loads((ROOT / "patent_examples.json").read_text())["examples"]}


def fmt(x, n=3):
    if x is None:
        return "—"
    if isinstance(x, str):
        return x
    return f"{x:.{n}f}"


print("### A. Patent metadata and effective-region anchors (scaled to f=5.52 mm unless noted)\n")
print("| Emb | f (mm) | Fno | HFOV (deg) | FOV (deg) | S1 r (mm) | S2 r (mm) | scale | Y11 | Y61 | Y62 | Y72 | Y11 vs target EPD/2 |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for emb in range(1, 9):
    e = examples[emb]
    a = anchors[emb]
    stops = e["stops"]
    s1 = stops.get("S1", {}).get("effective_radius_mm")
    s2 = stops.get("S2", {}).get("effective_radius_mm")
    y = a["Y_anchors_scaled_mm"]
    compat = "Y11 ≥ 1.4919" if y["Y11"] >= 1.4919 else "Y11 < 1.4919"
    print(f"| {emb} | {e['meta']['f_mm']} | {e['meta']['fno']} | {e['meta']['hfov_deg']} | "
          f"{2*e['meta']['hfov_deg']:.1f} | {fmt(s1)} | {fmt(s2)} | {a['scale']:.4f} | "
          f"{y['Y11']:.3f} | {y['Y61']:.3f} | {y['Y62']:.3f} | {y['Y72']:.3f} | {compat} |")

print("\n### B. Scaled first-order and geometry (shared-engine IR candidate)\n")
print("| Emb | EFL (mm) | Fno | TTL (mm) | geometry valid | min gap (mm) | S1 clear semi enlarged? | engine first_order | engine spot |")
print("|---|---|---|---|---|---|---|---|---|")
for emb in range(1, 9):
    c = cands[emb]
    fo = c["first_order"]
    print(f"| {emb} | {fmt(fo.get('efl_mm'),4)} | {fmt(fo.get('f_number'),4)} | {fmt(fo.get('ttl_mm'),4)} | "
          f"{c['geometry'].get('valid')} | {fmt(c['geometry'].get('min_gap_mm'),4)} | "
          f"{'yes' if c['enlarged_first'] else 'no'} | "
          f"{'ok' if 'efl_mm' in fo else 'ERROR'} | {'ok' if isinstance(c['spot'], list) else 'ERROR'} |")

print("\n### C. Exact three-stop model, anchor apertures, 16-ring hexapolar\n")
print("| Emb | EFL | Fno | TTL | axis MTF@125 | axis RMS (µm) | 0.3 live/total | 0.3 RMS (µm) | 0.5 live/total | 0.5 RMS (µm) | 0.7 live/total | 0.7 RMS (µm) | 0.8 live/total | 0.8 RMS (µm) |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for emb in range(1, 9):
    r = exact[emb]
    fo = r["first_order"]
    sp = r["spot"]
    seg = [fo["efl_mm"], fo["f_number"], fo["ttl_mm"]]
    mtf0 = r["mtf"]["0.0"].get("sagittal")
    cols = []
    for f in ("0.3", "0.5", "0.7", "0.8"):
        s = sp[f]
        cols.append(f"{s.get('live', 0)}/{s.get('total')}")
        cols.append(fmt(s.get("rms_um"), 2))
    print(f"| {emb} | {seg[0]:.4f} | {seg[1]:.4f} | {seg[2]:.4f} | {fmt(mtf0,4)} | "
          f"{fmt(sp['0.0'].get('rms_um'),2)} | " + " | ".join(cols) + " |")

print("\n### D. Engine IR 5-ring traceability (91 rays; finite at image / unvignetted)\n")
print("| Emb | 0.0 | 0.3 | 0.5 | 0.7 | 0.8 | 1.0 | first failing engine-spot field |")
print("|---|---|---|---|---|---|---|---|")
for emb in range(1, 9):
    t = trace[emb]
    cells = []
    for f in ("0.0", "0.3", "0.5", "0.7", "0.8", "1.0"):
        d = t["fields"][f]
        cells.append(f"{d['finite_at_image']}/{d['unvignetted_at_image']}")
    print(f"| {emb} | " + " | ".join(cells) + f" | {t['engine_spot_first_failing_field']} |")

print("\n### E. Exact anchor model: live-ray / strict-no-NaN fractions (16-ring hexapolar)\n")
print("Cells are `live% (finite%)`; finite% is the strict no-NaN fraction at the image.\n")
print("| Emb | 0.0 | 0.3 | 0.5 | 0.7 | 0.8 |")
print("|---|---|---|---|---|---|")
for emb in range(1, 9):
    sp = exact[emb]["spot"]
    vals = []
    for f in ("0.0", "0.3", "0.5", "0.7", "0.8"):
        s = sp[f]
        vals.append(f"{s.get('live',0)/s['total']*100:.1f}% ({s.get('finite',0)/s['total']*100:.1f}%)")
    print(f"| {emb} | " + " | ".join(vals) + " |")

print("\n### F. Axis MTF at 125 lp/mm (d-line) in the shared-engine IR vs exact three-stop anchor model\n")
print("| Design | IR EFL | IR Fno | IR axis MTF | exact anchor axis MTF |")
print("|---|---|---|---|---|")
ir = {r["label"]: r for r in json.loads((ROOT / "onaxis_ir.json").read_text())}
for label in ["seed_ep_emb2"] + [f"anchor_emb{i}" for i in range(1, 9)]:
    r = ir[label]
    if label.startswith("seed"):
        exm = "— (same IR as anchor_emb2 on axis)"
        print(f"| existing seed Emb2 | {r['efl_mm']:.4f} | {r['f_number']:.4f} | {r['mtf_axis_125_sag']:.4f} | {exm} |")
    else:
        emb = int(label.split("emb")[-1])
        exm = fmt(exact[emb]["mtf"]["0.0"].get("sagittal"), 4)
        print(f"| {label} | {r['efl_mm']:.4f} | {r['f_number']:.4f} | {r['mtf_axis_125_sag']:.4f} | {exm} |")

print("\n### G. Engine-style RMS (all finite rays) vs live-ray RMS, engine IR, 5-ring pupil\n")
print("| Emb | field | finite | live | engine-style RMS (µm) | live-ray RMS (µm) |")
print("|---|---|---|---|---|---|")
ev = json.loads((ROOT / "vignetting_evidence.json").read_text())
for entry in ev:
    for f, d in entry["fields"].items():
        print(f"| {entry['embodiment']} | {f} | {d['finite']} | {d['live']} | "
              f"{fmt(d['engine_style_rms_um'],2)} | {fmt(d['live_rms_um'],2)} |")

print("\n### H. Bounded optimization rounds (A4 on IR S2,S4,S6,S8,S10,S12; budget 80)\n")
opt_path = ROOT / "optimization_results.json"
if opt_path.exists():
    print("| Emb | initial axis MTF | best axis MTF | initial live RMS 0.3/0.5 (µm) | best live RMS 0.3/0.5 (µm) | evals | accepted |")
    print("|---|---|---|---|---|---|---|")
    for r in json.loads(opt_path.read_text()):
        a, b = r["initial_metrics"], r["best_metrics"]
        print(f"| {r['embodiment']} | {a['mtf_axis_s']:.4f} | {b['mtf_axis_s']:.4f} | "
              f"{a['rms_03_um']:.2f}/{a['rms_05_um']:.2f} | "
              f"{b['rms_03_um']:.2f}/{b['rms_05_um']:.2f} | {r['evaluations']} | {len(r['accepted_moves'])} |")

print("\n### I. Second bounded round: conic of IR S2,S4,S6,S8,S10,S12 (budget 80)\n")
conic_path = ROOT / "optimization_conic_results.json"
if conic_path.exists():
    print("| Emb | initial axis MTF | best axis MTF | initial live RMS 0.3/0.5 (µm) | best live RMS 0.3/0.5 (µm) | evals | accepted |")
    print("|---|---|---|---|---|---|---|")
    for r in json.loads(conic_path.read_text()):
        a, b = r["initial_metrics"], r["best_metrics"]
        print(f"| {r['embodiment']} | {a['mtf_axis_s']:.4f} | {b['mtf_axis_s']:.4f} | "
              f"{a['rms_03_um']:.2f}/{a['rms_05_um']:.2f} | "
              f"{b['rms_03_um']:.2f}/{b['rms_05_um']:.2f} | {r['evaluations']} | {len(r['accepted_moves'])} |")
