"""Derive absolute optical-effective-region (Y) anchors from the patent's
condition ratios and the asphere critical points.

Largan defines a "critical point" (Yc) as a point on the surface where the
tangent is perpendicular to the optical axis, i.e. d(sag)/dr = 0.  The
embodiment summaries give Yc61/Y61, Yc62/Y62, Yc72/Y72 and Y72/Y11.  Finding
the critical-point radius on patent surfaces 14 (L6 front), 15 (L6 rear) and
17/16 (L7 rear) therefore gives absolute Y11, Y61, Y62, Y72.

Outputs anchors.json (unscaled patent mm and scaled candidate mm).
"""
import json
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent

# Ratios transcribed from the embodiment summaries of EP4148478B1.
# (Emb1 values are stated in the description text; tables 2nd..8th give the rest.)
CONDITIONS = {
    1: {"Y72_Y11": 2.61, "Yc61_Y61": 0.50, "Yc62_Y62": 0.47, "Yc72_Y72": 0.28},
    2: {"Y72_Y11": 2.64, "Yc61_Y61": 0.50, "Yc62_Y62": 0.47, "Yc72_Y72": 0.28},
    3: {"Y72_Y11": 2.70, "Yc61_Y61": 0.50, "Yc62_Y62": 0.47, "Yc72_Y72": 0.29},
    4: {"Y72_Y11": 3.00, "Yc61_Y61": 0.50, "Yc62_Y62": 0.46, "Yc72_Y72": 0.29},
    5: {"Y72_Y11": 2.78, "Yc61_Y61": 0.50, "Yc62_Y62": 0.47, "Yc72_Y72": 0.28},
    6: {"Y72_Y11": 2.97, "Yc61_Y61": 0.50, "Yc62_Y62": 0.46, "Yc72_Y72": 0.29},
    7: {"Y72_Y11": 2.39, "Yc61_Y61": 0.54, "Yc62_Y62": 0.50, "Yc72_Y72": 0.31},
    8: {"Y72_Y11": 2.97, "Yc61_Y61": 0.50, "Yc62_Y62": 0.47, "Yc72_Y72": 0.30},
}


def load():
    return json.loads((ROOT / "patent_examples.json").read_text(encoding="utf8"))


def derivative(ex, k, scale):
    asp = ex["asphere"][str(k)]
    rows = {s["surface"]: s for s in ex["surfaces"]}
    R = rows[k]["radius_mm"]
    c = 1.0 / R / scale
    kk = float(asp.get("conic", 0.0))
    A = [float(asp.get(f"A{n}", 0.0)) / scale ** (n - 1) for n in range(4, 31, 2)]

    def dz(r):
        q = 1.0 - (1.0 + kk) * (c * r) ** 2
        if q <= 0:
            return None
        return (c * r / math.sqrt(q)
                + sum((4 + 2 * j) * a * r ** (3 + 2 * j) for j, a in enumerate(A)))
    return dz


def critical_points(ex, k, scale, rmax=3.5, step=0.002):
    dz = derivative(ex, k, scale)
    roots = []
    prev = None
    r = step
    while r <= rmax:
        v = dz(r)
        if v is not None:
            if prev is not None and prev[1] * v < 0:
                # bisect
                lo, hi = prev[0], r
                vlo = prev[1]
                for _ in range(60):
                    mid = 0.5 * (lo + hi)
                    vm = dz(mid)
                    if vm is None:
                        break
                    if vlo * vm < 0:
                        hi = mid
                    else:
                        lo, vlo = mid, vm
                roots.append(0.5 * (lo + hi))
            prev = (r, v)
        else:
            prev = None
        r += step
    return roots


def main():
    data = load()
    target_efl = 5.52
    out = []
    for ex in data["examples"]:
        emb = ex["embodiment"]
        scale = target_efl / ex["meta"]["f_mm"]
        seq = sorted(int(k) for k in ex["asphere"])
        # 14 aspheric surfaces in order: L6 front/rear are entries 11/12 and
        # L7 rear is entry 14.  These are patent surfaces 14/15/17 for the
        # 20-surface embodiments and 13/14/16 for the 19-surface ones (Emb4/7).
        l6f, l6r, l7r = seq[10], seq[11], seq[13]
        yc61 = critical_points(ex, l6f, scale)
        yc62 = critical_points(ex, l6r, scale)
        yc72 = critical_points(ex, l7r, scale)
        cond = CONDITIONS[emb]
        if not (yc61 and yc62 and yc72):
            raise RuntimeError((emb, yc61, yc62, yc72))
        y61 = yc61[0] / cond["Yc61_Y61"]
        y62 = yc62[0] / cond["Yc62_Y62"]
        y72 = yc72[0] / cond["Yc72_Y72"]
        y11 = y72 / cond["Y72_Y11"]
        entry = {
            "embodiment": emb,
            "scale": scale,
            "critical_points_scaled_mm": {
                "L6_front": yc61[0], "L6_rear": yc62[0], "L7_rear": yc72[0]},
            "critical_points_unscaled_mm": {
                "L6_front": yc61[0] / scale, "L6_rear": yc62[0] / scale,
                "L7_rear": yc72[0] / scale},
            "conditions": cond,
            "Y_anchors_scaled_mm": {"Y11": y11, "Y61": y61, "Y62": y62, "Y72": y72},
            "Y_anchors_unscaled_mm": {"Y11": y11 / scale, "Y61": y61 / scale,
                                      "Y62": y62 / scale, "Y72": y72 / scale},
            "patent_surfaces": {"Y11": 2, "Y61": l6f, "Y62": l6r, "Y72": l7r},
        }
        out.append(entry)
        print(f"Emb{emb}: Y11={y11:.3f} Y61={y61:.3f} Y62={y62:.3f} Y72={y72:.3f} mm (scaled)")
    (ROOT / "anchors.json").write_text(json.dumps(out, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
