"""List optimizer logs and their primary outcome (helper for the report)."""
import glob
import json
import os
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
rows = []
for p in sorted(glob.glob(str(root / "logs" / "*.log.json"))):
    try:
        d = json.loads(Path(p).read_text(encoding="utf8"))
    except Exception:
        continue
    name = d.get("name", os.path.basename(p))
    fe = d.get("final_eval_055") or d.get("final_eval") or {}
    mtf = {m["field"]: m for m in fe.get("mtf", [])}
    axis = mtf.get(0.0, {})
    rows.append((name, d.get("seed"), d.get("varset"), d.get("mode"),
                 d.get("wavelength_optimized", 0.588), d.get("n_variables"),
                 d.get("evaluations"), d.get("initial_merit"), d.get("best_merit"),
                 axis.get("sagittal") if axis else None))
for r in sorted(rows):
    print(f"{r[0]:36s} seed={str(r[1])[:32]:32s} vars={str(r[2]):18s} mode={str(r[3]):5s} "
          f"wl={str(r[4]):5s} nv={str(r[5]):>3s} evals={str(r[6]):>4s} "
          f"merit={float(r[7] or 0):10.1f}->{float(r[8] or 0):10.1f} axisS={r[9]}")
