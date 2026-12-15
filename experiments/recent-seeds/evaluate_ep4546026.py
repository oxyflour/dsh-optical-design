"""Evaluate EP4546026A2 (Corephotonics) at target EFL 5.52 mm / F1.85 / HFOV 42.5.

Uses the faithful standalone model in build_ep4546026.py:
  * front stop 0.908 mm before L1, clear semi-diameters from Table 1,
  * internal stop/baffle planes S8/S9/S12 as clear-aperture planes,
  * real 0.21 mm IR filter (nd=1.52, vd=64.2),
  * Q-type (Qcon) aspheres converted exactly to even aspheres (k=0),
  * live-pupil MTF via experiments/modeling/live_mtf.py + robust
    even-asphere intersection.

The tabulated image plane is ~0.085 mm short of best focus at 550/588 nm
(consistent with the filter focus shift / focus convention); both the
as-tabulated and refocused evaluations are recorded.
"""
from __future__ import annotations

import json
import pathlib
import sys
import time

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in (ROOT / "engine", ROOT / "experiments" / "modeling",
          ROOT / "experiments" / "optimizer"):
    sys.path.insert(0, str(p))

import build_ep4546026 as B  # noqa: E402
import live_mtf as L  # noqa: E402

TARGET_EFL = 5.52
TARGET_FNO = 1.85
TARGET_HFOV = 42.5
TARGET_FIELDS = (0.0, 0.3, 0.5, 0.8)
WAVELENGTHS = (0.55, 0.588)
BEST_SHIFT = 0.085  # mm, scaled; from on-axis focus scan at both wavelengths


def first_order(optic):
    from optiland.optimization.operand.ray import RayOperand
    out = {
        "efl_mm": B.scalar(optic.paraxial.f2()),
        "fno": B.scalar(optic.paraxial.FNO()),
        "epd_mm": B.scalar(optic.paraxial.EPD()),
    }
    image_index = len(optic.surfaces) - 1
    rows = {}
    for f in (0.0, 0.3, 0.5, 0.8, 1.0):
        try:
            y = abs(B.scalar(RayOperand.y_intercept(
                optic, image_index, 0.0, f, 0.0, 0.0, 0.588)))
            if np.isfinite(y):
                rows[str(f)] = y
            else:
                rows[str(f)] = "non-finite (chief ray clipped)"
        except Exception as exc:  # noqa: BLE001
            rows[str(f)] = f"ERR {type(exc).__name__}: {exc}"
    out["image_height_mm_at_0.588"] = rows
    return out


def eval_rows(optic, label, fields=TARGET_FIELDS, wavelengths=WAVELENGTHS):
    rows = []
    for wl in wavelengths:
        for f in fields:
            base = {
                "label": label,
                "field": f,
                "field_angle_deg": f * TARGET_HFOV,
                "wavelength_um": wl,
                "field_definition": "normalized to target HFOV 42.5 deg",
            }
            rec = None
            for strategy in ("chief_ray", "centroid", "best_fit"):
                try:
                    row = L.live_mtf_field(
                        optic, field=f, wavelength_um=wl,
                        frequency_lp_mm=125.0, num_rays=32,
                        strategy=strategy)
                    row["strategy"] = strategy
                    rec = row
                    # Use the first successful strategy.  best_fit is a
                    # re-focusing diagnostic fallback, so it is only reached
                    # if both chief_ray and centroid fail.
                    break
                except Exception as exc:  # noqa: BLE001
                    rec = {"strategy": strategy,
                           "error": f"{type(exc).__name__}: {exc}"}
            base.update({k: v for k, v in (rec or {}).items()
                         if k not in ("field", "wavelength_um", "strategy")})
            base["strategy_used"] = (rec or {}).get("strategy")
            rows.append(base)
            print(label, f"wl={wl} f={f}",
                  "strategy=", base.get("strategy_used"),
                  "fill=", base.get("pupil_fill"),
                  "S/T=", base.get("mtf_live_sagittal"),
                  base.get("mtf_live_tangential"),
                  "err=", base.get("error"), flush=True)
    return rows


def main():
    s = TARGET_EFL / 6.899582333421236  # model paraxial EFL at 587.6 nm
    stop_semi = TARGET_EFL / TARGET_FNO / 2.0
    out = {
        "candidate": "EP4546026A2 (Corephotonics)",
        "target": {
            "efl_mm": TARGET_EFL, "fno": TARGET_FNO,
            "hfov_deg": TARGET_HFOV, "fields": list(TARGET_FIELDS),
        },
        "scale": s,
        "stop_semidiameter_mm": stop_semi,
        "model": "faithful standalone Optiland model; see build_ep4546026.py",
        "rows": [],
    }
    # First-order with d-line primary.
    o = B.build_optic(s, stop_semidiameter=stop_semi, hfov_deg=TARGET_HFOV,
                      wavelengths=(0.588, 0.55), robust=True,
                      image_air_shift_mm=BEST_SHIFT)
    out["first_order_best_focus"] = first_order(o)
    out["ttl_mm_l1_to_image"] = (
        sum(r["t"] for r in B.RAW["surfaces"] if 2 <= r["id"] <= 20) * s
        + BEST_SHIFT)
    out["ttl_mm_stop_to_image"] = (
        B.STOP_OFFSET * s
        + sum(r["t"] for r in B.RAW["surfaces"] if 2 <= r["id"] <= 20) * s
        + BEST_SHIFT)
    out["clear_semidiameters_mm_scaled"] = [
        {"patent_surface": r["id"], "ap_scaled": r["ap"] * s}
        for r in B.RAW["surfaces"]
    ]
    # As-tabulated image plane (shift 0).
    o0 = B.build_optic(s, stop_semidiameter=stop_semi, hfov_deg=TARGET_HFOV,
                       wavelengths=(0.588, 0.55), robust=True,
                       image_air_shift_mm=0.0)
    out["first_order_as_tabulated"] = first_order(o0)
    out["rows"].extend(eval_rows(o0, "as_tabulated_image_plane"))
    # Refocused.
    out["rows"].extend(eval_rows(o, "best_focus_shift_0.085mm"))
    # Native F/# (1.80) at target fields, best focus, for context.
    o18 = B.build_optic(s, stop_semidiameter=TARGET_EFL / 1.80 / 2.0,
                        hfov_deg=TARGET_HFOV, wavelengths=(0.588, 0.55),
                        robust=True, image_air_shift_mm=BEST_SHIFT)
    out["rows"].extend(eval_rows(o18, "best_focus_native_F1.80"))
    out_path = HERE / "results" / "ep4546026_target_live.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False),
                        encoding="utf8")
    print("wrote", out_path, flush=True)


if __name__ == "__main__":
    main()
