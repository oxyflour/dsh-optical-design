"""Write the adapted standalone candidate JSON (not imported into the library)."""
from __future__ import annotations

import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_ep4546026 as B  # noqa: E402

SCALE = 5.52 / 6.899582333421236
STOP_SEMI = 5.52 / 1.85 / 2.0
IMAGE_SHIFT = 0.085


def main():
    rows = []
    for r in B.RAW["surfaces"]:
        sid = r["id"]
        rec = {
            "patent_surface": sid,
            "label": r["label"],
            "type": r["type"],
            "radius_unscaled_mm": r["R"],
            "thickness_unscaled_mm": r["t"],
            "aperture_radius_unscaled_mm": r["ap"],
            "radius_scaled_mm": None if r["R"] is None else r["R"] * SCALE,
            "thickness_scaled_mm": None if r["t"] is None else r["t"] * SCALE,
            "aperture_radius_scaled_mm": r["ap"] * SCALE,
            "nd": r["nd"],
            "vd": r["vd"],
        }
        if sid == 1:
            rec["is_stop"] = True
            rec["stop_semidiameter_target_mm"] = STOP_SEMI
            rec["aperture_radius_scaled_mm"] = STOP_SEMI
            rec["thickness_scaled_mm"] = B.STOP_OFFSET * SCALE
            rec["note"] = "front aperture stop, 0.908 mm before L1 (patent A.S)"
        if sid == 20:
            rec["thickness_scaled_mm"] = r["t"] * SCALE + IMAGE_SHIFT
            rec["note"] = "filter rear to image; +0.085 mm to best focus"
        if sid == 21:
            rec["aperture_radius_scaled_mm"] = r["ap"] * SCALE
            rec["note"] = "image plane; no physical aperture used in evaluation"
        if str(sid) in B.RAW["aspheres"]:
            asp = B.RAW["aspheres"][str(sid)]
            q = [asp.get(f"A{n}", 0.0) for n in range(4, 21, 2)]
            even = B.qcon_even_for(sid)
            rec.update({
                "surface_shape": "Qcon (QT1), k=0",
                "R_norm_mm": asp["R_norm"],
                "Qcon_a0_to_a8": q,
                "even_asphere_A4_to_A20_scaled": [
                    c * SCALE ** (1 - (4 + 2 * k)) for k, c in enumerate(even)
                ],
                "conic": 0.0,
            })
        else:
            rec["surface_shape"] = "plane"
        rows.append(rec)

    out = {
        "name": "7P EP4546026A2 adapted (standalone, NOT imported)",
        "tag": "search-recent-ep4546026a2 (reserved; not imported)",
        "source": {
            "publication": "EP4546026A2",
            "family": [
                "EP4546026A3", "WO2021033047A1", "US12585090B2 (granted 2026-03-24)",
            ],
            "title": "Low total track length for large sensor format",
            "assignee": "Corephotonics Ltd",
            "priority_date": "2019-08-21",
            "publication_date": "2025-04-30",
            "url": "https://patents.google.com/patent/EP4546026A2/en",
            "pdf": "https://patentimages.storage.googleapis.com/3c/63/90/5273007efc02a0/EP4546026A2.pdf",
            "description": (
                "Corephotonics 7P Q-type design, patent Table 1/2 (EFL 6.75, F# 1.80, "
                "HFOV 41.0, sensor diagonal 12 mm, TTL 7.302 mm from L1 front to image; "
                "front stop 0.908 mm before L1). Adapted by uniform scale "
                f"{SCALE:.9f} to EFL 5.52 mm and stop radius {STOP_SEMI:.9f} mm for "
                "target F/1.85; clear apertures are the patent Table 1 aperture radii; "
                "internal stop/baffle planes S8/S9/S12 are kept. Qcon coefficients "
                "A4..A20 are mapped to a0..a8 and converted exactly to even aspheres "
                "(k=0, no k column in the patent); the L7 front (S17) Qcon sag matches "
                "Table 3A, while the L7 rear (S18) Table 2 coefficients do not reproduce "
                "Table 3A (max ~0.1 mm at the edge) -- an unresolved patent-table "
                "inconsistency. Model-paraxial EFL at 587.6 nm is 6.900 mm vs patent "
                "6.75 mm (+2.2%, rounded indices); the tabulated image plane is about "
                "+0.085 mm short of best focus at 550/588 nm (filter focus-shift / "
                "focus-convention effect); both planes were evaluated. HFOV 41.0 vs "
                "target 42.5 and image height ~6.0 mm (SDL 12 mm) vs target 5.16 mm "
                "after scaling are mismatches; the design does not cover the target "
                "image circle at the target field. Not imported: live MTF is far below "
                "the current best EP5 liveopt at every target field."
            ),
        },
        "target_adaptation": {
            "scale": SCALE,
            "efl_target_mm": 5.52,
            "fno_target": 1.85,
            "hfov_target_deg": 42.5,
            "stop_semidiameter_mm": STOP_SEMI,
            "image_air_shift_mm_for_best_focus": IMAGE_SHIFT,
            "oriented_to_patent_fields": False,
            "evaluated_fields_normalized_to_target_42p5": [0.0, 0.3, 0.5, 0.8],
            "reference_wavelength_um": 0.5876,
        },
        "model_checks": {
            "qcon_s17_sag_vs_table3a": {
                "0.34_ap_radius": [-0.4609, -0.461],
                "0.5_ap_radius": [-0.9920, -0.992],
                "0.68_ap_radius": [-1.4318, -1.4317],
                "0.85_ap_radius": [-1.5966, -1.5964],
            },
            "qcon_s18_sag_vs_table3a": (
                "Table 2 S18 gives -1.62 mm at r=4.74 mm vs Table 3A rear sag "
                "-1.4817 mm; a free fit suggests a slightly different rear-surface "
                "version or an unlisted conic/normalization. Using a sag-table fit "
                "instead of Table 2 changed the best on-axis 550 nm MTF from 0.632 "
                "to 0.603, i.e. the exclusion is not sensitive to it."
            ),
            "first_order_native": {"efl_mm_587p6": 6.8996, "fno_at_stop_1p88": 1.835},
            "first_order_adapted": {"efl_mm_587p6": 5.5202, "fno": 1.8501},
            "ttl_mm_l1_to_image_best_focus": 5.92695,
            "ttl_mm_stop_to_image_best_focus": 6.65340,
        },
        "surfaces": rows,
        "evaluation_summary": {
            "live_mtf_125lpmm_best_focus": {
                "550nm": {
                    "0.0F": [0.631, 0.631, 1.000, "chief_ray"],
                    "0.3F": [0.503, 0.273, 0.838, "chief_ray"],
                    "0.5F": [0.275, 0.291, 0.711, "chief_ray"],
                    "0.8F": [0.426, 0.155, 0.449, "centroid; chief_ray blocked at S14"],
                },
                "588nm": {
                    "0.0F": [0.705, 0.705, 1.000, "chief_ray"],
                    "0.3F": [0.572, 0.339, 0.835, "chief_ray"],
                    "0.5F": [0.310, 0.290, 0.711, "chief_ray"],
                    "0.8F": [0.429, 0.152, 0.441, "centroid; chief_ray blocked at S14"],
                },
            },
            "comparison": (
                "EP5 liveopt reference (same live_mtf/robust-intersection pipeline): "
                "550 nm 0F 0.835; 0.3F 0.726/0.662; 0.5F 0.753/0.712; "
                "0.8F 0.505/0.216 (fill 0.227). EP4546026A2 is worse at all fields "
                "and all tested wavelengths."
            ),
            "not_imported": True,
        },
    }
    path = HERE / "candidates" / "ep4546026a2-adapted-standalone.json"
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
    print("wrote", path)


if __name__ == "__main__":
    main()
