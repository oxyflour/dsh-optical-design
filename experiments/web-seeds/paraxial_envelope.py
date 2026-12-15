"""Paraxial marginal/chief-ray envelope for clear-aperture estimation."""
import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "experiments" / "web-seeds"))
import adapt_cn114721126a as A  # noqa: E402


def trace(surfaces, epd, hfov_deg, stop_offset=0.0):
    """Return (y_marginal, y_chief) at every lens surface.

    surfaces: list of adapt rows.  Paraxial, nd, stop in air.  When
    stop_offset > 0 the stop is that far before S1; the chief ray starts at the
    stop center and the marginal ray at the stop rim.
    """
    n = 1.0
    # start at the stop plane
    ym = epd / 2
    ym_angle = 0.0  # slope before S1 (air)
    yc = 0.0
    yc_angle = math.tan(math.radians(hfov_deg))
    out = []
    for idx, s in enumerate(surfaces, start=1):
        # propagate from stop/previous vertex to this surface
        if idx == 1:
            gap = stop_offset
        else:
            gap = surfaces[idx - 2]["thickness_mm"]
        ym += ym_angle * gap
        yc += yc_angle * gap
        out.append((ym, yc))
        # refract at this surface
        n2 = 1.0 if idx % 2 == 0 else s["nd"]
        c = 1.0 / s["radius_mm"]
        phi = (n2 - n) * c
        # slopes (air/glass) from reduced angle
        ym_angle = (n * ym_angle - ym * phi) / n2
        yc_angle = (n * yc_angle - yc * phi) / n2
        n = n2
    return out


if __name__ == "__main__":
    raw = A.load_raw()
    s = 0.986366627
    surfaces = A.scaled_surfaces(raw, s)
    epd = 5.52 / 1.85
    for hfov in (42.5, 42.68):
        env = trace(surfaces, epd, hfov, stop_offset=0.497 * s)
        print(f"=== HFOV {hfov} (stop 0.497 mm before S1)")
        print("i  ymarg   ychief  |yc|+ymarg  yc-ymarg")
        for i, (ym, yc) in enumerate(env, start=1):
            print(f"{i:2d} {ym:7.3f} {yc:7.3f}   {abs(yc)+abs(ym):7.3f}   {abs(yc-ym):7.3f}")
    # engine IR style: stop at S1
    env = trace(surfaces, epd, 42.5, stop_offset=0.0)
    print("=== HFOV 42.5, stop at S1 (engine IR convention)")
    for i, (ym, yc) in enumerate(env, start=1):
        print(f"{i:2d} {ym:7.3f} {yc:7.3f}   {abs(yc)+abs(ym):7.3f}")
