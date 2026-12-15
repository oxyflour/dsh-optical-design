"""Generate Markdown tables from live_mtf_results.json for mtf_report.md."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
res = json.loads((ROOT / "experiments/modeling/live_mtf_results.json").read_text(encoding="utf8"))
by = {c["label"]: c for c in res}


def rowmap(c):
    d = {}
    for row in c["rows"]:
        d[(row.get("strategy"), round(float(row.get("wavelength_um", 0)), 3),
           round(float(row.get("field", 0)), 2))] = row
    return d


def val(row):
    if row is None:
        return "n/a"
    if "error" in row:
        return "n/a"
    return (f"{row['pupil_fill']:.3f} | {row['na_effective']:.3f} | "
            f"{row['mtf_live_sagittal']:.3f}/{row['mtf_live_tangential']:.3f} | "
            f"{row['mtf_live_diffraction_sagittal']:.3f}/{row['mtf_live_diffraction_tangential']:.3f} | "
            f"{row['fit_residual_rms_waves']:.3f}")


labels = ["ep_emb2_anchor", "ep_emb5_anchor", "us_ex3_field08", "web_latest"]
names = {"ep_emb2_anchor": "EP Emb2 anchor", "ep_emb5_anchor": "EP Emb5 anchor",
         "us_ex3_field08": "US Ex3 field08 seed", "web_latest": "web-seeds latest (CN114721126A Emb2)"}

for wl in (0.55, 0.588):
    print(f"\n### {wl*1000:.0f} nm, chief_ray live-pupil MTF @125 lp/mm\n")
    print("| Candidate | field | fill | NA_eff | MTF S/T | diffraction S/T (same live pupil) | fit residual (waves) |")
    print("|---|---:|---:|---:|---|---|---:|")
    for lab in labels:
        c = by[lab]
        m = rowmap(c)
        for f in (0.0, 0.3, 0.5, 0.7, 0.8):
            row = m.get(("chief_ray", wl, round(f, 2)))
            if row and "error" in row:
                s = "n/a (chief ray clipped)"
                print(f"| {names[lab]} | {f:.1f} | n/a | n/a | {s} | n/a | n/a |")
            else:
                print(f"| {names[lab]} | {f:.1f} | {val(row)} |")

print("\n### 0.8F reference-strategy sensitivity (588 nm)\n")
print("| Candidate | strategy | fill | NA_eff | MTF S/T | diffraction S/T | condition |")
print("|---|---|---:|---:|---|---|---:|")
for lab in labels + ["us_ex3_field08_bfpolish"]:
    c = by[lab]
    m = rowmap(c)
    for strat in ("chief_ray", "centroid", "best_fit"):
        row = m.get((strat, 0.588, 0.8))
        if row is None:
            continue
        if "error" in row:
            print(f"| {names.get(lab, lab)} | {strat} | {row.get('pupil_fill','n/a')} | n/a | n/a ({row['error']}) | n/a | n/a |")
        else:
            print(f"| {names.get(lab, lab)} | {strat} | {row['pupil_fill']:.3f} | {row['na_effective']:.3f} | "
                  f"{row['mtf_live_sagittal']:.3f}/{row['mtf_live_tangential']:.3f} | "
                  f"{row['mtf_live_diffraction_sagittal']:.3f}/{row['mtf_live_diffraction_tangential']:.3f} | "
                  f"{row['zernike_condition']:.1e} |")

print("\n### Validation candidates, chief_ray (fields 0/0.3/0.5/0.7)\n")
print("| Candidate | wl nm | field | fill | NA_eff | MTF S/T | diffraction S/T |")
print("|---|---:|---:|---:|---:|---|---|")
for lab in ("ep_emb2_opt2", "ep_emb5_opt2", "us_ex3_field08_bfpolish"):
    c = by[lab]
    m = rowmap(c)
    for wl in (0.55, 0.588):
        for f in (0.0, 0.3, 0.5, 0.7):
            row = m.get(("chief_ray", wl, round(f, 2)))
            if row is None:
                continue
            if "error" in row:
                print(f"| {names.get(lab, lab)} | {wl*1000:.0f} | {f:.1f} | n/a | n/a | n/a ({row['error']}) | n/a |")
            else:
                print(f"| {names.get(lab, lab)} | {wl*1000:.0f} | {f:.1f} | {row['pupil_fill']:.3f} | "
                      f"{row['na_effective']:.3f} | {row['mtf_live_sagittal']:.3f}/{row['mtf_live_tangential']:.3f} | "
                      f"{row['mtf_live_diffraction_sagittal']:.3f}/{row['mtf_live_diffraction_tangential']:.3f} |")

# exact on-axis validation numbers
print("\n### Exact on-axis validation (125 lp/mm)\n")
for lab in ("ep_emb2_opt2", "ep_emb5_opt2", "us_ex3_field08"):
    m = rowmap(by[lab])
    for wl in (0.55, 0.588):
        row = m.get(("chief_ray", wl, 0.0))
        print(lab, wl * 1000, "S", row["mtf_live_sagittal"], "T", row["mtf_live_tangential"],
              "diff", row["mtf_live_diffraction_sagittal"])
