import sys
import numpy as np

sys.path.insert(0, r"experiments/modeling")
import ep_model as em

o, info = em.build_optic(scale=5.52 / 5.47, fno=1.78, front_stop="plane", internal_stops=True, lens_apertures=None)
print("info", info)
print("surfaces:", len(o.surfaces), "stop idx", o.surfaces.stop_index)
print("positions", np.asarray(o.surfaces.positions).ravel())
print("paraxial f2", o.paraxial.f2(), "FNO", o.paraxial.FNO(), "EPD", o.paraxial.EPD(),
      "epl", o.paraxial.entrance_pupil_axial_position())
print("materials pre/post:")
for i, s in enumerate(o.surfaces):
    print(i, s.comment, "R=", getattr(s.geometry, "radius", None), "z=", float(s.geometry.cs.z),
          "t=", s.thickness, "mat_pre=", s.material_pre, "mat_post=", s.material_post,
          "is_stop=", s.is_stop)
r = o.trace(0, 0, 0.5876, num_rays=2)
for i in range(len(o.surfaces)):
    x = np.asarray(o.surfaces.x[i]).ravel(); y = np.asarray(o.surfaces.y[i]).ravel()
    z = np.asarray(o.surfaces.z[i]).ravel(); L = np.asarray(o.surfaces.L[i]).ravel()
    M = np.asarray(o.surfaces.M[i]).ravel(); N = np.asarray(o.surfaces.N[i]).ravel()
    inten = np.asarray(o.surfaces.intensity[i]).ravel()
    print(i, "n", len(x), "y", np.round(y[:6], 5), "z", np.round(z[:6], 5),
          "M", np.round(M[:6], 5), "N", np.round(N[:6], 5), "i", inten[:6])
