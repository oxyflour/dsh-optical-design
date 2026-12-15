"""Stop-approximation exploration for US11635587B2 Ex1.

1. stop approximated at S1/L1 (the 14-surface IR used by the engine)
2. faithful front stop represented by a near-air plane-parallel window
   (16 surfaces; 7 powered lenses + 1 zero-power window, lens_count=8)
3. diagnostic-only stop behind the L1 front vertex (inside L1), which cannot be
   represented by the current 14-surface IR because stop_surface must be 1.

The first two are evaluated with the normal harness.  The third only checks the
chief ray at field 1.0 to test whether the sign of the patent's negative d
could be the intended meaning.
"""
from __future__ import annotations

import json
import math
import pathlib

import numpy as np

import us_patent_lib as L
from optiland import optic
from optiland.materials.abbe import AbbeMaterial
from optiland.physical_apertures.radial import RadialAperture
import optiland.backend as be

HERE = pathlib.Path(__file__).resolve().parent
RESULTS = HERE / "results"
RESULTS.mkdir(exist_ok=True)


def stop_behind_model(lens):
    """Custom 17-surface optic with a plane stop inside L1 at |d| from L1 front."""
    ss = lens["surfaces"]
    d_off = abs(L.example(1)["stop_printed_d_mm"]) * (L.F_TARGET / L.example(1)["f_mm"])
    big = 6.0
    be.set_backend("numpy")
    o = optic.Optic()
    o.surfaces.add(index=0, radius=math.inf, thickness=math.inf)
    mat = ss[0]["material_after"]
    o.surfaces.add(index=1, radius=(1 / ss[0]["curvature"]) if ss[0]["curvature"] else math.inf,
                   thickness=d_off, material=AbbeMaterial(mat["nd"], mat["vd"]),
                   surface_type="even_asphere", conic=ss[0]["conic"],
                   coefficients=[0.0] + ss[0]["asphere"],
                   aperture=RadialAperture(big))
    o.surfaces.add(index=2, radius=math.inf, thickness=ss[0]["thickness_mm"] - d_off,
                   is_stop=True, material=AbbeMaterial(mat["nd"], mat["vd"]),
                   surface_type="standard", aperture=RadialAperture(big))
    for j, s0 in enumerate(ss[1:], 3):
        m = s0["material_after"]
        material = "air" if m == "AIR" else AbbeMaterial(m["nd"], m["vd"])
        o.surfaces.add(index=j, radius=(1 / s0["curvature"]) if s0["curvature"] else math.inf,
                       thickness=s0["thickness_mm"], material=material,
                       surface_type="even_asphere", conic=s0["conic"],
                       coefficients=[0.0] + s0["asphere"],
                       aperture=RadialAperture(big))
    o.surfaces.add(index=len(ss) + 2)
    o.set_aperture(aperture_type="EPD", value=lens["epd_mm"])
    o.fields.set_type("angle")
    for f in (0, .3, .5, .7, .8, 1):
        o.fields.add(y=f * lens["fov_deg"] / 2)
    o.wavelengths.add(value=0.5876, is_primary=True)
    return o, d_off


def main():
    out = {}
    ex1 = L.example(1)
    for scheme in ["onaxis", "field08"]:
        lens, info = L.scaled_lens(ex1, ca_scheme=scheme, stop_plate=True)
        ev = L.evaluate(lens, do_engine=True, do_custom=True, do_mtf=True)
        name = f"stop-window-ex1-{scheme}"
        (RESULTS / f"{name}.json").write_text(
            json.dumps({"info": info, "evaluation": ev}, indent=2,
                       ensure_ascii=False), encoding="utf8")
        out[name] = L.compact_eval(ev)
        print(name, json.dumps(out[name], ensure_ascii=False, default=str)[:500])

    lens, info = L.scaled_lens(ex1, ca_scheme="field08", stop_plate=False)
    o, d_off = stop_behind_model(lens)
    o.trace_generic(0.0, 1.0, 0.0, 0.0, 0.5876)
    y = np.asarray(o.surfaces.y, dtype=float)[:, 0]
    M = np.asarray(o.surfaces.M, dtype=float)[:, 0]
    N = np.asarray(o.surfaces.N, dtype=float)[:, 0]
    first_y = next((i for i in range(len(y)) if not np.isfinite(y[i])), None)
    first_dir = next((i for i in range(len(M))
                      if not np.isfinite(M[i]) or not np.isfinite(N[i])), None)
    out["stop_behind_L1_chief_diagnostic"] = {
        "offset_from_L1_front_mm": d_off,
        "first_nonfinite_y_index": first_y,
        "first_nonfinite_direction_index": first_dir,
        "chief_y_per_surface": [None if not np.isfinite(v) else round(float(v), 4)
                                for v in y],
        "note": "index 0=object,1=L1 front,2=stop,3..15=rest,16=image",
    }
    print("stop behind L1: first y failure", first_y, "direction", first_dir,
          "chief y at S11/index11", round(float(y[11]), 4) if np.isfinite(y[11]) else None)
    (RESULTS / "stop-exploration.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False, default=str), encoding="utf8")


if __name__ == "__main__":
    main()
