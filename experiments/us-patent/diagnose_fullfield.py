"""Document exactly where the field-1.0 chief ray fails for each example.

The engine's spot/MTF modes call RayOperand.y_intercept(... Hy=1 ...) first and
raise `non-finite optical result` before computing any MTF.  This script traces
that chief ray and records the first surface with a non-finite y or direction
cosine.  It also records the chief-ray height relative to the 'field08' clear
semi-diameter.
"""
from __future__ import annotations

import json
import pathlib

import numpy as np

import us_patent_lib as L

HERE = pathlib.Path(__file__).resolve().parent
RESULTS = HERE / "results"
RESULTS.mkdir(exist_ok=True)


def main():
    out = []
    for ex in L.EXAMPLES:
        rec = {"example": ex["index"]}
        for scheme in ["onaxis", "field08"]:
            lens, info = L.scaled_lens(ex, ca_scheme=scheme)
            o = L.optic_for(lens)
            o.trace_generic(0.0, 1.0, 0.0, 0.0, L.SETTINGS["wavelength_um"])
            y = np.asarray(o.surfaces.y, dtype=float)[:, 0]
            M = np.asarray(o.surfaces.M, dtype=float)[:, 0]
            N = np.asarray(o.surfaces.N, dtype=float)[:, 0]
            first_y = next((i for i in range(len(y)) if not np.isfinite(y[i])), None)
            first_dir = next((i for i in range(len(M))
                              if not np.isfinite(M[i]) or not np.isfinite(N[i])), None)
            # 0=object, 1..14=S1..S14, 15=image
            cas = [s["semi_diameter_mm"] for s in lens["surfaces"]]
            n = len(cas)
            info2 = {
                "scheme": scheme,
                "first_nonfinite_y_index": first_y,
                "first_nonfinite_direction_index": first_dir,
                "last_finite_surface": (max(i for i in range(len(y)) if np.isfinite(y[i]))
                                        if first_y is not None else None),
                "chief_y_per_surface": [None if not np.isfinite(v) else round(float(v), 4)
                                        for v in y],
                "clear_semi_diameters": [round(v, 4) for v in cas],
            }
            if first_y is not None:
                prev = first_y - 1
                if 1 <= prev <= n:
                    info2["surface_before_failure"] = f"S{prev}"
                    info2["chief_y_before_failure_mm"] = round(float(y[prev]), 4)
                    info2["ca_mm_at_surface_before_failure"] = round(cas[prev - 1], 4)
                    info2["chief_over_ca"] = round(float(y[prev]) / cas[prev - 1], 2)
                if 1 <= first_y <= n:
                    info2["failed_surface"] = f"S{first_y}"
            rec[scheme] = info2
        out.append(rec)
        print("Ex", ex["index"],
              "onaxis: first failure at", rec["onaxis"].get("failed_surface"),
              "after", rec["onaxis"].get("surface_before_failure"),
              "chief/CA", rec["onaxis"].get("chief_over_ca"),
              "field08: first failure at", rec["field08"].get("failed_surface"))
    (RESULTS / "fullfield-diagnosis.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")


if __name__ == "__main__":
    main()
