"""Quantify the field-1.0 chief-ray failure: TIR incidence vs asphere domain.

For each example (field08 clear apertures, stop approximated at S1):
  * TIR case: a glass->air surface has a finite intersection point but the
    transmitted direction becomes non-finite.  Compare the incident angle with
    the critical angle.
  * intersection case: the ray leaves the previous surface in air and the next
    surface intersection becomes non-finite.  Estimate the height at the next
    vertex plane, evaluate the even-asphere conic discriminant q=1-(1+k)(cr)^2
    and the sag at that height.
"""
from __future__ import annotations

import json
import math
import pathlib

import numpy as np

import us_patent_lib as L
from model import sag

HERE = pathlib.Path(__file__).resolve().parent
RESULTS = HERE / "results"
RESULTS.mkdir(exist_ok=True)


def slope(s, r):
    return (sag(s, r + 1e-4) - sag(s, r - 1e-4)) / 2e-4


def main():
    out = []
    for ex in L.EXAMPLES:
        lens, info = L.scaled_lens(ex, ca_scheme="field08")
        ss = lens["surfaces"]
        o = L.optic_for(lens)
        o.trace_generic(0.0, 1.0, 0.0, 0.0, L.SETTINGS["wavelength_um"])
        y = np.asarray(o.surfaces.y, dtype=float)[:, 0]
        M = np.asarray(o.surfaces.M, dtype=float)[:, 0]
        N = np.asarray(o.surfaces.N, dtype=float)[:, 0]
        first_y = next((i for i in range(len(y)) if not np.isfinite(y[i])), None)
        first_dir = next((i for i in range(len(M))
                          if not np.isfinite(M[i]) or not np.isfinite(N[i])), None)
        rec = {"example": ex["index"], "first_y_nonfinite_index": first_y,
               "first_direction_nonfinite_index": first_dir}
        if first_y is None:
            out.append(rec)
            continue
        if first_dir is not None and first_dir < first_y and np.isfinite(y[first_dir]):
            # TIR at surface first_dir (1-based S-index = first_dir)
            i = first_dir
            surf = ss[i - 1]                 # surface whose refraction failed
            prev = ss[i - 2]                 # same lens front surface
            yhit = float(y[i])
            sl = slope(surf, yhit)
            rd = np.array([float(M[i - 1]), float(N[i - 1])])
            rd = rd / np.linalg.norm(rd)
            nvec = np.array([-sl, 1.0])
            nvec = nvec / np.linalg.norm(nvec)
            cosi = abs(float(np.dot(rd, nvec)))
            angle = math.degrees(math.acos(min(1.0, cosi)))
            n_glass = prev["material_after"]["nd"]
            critical = math.degrees(math.asin(1.0 / n_glass)) if n_glass > 1 else None
            rec.update({
                "mechanism": "TIR at glass->air surface",
                "surface": f"S{i}",
                "y_mm": round(yhit, 4),
                "incidence_deg": round(angle, 2),
                "critical_deg": round(critical, 2),
                "glass_nd": n_glass,
                "onaxis_ca_mm": round(ss[i - 1]["semi_diameter_mm"], 4),
            })
        else:
            # intersection failure at first_y; last finite surface first_y-1
            j = first_y
            last = j - 1
            surf = ss[j - 1]
            ylast = float(y[last])
            rdir = float(M[last]) / float(N[last]) if N[last] != 0 else math.inf
            t = ss[last - 1]["thickness_mm"]
            r_est = ylast + rdir * t
            c = surf["curvature"]; k = surf["conic"]
            q = 1 - (1 + k) * (c * r_est) ** 2
            try:
                z = sag(surf, abs(r_est))
            except Exception as e:  # noqa: BLE001
                z = f"error: {e}"
            rec.update({
                "mechanism": "asphere intersection failure in air after previous surface",
                "last_finite_surface": f"S{last}",
                "failed_surface": f"S{j}",
                "y_last_mm": round(ylast, 4),
                "air_slope_dy_dz": round(rdir, 3),
                "air_ray_angle_deg": round(math.degrees(math.atan(rdir)), 2),
                "estimated_radius_at_failed_vertex_mm": round(r_est, 3),
                "failed_surface_conic": k,
                "failed_surface_q": round(q, 4),
                "failed_surface_sag_at_estimate": (z if isinstance(z, str)
                                                    else round(z, 3)),
                "onaxis_ca_mm": round(ss[j - 1]["semi_diameter_mm"], 4),
            })
        out.append(rec)
        print("Ex", ex["index"], json.dumps(rec, ensure_ascii=False))
    (RESULTS / "fullfield-incidence.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")


if __name__ == "__main__":
    main()
