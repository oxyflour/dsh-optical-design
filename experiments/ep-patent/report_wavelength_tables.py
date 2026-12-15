"""Produce markdown tables for the 0.55/0.588 um comparison extension."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent
data = json.loads((ROOT / "wavelength_comparison.json").read_text())


def fmt(x, n=4):
    if x is None:
        return "—"
    if isinstance(x, str):
        return x
    return f"{x:.{n}f}"


print("### J. Axis MTF@125 lp/mm at 0.55 / 0.588 um (32-ring SampledMTF, robust aiming)\n")
print("| Candidate | MTF 0.55 (32) | MTF 0.5876 (32) | MTF 0.588 (32) | EFL 0.55 | EFL 0.588 | F2 0.55 | F2 0.588 |")
print("|---|---|---|---|---|---|---|---|")
for e in data:
    w = e["wavelengths"]
    print(f"| {e['name']} | {fmt(w['0.55'].get('mtf_32'),4)} | "
          f"{fmt(w['0.5876'].get('mtf_32'),4)} | {fmt(w['0.588'].get('mtf_32'),4)} | "
          f"{fmt(w['0.55'].get('efl_mm'),4)} | {fmt(w['0.588'].get('efl_mm'),4)} | "
          f"{fmt(w['0.55'].get('F2_mm'),5)} | {fmt(w['0.588'].get('F2_mm'),5)} |")

print("\n### K. Live-ray metrics at 0.55 / 0.588 um (5-ring, robust aiming)\n")
print("Cells are `live/91 (finite; live RMS µm)`.\n")
print("| Candidate | 0.3 @0.55 | 0.5 @0.55 | 0.8 @0.55 | 0.3 @0.588 | 0.5 @0.588 | 0.8 @0.588 |")
print("|---|---|---|---|---|---|---|")
for e in data:
    cells = []
    for wl in ("0.55", "0.588"):
        for f in ("0.3", "0.5", "0.8"):
            d = e["live"][wl][f]
            cells.append(f"{d['live']}/{d['total']} ({d['finite']}; {fmt(d.get('rms_um'),2)})")
    print(f"| {e['name']} | " + " | ".join(cells) + " |")

print("\n### L. Through-focus scan (16-ring, ±0.08 mm image-plane shift, 0.02 mm steps)\n")
print("| Candidate | λ=0.55 best offset (mm) | best MTF | λ=0.588 best offset (mm) | best MTF |")
print("|---|---|---|---|---|")
for e in data:
    a = e["through_focus"]["0.55"]
    b = e["through_focus"]["0.588"]
    print(f"| {e['name']} | {a['best_offset_mm']} | {fmt(a['best_mtf'],4)} | "
          f"{b['best_offset_mm']} | {fmt(b['best_mtf'],4)} |")
