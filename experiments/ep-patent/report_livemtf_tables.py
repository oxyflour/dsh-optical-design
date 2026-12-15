"""Extract live-pupil MTF tables (from the modeling team's results file) for
the EP4148478B1 anchor/opt2 candidates.  Read-only use of experiments/modeling.
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent
MODEL = ROOT.parent / "modeling" / "live_mtf_results.json"
data = json.loads(MODEL.read_text(encoding="utf8"))
labels = ["ep_emb2_anchor", "ep_emb5_anchor", "ep_emb2_opt2", "ep_emb5_opt2"]
target = {0.0: 0.83, 0.3: 0.79, 0.5: 0.72, 0.8: 0.66}

print("### M. Live-pupil MTF at 550 nm (strategy=chief_ray; S/T; pupil_fill)\n")
print("| Candidate | field 0.0 | field 0.3 | field 0.5 | field 0.8 |")
print("|---|---|---|---|---|")
for label in labels:
    res = next(r for r in data if r.get("label") == label)
    cells = []
    for f in (0.0, 0.3, 0.5, 0.8):
        row = next((r for r in res["rows"] if r.get("strategy") == "chief_ray"
                    and r.get("wavelength_um") == 0.55 and r.get("field") == f), None)
        if row is None:
            cells.append("—")
        elif row.get("error"):
            cells.append(f"fill={row.get('pupil_fill')} / ERROR")
        else:
            cells.append(f"S/T={row['mtf_live_sagittal']:.3f}/{row['mtf_live_tangential']:.3f}"
                         f", fill={row['pupil_fill']:.3f}")
    print(f"| {label} | " + " | ".join(cells) + " |")

print("\n### N. Live-pupil MTF at 588 nm (strategy=chief_ray; S/T; pupil_fill)\n")
print("| Candidate | field 0.0 | field 0.3 | field 0.5 | field 0.8 |")
print("|---|---|---|---|---|")
for label in labels:
    res = next(r for r in data if r.get("label") == label)
    cells = []
    for f in (0.0, 0.3, 0.5, 0.8):
        row = next((r for r in res["rows"] if r.get("strategy") == "chief_ray"
                    and r.get("wavelength_um") == 0.588 and r.get("field") == f), None)
        if row is None:
            cells.append("—")
        elif row.get("error"):
            cells.append(f"fill={row.get('pupil_fill')} / ERROR")
        else:
            cells.append(f"S/T={row['mtf_live_sagittal']:.3f}/{row['mtf_live_tangential']:.3f}"
                         f", fill={row['pupil_fill']:.3f}")
    print(f"| {label} | " + " | ".join(cells) + " |")

print("\nTarget minima (full-NA, engine definition): 0.83 / 0.79 / 0.72 / 0.66 at 0/0.3/0.5/0.8.")
print("The live-pupil values are effective-pupil values and must be read with pupil_fill; "
      "0.8F chief-ray fill is 0 for the opt2 candidates (not scored).")
