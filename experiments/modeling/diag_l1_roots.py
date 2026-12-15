import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import ep_model as em

o, info = em.build_optic(scale=5.52 / 5.47, fno=1.78, front_stop="plane", internal_stops=True,
                         lens_apertures=None)
surf = o.surfaces[2]
geom = surf.geometry
s = info["scale"]
print("L1 front R", geom.radius, "k", geom.k)
print("coefficients", geom.coefficients[:5])

def surface_z(y):
    # geometry local z (vertex at 0); add surface global z
    return 0.586 * s + geom.sag(0, y)

for field, ystop in [(1.0, 0.465), (1.0, 0.620), (1.0, 1.551), (1.0, 0.310), (0.5, 1.240), (0.5, 0.775), (0.0, 1.551)]:
    # ray line y(z) = ystop + tan(field*42.5 deg) * z (stop at z=0)
    slope = np.tan(np.radians(field * 42.5))
    zs = np.linspace(-0.5, 2.5, 6001)
    y = ystop + slope * zs
    diff = surface_z(y) - zs
    # sign changes with finite values
    roots = []
    for i in range(len(zs) - 1):
        if np.isfinite(diff[i]) and np.isfinite(diff[i + 1]) and diff[i] * diff[i + 1] <= 0:
            roots.append((zs[i] + zs[i + 1]) / 2)
    # also find where conic domain fails
    domain_r = geom.radius / np.sqrt(1 + geom.k)
    print(f"field={field} ystop={ystop:.3f}: slope={slope:.3f} roots_z={np.round(roots,4)} "
          f"y_at_roots={np.round([ystop+slope*r for r in roots],3)} domain_r={domain_r:.3f} "
          f"diff@z0={diff[np.argmin(abs(zs))]:.3f}")
