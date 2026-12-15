import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
sys.path.insert(0, r"experiments/modeling")
import ep_model as em

variants = [
    ("A front-plane + internal stops + no lens ap", dict(front_stop="plane", internal_stops=True, lens_apertures=None)),
    ("B front-at-L1 + internal stops + no lens ap", dict(front_stop="lens_surface", internal_stops=True, lens_apertures=None)),
    ("C front-plane + no internal stops + no lens ap", dict(front_stop="plane", internal_stops=False, lens_apertures=None)),
    ("D front-at-L1 + no internal stops + no lens ap", dict(front_stop="lens_surface", internal_stops=False, lens_apertures=None)),
]

for name, kw in variants:
    o, info = em.build_optic(scale=5.52 / 5.47, fno=1.78, **kw)
    print(f"\n=== {name}; image index {info['image_index']} ===")
    for nrays in (5, 16):
        line = []
        for f in (0, 0.3, 0.5, 0.7, 1.0):
            o.trace(0.0, f, 0.5876, num_rays=nrays)
            img = info["image_index"]
            n = np.asarray(o.surfaces.x[img]).size
            nbad_img = int(np.sum(~np.isfinite(np.asarray(o.surfaces.x[img]))))
            # first surface with NaN
            first = None
            counts = []
            for i in range(len(o.surfaces)):
                nb = int(np.sum(~np.isfinite(np.asarray(o.surfaces.x[i]))))
                if nb and first is None:
                    first = (i, nb)
                if nb:
                    counts.append((i, nb))
            line.append(f"f={f}: bad={nbad_img}/{n} first={first}")
        print(f" rays={nrays}: " + " | ".join(line))
    # TIR / incidence at the surface before the image for f=1
    if name.startswith("B") or name.startswith("A"):
        img = info["image_index"]
        # image material names and last refracting lenses
        print("  surface labels:", [(i, o.surfaces[i].comment or f"S{i}") for i in range(len(o.surfaces))])
