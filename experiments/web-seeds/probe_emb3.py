"""Probe CN114721126A embodiment 3 (f=5.65, FNO=1.86, HFOV=42.33, TTL=7.1)."""
import sys
import numpy as np

sys.path.insert(0, "engine")
from backends import ParaxialBackend, OptilandBackend  # noqa: E402
from optiland.optimization.operand.ray import RayOperand  # noqa: E402

R = [2.575, 27.209, 23.765, 5.490, 10.786, 55.075, 10.788, 4.484, -80.609, -1.988, -8.877, 55.432, -3.474, 7.728]
T = [0.746, 0.143, 0.280, 0.630, 0.583, 0.448, 0.346, 0.197, 0.873, 0.500, 0.370, 0.700, 0.505, 0.212]
M = [(1.545, 55.987), None, (1.661, 20.373), None, (1.640, 23.529), None, (1.661, 20.373), None,
     (1.545, 55.987), None, (1.545, 55.987), None, (1.545, 55.987), None]
K = [5.988e-2, 9.780e1, 7.501e1, 5.134e0, -3.474e1, 9.900e1, -9.890e1, -6.384e1, 9.852e1, -5.353e0, -9.900e1, -9.900e1, -4.515e-1, -7.036e-2]
A = {
    4: [2.481e-4, -1.070e-2, -1.930e-2, -2.070e-2, -1.915e-2, -3.090e-2, -8.647e-2, -2.833e-2, -1.697e-2, -1.670e-2, 2.806e-2, 1.294e-3, -1.112e-2, -1.853e-2],
    6: [2.761e-3, 2.965e-2, 1.040e-2, 3.261e-2, 2.765e-3, 6.220e-3, 5.763e-2, -1.272e-2, -4.556e-3, -2.231e-3, -2.609e-2, -9.501e-3, 6.556e-3, 4.473e-3],
    8: [-6.653e-3, -5.951e-2, 3.020e-2, -5.186e-2, -1.090e-2, -4.850e-3, -5.069e-2, 2.427e-2, 1.607e-2, 8.771e-3, 1.055e-2, 3.725e-3, -1.519e-3, -8.441e-4],
    10: [1.433e-2, 8.327e-2, -7.421e-2, 7.947e-2, 1.321e-2, -4.868e-3, 3.902e-2, -1.509e-2, -1.047e-2, -5.329e-3, -3.004e-3, -8.874e-4, 2.501e-4, 1.082e-4],
    12: [-1.905e-2, -7.216e-2, 8.741e-2, -8.264e-2, -1.144e-2, 8.625e-3, -2.239e-2, 5.231e-3, 3.574e-3, 1.831e-3, 5.860e-4, 1.413e-4, -2.742e-5, -9.588e-6],
    14: [1.538e-2, 3.745e-2, -6.140e-2, 5.448e-2, 6.599e-3, -5.939e-3, 8.544e-3, -1.085e-3, -7.253e-4, -3.762e-4, -7.525e-5, -1.491e-5, 1.922e-6, 5.739e-7],
    16: [-7.310e-3, -1.098e-2, 2.595e-2, -2.157e-2, -2.380e-3, 2.232e-3, -1.994e-3, 1.336e-4, 8.776e-5, 4.499e-5, 6.034e-6, 9.894e-7, -8.237e-8, -2.199e-8],
    18: [1.878e-3, 1.587e-3, -6.062e-3, 4.674e-3, 5.011e-4, -4.432e-4, 2.573e-4, -9.021e-6, -5.843e-6, -2.882e-6, -2.711e-7, -3.711e-8, 1.966e-9, 4.836e-10],
    20: [-2.001e-4, -7.594e-5, 5.980e-4, -4.263e-4, -4.598e-5, 3.674e-5, -1.422e-5, 2.578e-7, 1.645e-7, 7.637e-8, 5.168e-9, 5.957e-10, -1.996e-11, -4.610e-12],
}


def make(scale=1.0, ksign=1.0):
    surfaces = []
    for i in range(14):
        mat = "AIR" if M[i] is None else {"nd": M[i][0], "vd": M[i][1]}
        surfaces.append({
            "id": f"S{i+1}", "curvature": 1.0 / (R[i] * scale),
            "conic": K[i] * ksign,
            "asphere": [A[o][i] / scale ** (o - 1) for o in range(4, 21, 2)],
            "thickness_mm": T[i] * scale,
            "semi_diameter_mm": 1.6,
            "material_after": mat,
        })
    surfaces[-1]["thickness_mm"] += (0.210 / 1.517 + 0.359) * scale
    return {
        "schema_version": 1, "name": "probe3", "epd_mm": 5.65 / 1.86, "fov_deg": 84.66,
        "image_height_mm": 5.4, "stop_surface": 1, "surfaces": surfaces,
    }


if __name__ == "__main__":
    settings = {"device": "cpu", "pixel_pitch_um": 1, "wavelength_um": 0.588, "pupil_grid": 32, "curve": False}
    lens = make()
    par = ParaxialBackend().analyze(lens, {}, "first_order")
    print("paraxial", round(par["efl_mm"], 4), round(par["f_number"], 4), round(par["ttl_mm"], 4))
    o = OptilandBackend().build(lens, settings)
    img = len(lens["surfaces"]) + 1
    for f in (0, 0.3, 0.5):
        try:
            r = RayOperand.rms_spot_size(o, img, 0, f, 5, 0.588, nan_policy="omit")
            print("field", f, "rms_um", round(1000 * float(r), 3))
        except Exception as exc:  # noqa: BLE001
            print("field", f, "ERR", exc)
