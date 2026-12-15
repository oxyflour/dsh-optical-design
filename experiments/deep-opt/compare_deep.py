"""Summarize deep-opt candidate logs and target-comparable chief_ray gaps.

Reads completed logs under experiments/deep-opt/logs/*.log.json and the
baseline 421c validation log. Values are from each run's final 32x32 validation
(chief_ray unless the log says otherwise); centroid is deliberately not used
for target deficits.
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
TARGET = json.loads((ROOT / "examples" / "7p-target.json").read_text(encoding="utf8"))
TARGET_MTF = {float(x["field"]): float(x["minimum"]) for x in TARGET["mtf"]}
BASE = ROOT / "experiments" / "optimizer" / "logs" / "live_mtf_421c_validate.json"
LOGS = ROOT / "experiments" / "deep-opt" / "logs"


def rows_by_field(rows, wavelength="0.55", strategy="chief_ray"):
    out = {}
    for r in rows:
        if str(r.get("wavelength_um", wavelength)) in (str(wavelength),) and r.get("strategy") == strategy:
            out[float(r["field"])] = r
    return out


def deficit(rows):
    total = 0.0
    details = {}
    for f, tmin in TARGET_MTF.items():
        r = rows.get(f)
        if not r or r.get("mtf_live_sagittal") is None:
            details[f] = (None, None, 0.0, 10.0)
            total += 100.0
            continue
        s = float(r["mtf_live_sagittal"])
        t = float(r["mtf_live_tangential"])
        fill = float(r.get("pupil_fill", 0.0))
        d = max(0.0, tmin - min(s, t))
        # squared minimum-MTF deficit plus a strong fill penalty
        term = d * d + max(0.0, 1.0 - fill) ** 2
        total += term
        details[f] = (s, t, fill, d)
    return total, details


def fmt(rows, label):
    total, details = deficit(rows)
    print(f"{label}: min-MTF/fill score={total:.6f}")
    for f in sorted(details):
        s, t, fill, d = details[f]
        if s is None:
            print(f"  {f:.1f}F: not scored")
        else:
            print(f"  {f:.1f}F: S/T={s:.4f}/{t:.4f} fill={fill:.4f} gap(min)={d:.4f}")
    return total


def main():
    base = json.loads(BASE.read_text(encoding="utf8"))[0]
    base_rows = {}
    for wl in ("0.55", "0.588"):
        base_rows[wl] = rows_by_field(base["our_optic"][wl], wl, "chief_ray")
    print("BASELINE 421c95467ae64df1")
    base550 = fmt(base_rows["0.55"], " 550nm chief")
    fmt(base_rows["0.588"], " 588nm chief")
    for p in sorted(LOGS.glob("*.log.json")):
        d = json.loads(p.read_text(encoding="utf8"))
        rows = d.get("final_live_mtf", {})
        print("\n" + "=" * 80)
        print(p.name, "| vars", d.get("n_variables"), "| max_nfev", d.get("max_nfev"),
              "| evals", d.get("evaluations"), "| merit", d.get("initial_merit"), "->", d.get("best_merit"))
        print("first_order:", d.get("final_first_order"))
        print("geometry:", d.get("final_geometry"))
        score = None
        if rows:
            r550 = rows_by_field(rows.get("0.55", []), "0.55", "chief_ray")
            score = fmt(r550, " 550nm chief")
            if rows.get("0.588"):
                r588 = rows_by_field(rows["0.588"], "0.588", "chief_ray")
                fmt(r588, " 588nm chief")
        if score is not None:
            print(f"  min-MTF score vs baseline: {score - base550:+.6f}")


if __name__ == "__main__":
    main()
