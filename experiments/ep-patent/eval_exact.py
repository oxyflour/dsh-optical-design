"""Anchor-based clear-aperture reconstruction and exact 3-stop evaluation.

Clear-aperture anchors derived in anchors.py give absolute semi-diameters for
L1 front, L6 front/rear and L7 rear.  The remaining surfaces are set from the
maximum height of the un-vignetted (intensity > 0) ray bundle at the target
fields, with all other published stops already applied.  The model is the
patent's real three-stop stack (front aperture stop at its published offset,
S1 and S2 as flat internal stops).  Vignetted rays are marked by Optiland with
intensity 0; they are ignored for the "live" spot metric.  A physically correct
tracer would also stop propagating them, whereas Optiland keeps propagating
them and may generate NaNs at strongly overhanging aspheres -- we record that
separately.
"""
import json
import math
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import lenslab as lab  # noqa: E402

ANCHOR_KEYS = {"Y11": 2, "Y61": None, "Y62": None, "Y72": None}


def anchors_by_emb():
    data = json.loads((ROOT / "anchors.json").read_text(encoding="utf8"))
    return {a["embodiment"]: a for a in data}


def known_semis(ex, anchor):
    """Known clear semis in UNSCALED patent mm, keyed by patent surface."""
    scale = anchor["scale"]
    seq = sorted(int(k) for k in ex["asphere"])
    mapping = {"Y11": 2, "Y61": seq[10], "Y62": seq[11], "Y72": seq[13]}
    return {mapping[k]: anchor["Y_anchors_scaled_mm"][k] / scale for k in mapping}


def trace_live(o, field, wavelength, num_rays=16, distribution="hexapolar"):
    o.trace(0.0, field, wavelength, num_rays, "hexapolar" if distribution != "uniform" else "uniform")
    rows = []
    for i in range(1, o.surfaces.num_surfaces):
        x = np.asarray(o.surfaces.x[i, :], dtype=float).ravel()
        y = np.asarray(o.surfaces.y[i, :], dtype=float).ravel()
        inten = np.asarray(o.surfaces.intensity[i, :], dtype=float).ravel()
        finite = np.isfinite(x) & np.isfinite(y)
        live = finite & (inten > 0)
        rows.append({"surface": i, "finite": int(finite.sum()),
                     "live": int(live.sum()),
                     "max_r_live": float(np.sqrt(x[live] ** 2 + y[live] ** 2).max())
                     if live.any() else None})
    return rows


def reconstruct(ex, anchor, fields=(0.0, 0.3, 0.5, 0.7, 0.8, 1.0), num_rays=16,
                use_fields_for_aperture=None, iterations=2):
    scale = lab.TARGET["efl_mm"] / ex["meta"]["f_mm"]
    known = known_semis(ex, anchor)
    seq = sorted(int(k) for k in ex["asphere"])
    explicit = dict(known)
    # internal stop effective radii are applied by aperture_defaults anyway;
    # keep the surfaces that will carry them at the published value.
    # Unknown clear apertures start large.
    semis_unscaled = {k: 6.0 for k in seq}
    semis_unscaled.update(known)
    fields_ap = list(fields if use_fields_for_aperture is None else use_fields_for_aperture)
    for _ in range(iterations):
        specs, zimg = lab.build_specs(ex, scale=scale, front_stop="published",
                                      internal_stops=True)
        specs = lab.aperture_defaults(specs, lab.EPD_TARGET / scale, ex["stops"],
                                      lens_semi=semis_unscaled)
        o = lab.build_optic(specs, scale=scale, epd=lab.EPD_TARGET,
                            wavelength=0.5876, fields=list(fields), fov_deg=lab.TARGET["fov_deg"])
        max_r = {}
        for f in fields_ap:
            rows = trace_live(o, f, 0.5876, num_rays=num_rays)
            for row in rows:
                s = row["surface"]
                # map optic surface index -> patent aspheric surface through specs
                spec = specs[s - 1]
                pk = spec["patent_surface"]
                if row["max_r_live"] is not None:
                    max_r[pk] = max(max_r.get(pk, 0.0), row["max_r_live"] / scale)
        # Keep anchors; set other aspheric surfaces from the live bundle.
        for k in seq:
            if k in known:
                continue
            if k in max_r:
                semis_unscaled[k] = 1.02 * max_r[k]
    return semis_unscaled, o, specs, zimg, scale


def live_spot(o, field, wavelength, image_index, num_rays=16):
    o.trace(0.0, field, wavelength, num_rays, "hexapolar")
    x = np.asarray(o.surfaces.x[image_index, :], dtype=float).ravel()
    y = np.asarray(o.surfaces.y[image_index, :], dtype=float).ravel()
    inten = np.asarray(o.surfaces.intensity[image_index, :], dtype=float).ravel()
    finite = np.isfinite(x) & np.isfinite(y)
    live = finite & (inten > 0)
    out = {"total": int(x.size), "finite": int(finite.sum()), "live": int(live.sum())}
    if live.any():
        xv, yv = x[live], y[live]
        cx, cy = xv.mean(), yv.mean()
        out.update({"rms_um": float(1000 * np.sqrt(((xv - cx) ** 2 + (yv - cy) ** 2).mean())),
                    "centroid_x_mm": float(cx), "centroid_y_mm": float(cy),
                    "max_radius_mm": float(np.sqrt(xv ** 2 + yv ** 2).max())})
    return out


def mtf(o, field, wavelength, num_rays=16, freq=125.0):
    from optiland.mtf import SampledMTF
    try:
        m = SampledMTF(o, field=(0.0, field), wavelength=wavelength, num_rays=num_rays)
        vals = m.calculate_mtf([(freq, 0.0), (0.0, freq)])
        s, t = float(np.asarray(vals[0])), float(np.asarray(vals[1]))
        return {"sagittal": s, "tangential": t,
                "finite": bool(np.isfinite(s) and np.isfinite(t))}
    except Exception as e:  # noqa: BLE001
        return {"error": f"{type(e).__name__}: {e}"}


def run(emb, fields=(0.0, 0.3, 0.5, 0.7, 0.8, 1.0), mtf_fields=(0.0, 0.3, 0.5, 0.8),
        num_rays=16, mtf_num_rays=16, wavelength=0.5876):
    ex = lab.get_example(emb)
    anchor = anchors_by_emb()[emb]
    semis_unscaled, o, specs, zimg, scale = reconstruct(ex, anchor, fields=fields,
                                                        num_rays=num_rays)
    image_index = o.surfaces.num_surfaces - 1
    ttl = zimg * scale
    first = lab.first_order(o, ttl_mm=ttl)
    out = {"embodiment": emb, "scale": scale, "first_order": first,
           "semis_scaled": {seg["patent_surface"]: seg["semi"] * scale
                            for seg in specs if seg.get("semi") is not None},
           "spot": {}, "mtf": {}}
    for f in fields:
        out["spot"][f"{f:.1f}"] = live_spot(o, f, wavelength, image_index, num_rays)
    for f in mtf_fields:
        out["mtf"][f"{f:.1f}"] = mtf(o, f, wavelength, num_rays=mtf_num_rays)
    return out, (o, specs, semis_unscaled, ex, anchor)


if __name__ == "__main__":
    results = []
    details = {}
    for emb in range(1, 9):
        try:
            out, ctx = run(emb)
            results.append(out)
            print(json.dumps(out, ensure_ascii=False))
        except Exception as e:  # noqa: BLE001
            print(f"Emb{emb} FAILED: {type(e).__name__}: {e}")
    (ROOT / "exact_results.json").write_text(json.dumps(results, indent=2), encoding="utf8")
