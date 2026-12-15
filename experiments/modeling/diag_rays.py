import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import ep_model as em

o, info = em.build_optic(scale=5.52 / 5.47, fno=1.78, front_stop="plane", internal_stops=True,
                         lens_apertures=None)
print("stopD", info["stop_diameter"])

for f in (1.0, 0.5, 0.3, 0.0):
    print(f"\n=== field {f} meridian pupil scan (Py from -1 to 1, Px=0) ===")
    py = np.round(np.linspace(-1, 1, 21), 3)
    px = np.zeros_like(py)
    try:
        o.trace_generic(0.0, f, px, py, 0.5876)
        x = np.asarray(o.surfaces.x[2]).ravel()
        y = np.asarray(o.surfaces.y[2]).ravel()
        x0 = np.asarray(o.surfaces.x[1]).ravel()
        y0 = np.asarray(o.surfaces.y[1]).ravel()
        z2 = np.asarray(o.surfaces.z[2]).ravel()
        for i in range(len(py)):
            print(f"Py={py[i]:+.2f} y_stop={y0[i]:+.3f} y_L1={y[i]:+.3f} z_L1={z2[i]:+.3f} finite={np.isfinite(y[i])}")
    except Exception as exc:  # noqa: BLE001
        print("EXC", type(exc).__name__, exc)

# conic domain of L1 front
print("\nL1 conic domain radius:", em.build_optic(scale=5.52 / 5.47, fno=1.78)[0].surfaces[2].geometry.radius
      / np.sqrt(1 + em.ASPHE[2]["k"]))
