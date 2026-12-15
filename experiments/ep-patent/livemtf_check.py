"""Independent check of the live-pupil MTF for EP2/EP5 anchor/opt2/liveopt
candidates using the modeling team's live_mtf.py (read-only).  Writes
livemtf_check.json in experiments/ep-patent/.
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "modeling"))
sys.path.insert(0, str(ROOT.parent.parent / "engine"))
import live_mtf  # noqa: E402
import ir_lab  # noqa: E402
from model import validate, geometry  # noqa: E402

CANDIDATES = {
    "ep2_anchor": ROOT / "candidates" / "ep4148478b1-emb2-anchor.json",
    "ep5_anchor": ROOT / "candidates" / "ep4148478b1-emb5-anchor.json",
    "ep2_opt2": ROOT / "candidates" / "ep4148478b1-emb2-opt2.json",
    "ep5_opt2": ROOT / "candidates" / "ep4148478b1-emb5-opt2.json",
    "ep2_liveopt": ROOT / "candidates" / "ep4148478b1-emb2-liveopt.json",
    "ep5_liveopt": ROOT / "candidates" / "ep4148478b1-emb5-liveopt.json",
}
FIELDS = [0.0, 0.3, 0.5, 0.8]
WAVELENGTHS = [0.55, 0.588]


def main():
    out = []
    for name, path in CANDIDATES.items():
        if not path.exists():
            continue
        lens = json.loads(path.read_text(encoding="utf8"))
        entry = {"name": name, "file": path.name}
        try:
            validate(lens)
            g = geometry(lens)
            entry["geometry"] = {"valid": g["valid"], "min_gap_mm": g["min_gap_mm"]}
        except Exception as exc:  # noqa: BLE001
            entry["geometry"] = {"error": f"{type(exc).__name__}: {exc}"}
        try:
            o = ir_lab.lens_to_optic(lens, 0.588)
            entry["first_order"] = {"efl_mm": float(o.paraxial.f2()),
                                    "f_number": float(o.paraxial.FNO()),
                                    "ttl_mm": sum(s["thickness_mm"] for s in lens["surfaces"]),
                                    "epd_mm": lens["epd_mm"],
                                    "semi_s1": lens["surfaces"][0]["semi_diameter_mm"]}
        except Exception as exc:  # noqa: BLE001
            entry["first_order"] = {"error": f"{type(exc).__name__}: {exc}"}
        optic = live_mtf.build_optic(lens)
        optic.ray_tracer.set_aiming("robust")
        entry["rows"] = []
        for strat in ("chief_ray", "centroid", "best_fit"):
            for wl in WAVELENGTHS:
                for f in FIELDS:
                    try:
                        row = live_mtf.live_mtf_field(
                            optic, field=f, wavelength_um=wl, frequency_lp_mm=125.0,
                            num_rays=32, strategy=strat)
                    except Exception as exc:  # noqa: BLE001
                        row = {"field": f, "wavelength_um": wl, "strategy": strat,
                               "error": f"{type(exc).__name__}: {exc}"}
                    row = dict(row)
                    row["field"] = f
                    row["wavelength_um"] = wl
                    row["strategy"] = strat
                    entry["rows"].append(row)
        out.append(entry)
        # compact summary (chief_ray 0.55)
        for f in FIELDS:
            row = next((r for r in entry["rows"] if r.get("strategy") == "chief_ray"
                        and r.get("wavelength_um") == 0.55 and r.get("field") == f), None)
            if row is None:
                continue
            if row.get("error"):
                print(name, "f", f, "ERROR", row.get("error"), "fill", row.get("pupil_fill"))
            else:
                print(name, "f", f, "fill", row.get("pupil_fill"),
                      "S/T", row.get("mtf_live_sagittal"), row.get("mtf_live_tangential"))
    (ROOT / "livemtf_check.json").write_text(json.dumps(out, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
