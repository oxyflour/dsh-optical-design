"""Markdown tables for 486/656 nm live-pupil MTF."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
main = json.loads((ROOT / "experiments/modeling/live_mtf_results.json").read_text(encoding="utf8"))
spec = json.loads((ROOT / "experiments/modeling/live_mtf_spectral.json").read_text(encoding="utf8"))
by = {}
for c in main + spec:
    if c["label"] not in by:
        by[c["label"]] = {"label": c["label"], "rows": []}
    by[c["label"]]["rows"].extend(c["rows"])

names = {
    "ep_emb2_anchor": "EP Emb2 anchor",
    "ep_emb5_anchor": "EP Emb5 anchor",
    "us_ex3_field08": "US Ex3 field08 seed",
    "web_latest": "web-seeds latest",
    "ep_emb2_opt2": "EP Emb2 opt2",
    "ep_emb5_opt2": "EP Emb5 opt2",
    "us_ex3_field08_bfpolish": "US Ex3 bfpolish",
}


def get(c, strat, wl, f):
    for row in c["rows"]:
        if (row.get("strategy") == strat and "error" not in row
                and abs(float(row.get("wavelength_um", 0)) - wl) < 1e-6
                and abs(float(row.get("field", 0)) - f) < 1e-6):
            return row
    return None


print("### On-axis live-pupil MTF (chief_ray, fill=1.0, 125 lp/mm)\n")
print("| Candidate | 486 nm | 550 nm | 588 nm (d-line) | 656 nm |")
print("|---|---:|---:|---:|---:|")
for lab in ("ep_emb2_anchor", "ep_emb5_anchor", "us_ex3_field08", "web_latest",
            "ep_emb2_opt2", "ep_emb5_opt2", "us_ex3_field08_bfpolish"):
    c = by[lab]
    vals = []
    for wl in (0.486, 0.55, 0.588, 0.656):
        row = get(c, "chief_ray", wl, 0.0)
        if row is None:
            vals.append("n/a")
        else:
            vals.append(f"{row['mtf_live_sagittal']:.5f}")
    print(f"| {names[lab]} | " + " | ".join(vals) + " |")

print("\n### 486/656 nm at target fields, chief_ray (125 lp/mm)\n")
print("| Candidate | wl nm | field | fill | NA_eff | MTF S/T | diffraction S/T |")
print("|---|---:|---:|---:|---:|---|---|")
for lab in ("ep_emb2_anchor", "ep_emb5_anchor", "us_ex3_field08", "web_latest",
            "ep_emb2_opt2", "ep_emb5_opt2"):
    c = by[lab]
    for wl in (0.486, 0.656):
        for f in (0.3, 0.5, 0.8):
            row = get(c, "chief_ray", wl, f)
            if row is None:
                print(f"| {names[lab]} | {wl*1000:.0f} | {f:.1f} | n/a | n/a | n/a | n/a |")
            else:
                print(f"| {names[lab]} | {wl*1000:.0f} | {f:.1f} | {row['pupil_fill']:.3f} | "
                      f"{row['na_effective']:.3f} | {row['mtf_live_sagittal']:.3f}/{row['mtf_live_tangential']:.3f} | "
                      f"{row['mtf_live_diffraction_sagittal']:.3f}/{row['mtf_live_diffraction_tangential']:.3f} |")
