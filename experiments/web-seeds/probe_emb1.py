"""Quick convention probe using CN114721126A embodiment 1 (asphere table p.15)."""
import math
import sys

import numpy as np

sys.path.insert(0, "engine")
from model import geometry, validate  # noqa: E402
from backends import ParaxialBackend, OptilandBackend  # noqa: E402

from optiland.optimization.operand.ray import RayOperand  # noqa: E402

R = [2.470, 22.732, 18.079, 4.910, 9.112, 13.304, 5.954, 4.613, 1050.259, -5.195, 9.442, -23.831, -3.480, 5.775]
T = [0.831, 0.121, 0.280, 0.617, 0.568, 0.185, 0.234, 0.300, 0.563, 0.681, 0.641, 0.700, 0.466, 0.253]
M = [(1.545, 55.987), None, (1.661, 20.373), None, (1.640, 23.529), None, (1.661, 20.373), None,
     (1.545, 55.987), None, (1.545, 55.987), None, (1.545, 55.987), None]
K = [1.388e-2, 1.060e1, 9.053e1, 5.369e0, 1.461e0, 2.143e1, -7.060e1, -7.689e1, 9.900e1, -4.933e0, 6.582e0, -2.636e1, -4.553e-1, -6.689e-1]
A = {
    4: [5.072e-3, -1.587e-2, -2.856e-2, -2.554e-2, -1.602e-2, -5.760e-2, -1.052e-1, -4.792e-2, -5.272e-2, -4.970e-2, -7.736e-2, -3.865e-2, 6.422e-2, -1.396e-2],
    6: [-2.429e-2, 3.481e-2, 3.036e-2, 4.681e-2, -1.193e-2, 6.821e-2, 1.401e-1, 6.072e-2, 7.778e-2, 4.857e-2, 4.953e-2, 2.818e-2, -9.044e-4, -3.980e-4],
    8: [6.921e-2, -5.273e-2, 7.039e-3, -6.524e-2, 3.087e-2, -1.002e-1, -1.756e-1, -6.761e-2, -6.109e-2, -2.428e-2, -2.589e-2, -1.313e-2, 7.886e-4, 5.135e-4],
    10: [-1.092e-1, 5.534e-2, -5.787e-2, 7.657e-2, -4.798e-2, 9.866e-2, 1.550e-1, 4.998e-2, 2.873e-2, 6.346e-3, 8.217e-3, 3.418e-3, -1.548e-4, -9.327e-5],
    12: [1.037e-1, -3.339e-2, 8.244e-2, -5.916e-2, 4.254e-2, -6.648e-2, -9.052e-2, -2.322e-2, -8.531e-3, -5.364e-4, -1.765e-3, -5.406e-4, 1.541e-5, 8.431e-6],
    14: [-6.037e-2, 8.813e-3, -6.234e-2, 2.788e-2, -2.228e-2, 2.921e-2, 3.403e-2, 6.678e-3, 1.615e-3, -1.128e-4, 2.636e-4, 5.359e-5, -8.687e-7, -4.209e-7],
    16: [2.110e-2, 8.605e-4, 2.704e-2, -7.190e-3, 6.713e-3, -8.020e-3, -8.034e-3, -1.146e-3, -1.894e-4, 3.190e-5, -2.597e-5, -3.256e-6, 2.736e-8, 1.092e-8],
    18: [-4.053e-3, -9.945e-4, -6.319e-3, 7.943e-4, -1.044e-3, 1.252e-3, 1.103e-3, 1.070e-4, 1.260e-5, -2.893e-6, 1.502e-6, 1.111e-7, -4.252e-10, -1.087e-10],
    20: [3.286e-4, 1.544e-4, 6.149e-4, -7.896e-6, 6.312e-5, -8.389e-5, -6.812e-5, -4.182e-6, -3.648e-7, 9.336e-8, -3.834e-8, -1.640e-9, 2.179e-12, -2.019e-13],
}


def make(scale=1.0, ksign=1.0, asign=1.0):
    surfaces = []
    for i in range(14):
        mat = "AIR" if M[i] is None else {"nd": M[i][0], "vd": M[i][1]}
        surfaces.append({
            "id": f"S{i+1}", "curvature": 1.0 / (R[i] * scale) if R[i] > 0 else 1.0 / (R[i] * scale),
            "conic": K[i] * ksign,
            "asphere": [A[o][i] * asign / scale ** (o - 1) for o in range(4, 21, 2)],
            "thickness_mm": T[i] * scale,
            "semi_diameter_mm": 1.6,
            "material_after": mat,
        })
    surfaces[-1]["thickness_mm"] += (0.210 / 1.517 + 0.350) * scale
    return {
        "schema_version": 1, "name": "probe", "epd_mm": 5.85 / 1.9, "fov_deg": 83.38,
        "image_height_mm": 5.0, "stop_surface": 1, "surfaces": surfaces,
    }


if __name__ == "__main__":
    settings = {"device": "cpu", "pixel_pitch_um": 1, "wavelength_um": 0.588, "pupil_grid": 32, "curve": False}
    for label, kw in [("as-published", {}), ("K->-K", {"ksign": -1.0}), ("A->-A", {"asign": -1.0}),
                      ("K->-K,A->-A", {"ksign": -1.0, "asign": -1.0})]:
        lens = make(**kw)
        try:
            # validate skipped for convention probe
            par = ParaxialBackend().analyze(lens, {}, "first_order")
            o = OptilandBackend().build(lens, settings)
            img = len(lens["surfaces"]) + 1
            vals = {}
            for f in (0, 0.3, 0.5):
                vals[f] = round(1000 * float(RayOperand.rms_spot_size(o, img, 0, f, 5, 0.588, nan_policy="omit")), 2)
            print(label, "f=", round(par["efl_mm"], 4), "fno=", round(par["f_number"], 4), "rms(um)=", vals)
        except Exception as exc:  # noqa: BLE001
            print(label, "ERR", type(exc).__name__, exc)


