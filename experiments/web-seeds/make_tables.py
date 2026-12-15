import json
import pathlib

raw = json.loads(
    pathlib.Path("experiments/web-seeds/raw/cn114721126a-emb2.json").read_text(encoding="utf8")
)
print("| S | name | R (mm) | t (mm) | nd | vd | focal (mm) |")
print("|---|---|---:|---:|---:|---:|---:|")
for r in raw["surface_data"]:
    print(
        f"| {r['surface']} | {r['name']} | {r['radius_mm']} | {r['thickness_mm']} | "
        f"{r.get('nd','')} | {r.get('vd','')} | {r.get('focal_mm','')} |"
    )
print()
print("| S | K | A4 | A6 | A8 | A10 | A12 | A14 | A16 | A18 | A20 |")
print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for i in range(1, 15):
    k = raw["asphere"]["k"][str(i)]
    a = [raw["asphere"][f"A{o}"][str(i)] for o in range(4, 21, 2)]
    print("| " + str(i) + " | " + str(k) + " | " + " | ".join(str(x) for x in a) + " |")
