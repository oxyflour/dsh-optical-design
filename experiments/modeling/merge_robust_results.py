"""Merge robust-solver 0.8F rows into live_mtf_results.json.

Fields 0.0-0.7F remain the standard engine solver (engine robust aimer,
standard EvenAsphere).  Field 0.8F is replaced by the optimizer stop-surface
aimer + vectorized robust-intersection result for every candidate; the
standard-solver 0.8F rows remain available in live_mtf_robust_0p8.json for
the before/after comparison.
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
main_path = ROOT / "experiments/modeling/live_mtf_results.json"
rob_path = ROOT / "experiments/modeling/live_mtf_robust_0p8.json"
main = json.loads(main_path.read_text(encoding="utf8"))
rob = json.loads(rob_path.read_text(encoding="utf8"))
rob_by_label = {c["label"]: c for c in rob}

for rec in main:
    label = rec.get("label")
    new_rows = []
    for row in rec["rows"]:
        if abs(float(row.get("field", 0.0)) - 0.8) < 1e-9:
            continue
        row["solver"] = "standard_engine_robust_aimer"
        new_rows.append(row)
    entry = rob_by_label.get(label)
    if entry is not None:
        for wl_key in ("0.55", "0.588"):
            for row in entry["configs"]["robust_stop"][wl_key]:
                row = dict(row)
                row["solver"] = "robust_stop_aimer_robust_intersection"
                new_rows.append(row)
        rec["robust_0p8_note"] = (
            "0.8F rows use the optimizer stop-surface aimer + vectorized robust "
            "intersection fallback; fields 0.0-0.7F are standard engine solver. "
            "Standard-solver 0.8F rows and trace-valid comparison are in "
            "live_mtf_robust_0p8.json."
        )
    else:
        rec["robust_0p8_note"] = "no robust 0.8F entry found"
    rec["rows"] = new_rows

main_path.write_text(json.dumps(main, indent=2, ensure_ascii=False), encoding="utf8")
print("wrote", main_path)
