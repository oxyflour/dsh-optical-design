"""Baseline diagnosis for 7P seeds: engine analysis + ray-level NaN origins.

Run from repository root:
  python experiments/optimizer/diagnose.py
Does not modify engine/, examples/, or the service.
"""
import sys, json, pathlib, math, traceback

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

import numpy as np
from model import validate, geometry
from backends import analyze, settings_normalize

SEEDS = {
    "7p-seed": ROOT / "examples/7p-seed.json",
    "us11635587b2-ex1": ROOT / "examples/7p-us11635587b2-ex1-seed.json",
    "ep4148478b1-emb2": ROOT / "examples/7p-ep4148478b1-emb2-seed.json",
}
SETTINGS = settings_normalize({"device": "cpu", "pixel_pitch_um": 1.0, "wavelength_um": 0.588, "pupil_grid": 32, "curve": False})
TARGET = json.loads((ROOT / "examples/7p-target.json").read_text(encoding="utf8"))


def build_engine_optic(lens):
    # Replicates OptilandBackend.build without changing engine code.
    from optiland import optic
    from optiland.materials.abbe import AbbeMaterial
    from optiland.physical_apertures.radial import RadialAperture
    import optiland.backend as be
    be.set_backend("numpy")
    o = optic.Optic()
    o.surfaces.add(index=0, radius=math.inf, thickness=math.inf)
    for i, s in enumerate(lens["surfaces"], 1):
        m = s["material_after"]
        material = "air" if m == "AIR" else AbbeMaterial(m["nd"], m["vd"])
        o.surfaces.add(index=i, radius=1 / s["curvature"] if s["curvature"] else math.inf,
                       thickness=s["thickness_mm"], material=material,
                       is_stop=i == lens["stop_surface"], surface_type="even_asphere",
                       conic=s["conic"], coefficients=[0.0] + s["asphere"],
                       aperture=RadialAperture(s["semi_diameter_mm"]))
    o.surfaces.add(index=len(lens["surfaces"]) + 1)
    o.set_aperture(aperture_type="EPD", value=lens["epd_mm"])
    o.fields.set_type("angle")
    for f in (0, .3, .5, .7, 1):
        o.fields.add(y=f * lens["fov_deg"] / 2)
    o.wavelengths.add(value=SETTINGS["wavelength_um"], is_primary=True)
    return o


def ray_stats(o, field, n_rays=5, wl=0.588):
    """Trace and report valid-ray fraction plus where NaNs first appear."""
    try:
        o.trace(0, field, wl, n_rays, "hexapolar")
    except Exception as e:
        return {"error": repr(e)}
    out = {}
    n_s = len(o.surfaces)
    for sidx in range(n_s):
        x = np.asarray(o.surfaces.x[sidx, :])
        y = np.asarray(o.surfaces.y[sidx, :])
        nan = np.isnan(x) | np.isnan(y)
        out[str(sidx)] = {"nan": int(nan.sum()), "total": int(x.size),
                          "y_absmax": None if nan.all() or not len(y) else float(np.nanmax(np.abs(y)))}
    return out


def main():
    print(json.dumps({"target": {k: TARGET[k] for k in ("efl_mm", "f_number", "image_height_mm", "ttl_mm", "mtf")}}, ensure_ascii=False))
    for name, path in SEEDS.items():
        lens = json.loads(path.read_text(encoding="utf8"))
        validate(lens)
        g = geometry(lens)
        print("\n===", name, "===")
        print("seed geometry:", {"ttl": g["ttl_mm"], "min_gap": g["min_gap_mm"], "valid": g["valid"]})
        for mode in ("first_order", "spot", "mtf"):
            try:
                m = analyze(lens, "optiland", SETTINGS, mode, [0, .3, .5, .8] if mode == "mtf" else None)
                if mode == "first_order":
                    print("first_order:", {k: m[k] for k in ("efl_mm", "f_number", "ttl_mm", "paraxial_focus_offset_mm")})
                elif mode == "spot":
                    print("spot:", [(r["field"], round(r["rms_um"], 2)) for r in m["spot_um"]], "IH", m["image_height_real_mm"])
                else:
                    print("mtf:", [(r["field"], round(r["frequency_lp_mm"], 1), round(r["sagittal"], 3), round(r["tangential"], 3)) for r in m["mtf"]], "IH", m["image_height_real_mm"])
            except Exception as e:
                print(f"{mode}: ERROR {type(e).__name__}: {e}")
        o = build_engine_optic(lens)
        # Check first-order in this replication.
        try:
            print("repl efl/fno:", float(o.paraxial.f2()), float(o.paraxial.FNO()))
        except Exception as e:
            print("repl first-order error:", repr(e))
        for f in (0, .3, .5, .7, 1):
            st = ray_stats(o, f)
            if "error" in st:
                print(f"ray f={f}: {st}")
            else:
                first_nan = next((k for k, v in st.items() if v["nan"] > 0), None)
                print(f"ray f={f}: first_nan_surface={first_nan}",
                      {k: (v["nan"], v["total"], None if v['y_absmax'] is None else round(v['y_absmax'], 3)) for k, v in st.items() if v["nan"] > 0 or k in ("1", "2", str(len(lens['surfaces'])))})


if __name__ == "__main__":
    main()
