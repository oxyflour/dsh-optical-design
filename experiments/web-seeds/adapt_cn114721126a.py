"""Adapt CN114721126A embodiment 2 (Jiangxi Oufei) to the fixed 7P IR target.

The patent prescription is uniformly scaled to the fixed target EFL (5.52 mm at
d-line) and the entrance pupil is set for F/1.85.  Because the engine IR only
supports a stop at the first refracting surface and 7 lenses = 14 surfaces:
  * the published front stop (0.497 mm in front of L1) is approximated at S1;
  * the IR-cut filter is folded into an air-equivalent final thickness;
  * clear semi-diameters are estimated from traced ray envelopes (the patent
    does not publish effective apertures).
All assumptions are written into the candidate JSON.
"""
from __future__ import annotations

import json
import math
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from model import geometry, validate  # noqa: E402
from backends import ParaxialBackend  # noqa: E402

import optiland.backend as be  # noqa: E402
from optiland import optic as optiland_optic  # noqa: E402
from optiland.materials.abbe import AbbeMaterial  # noqa: E402
from optiland.physical_apertures.radial import RadialAperture  # noqa: E402

RAW = HERE / "raw" / "cn114721126a-emb2.json"
OUT = HERE / "candidates"
OUT.mkdir(exist_ok=True)

TARGET = {
    "efl_mm": 5.52,
    "f_number": 1.85,
    "fov_deg": 85.0,
    "image_height_mm": 5.16,
}

ORDERS = list(range(4, 21, 2))


def load_raw():
    raw = json.loads(RAW.read_text(encoding="utf8"))
    return raw


def scaled_surfaces(raw, s):
    """Return surface rows scaled by s, with asphere coefficients scaled too."""
    asp = raw["asphere"]
    rows = []
    for row in raw["surface_data"]:
        i = str(row["surface"])
        radius = row["radius_mm"]
        rows.append(
            {
                "surface": row["surface"],
                "radius_mm": radius * s if radius not in (float("inf"), float("-inf")) else radius,
                "thickness_mm": row["thickness_mm"] * s,
                "nd": row.get("nd"),
                "vd": row.get("vd"),
                "k": asp["k"][i],
                "A": [asp[f"A{o}"][i] / s ** (o - 1) for o in ORDERS],
            }
        )
    return rows


def build_optiland(surfaces, epd, semis, stop_offset=0.0, include_filter=None, fov=85.0,
                   include_fields=True, wavelength=0.588):
    """Build an Optiland system.

    stop_offset > 0 adds a flat stop surface that far in front of S1.
    include_filter (dict with thickness_mm, nd, vd, air_after_mm) adds the
    plane-parallel IR-cut filter after L7.
    """
    o = optiland_optic.Optic()
    o.surfaces.add(index=0, radius=math.inf, thickness=math.inf)
    if stop_offset > 0:
        o.surfaces.add(index=1, radius=math.inf, thickness=stop_offset, material="air", is_stop=True,
                       aperture=RadialAperture(epd / 2 * 1.02))
        base = 2
    else:
        base = 1
    n = len(surfaces)
    for j, r in enumerate(surfaces):
        idx = base + j
        # stop is the first refracting surface when no separate stop surface
        mat = "air" if (r["surface"] % 2 == 0) else AbbeMaterial(r["nd"], r["vd"])
        o.surfaces.add(
            index=idx,
            radius=(1 / (1 / r["radius_mm"])) if r["radius_mm"] not in (float("inf"), float("-inf")) else math.inf,
            thickness=r["thickness_mm"],
            material=mat,
            is_stop=(stop_offset == 0 and j == 0),
            surface_type="even_asphere",
            conic=r["k"],
            coefficients=[0.0] + r["A"],
            aperture=RadialAperture(50.0),
        )
    next_index = base + n
    if include_filter is not None:
        fil = include_filter
        o.surfaces.add(index=next_index, radius=math.inf, thickness=fil["thickness_mm"], material=AbbeMaterial(fil["nd"], fil["vd"]))
        o.surfaces.add(index=next_index + 1, radius=math.inf, thickness=fil["air_to_image_mm"], material="air")
        o.surfaces.add(index=next_index + 2, radius=math.inf, thickness=0.0)
    else:
        o.surfaces.add(index=next_index, radius=math.inf, thickness=0.0)
    o.set_aperture(aperture_type="EPD", value=epd)
    o.wavelengths.add(value=wavelength, is_primary=True)
    if include_fields:
        o.fields.set_type("angle")
        for f in (0, 0.3, 0.5, 0.7, 1.0):
            o.fields.add(y=f * fov / 2)
    return o, base


def set_wavelength(o, wl):
    """Replace the wavelength list with a single primary wavelength."""
    while o.wavelengths.num_wavelengths:
        o.wavelengths.remove(0)
    o.wavelengths.add(value=wl, is_primary=True)


def ray_envelopes(o, fields=(0, 0.3, 0.5, 0.7, 0.8, 0.9, 1.0), wl=0.588, num_rays=64):
    """Max radial ray height at every surface over fields and pupil."""
    nsurf = o.surfaces.num_surfaces
    env = np.zeros(nsurf)
    for h in fields:
        try:
            o.trace(0.0, h, wl, num_rays)
        except Exception as exc:  # noqa: BLE001
            print(f"  trace failed at field {h}: {exc}")
            continue
        for idx in range(nsurf):
            x = np.asarray(o.surfaces.x[idx]).ravel()
            y = np.asarray(o.surfaces.y[idx]).ravel()
            r = np.sqrt(x * x + y * y)
            finite = r[np.isfinite(r)]
            if finite.size:
                env[idx] = max(env[idx], float(finite.max()))
    return env


def paraxial_efl_nd(surfaces):
    """Engine-equivalent paraxial EFL at nd (no dispersion)."""
    A, B, C, D = 1.0, 0.0, 0.0, 1.0
    n = 1.0
    for r in surfaces:
        n2 = 1.0 if r["surface"] % 2 == 0 else r["nd"]
        c = 0.0 if r["radius_mm"] in (float("inf"), float("-inf")) else 1.0 / r["radius_mm"]
        p = (n2 - n) * c
        C = C - p * A
        D = D - p * B
        t = r["thickness_mm"] / n2
        A = A + t * C
        B = B + t * D
        n = n2
    return -1.0 / C


def main():
    raw = load_raw()
    be.set_backend("numpy")
    # raw, faithful model: stop 0.497 mm in front of L1 + filter
    raw_surfaces = scaled_surfaces(raw, 1.0)
    raw_epd = raw["stated"]["f_mm"] / raw["stated"]["fno"]
    o_raw, base_raw = build_optiland(
        raw_surfaces,
        raw_epd,
        [50.0] * len(raw_surfaces),
        stop_offset=-raw["stop"]["table_thickness_mm"],
        include_filter=raw["filter"],
    )
    # first order at 0.555 and 0.588 by direct temporary wavelength build
    def efl_at(o, wl):
        set_wavelength(o, wl)
        return float(o.paraxial.f2()), float(o.paraxial.FNO())

    efl555, fno555 = efl_at(o_raw, 0.555)
    efl588, fno588 = efl_at(o_raw, 0.588)
    print(f"RAW (stop offset+filter) efl@555={efl555:.6f} fno@555={fno555:.6f}")
    print(f"RAW (stop offset+filter) efl@588={efl588:.6f} fno@588={fno588:.6f}")
    # rebuild raw wavelengths for later use
    set_wavelength(o_raw, 0.588)

    # choose uniform scale so the engine's nd paraxial EFL is exactly 5.52
    raw_nd_efl = paraxial_efl_nd(raw_surfaces)
    s = TARGET["efl_mm"] / raw_nd_efl
    print(f"raw engine-paraxial nd EFL = {raw_nd_efl:.6f}")
    print(f"scale s = {s:.9f} (target EFL 5.52 / raw nd EFL {raw_nd_efl:.6f})")

    surfaces = scaled_surfaces(raw, s)
    # fold filter: final L7 image surface thickness becomes air-equivalent
    filt = raw["filter"]
    air_equiv_extra = filt["thickness_mm"] / filt["nd"] + filt["air_to_image_mm"]
    # The raw scaled L7 image thickness already contains 0.271*s (air gap L7 -> filter).
    surfaces[-1]["thickness_mm"] += air_equiv_extra * s
    raw_total_ttl = sum(r["thickness_mm"] for r in raw_surfaces) + filt["thickness_mm"] + filt["air_to_image_mm"]
    print(f"raw TTL incl filter from S1 = {raw_total_ttl:.6f}")
    epd = TARGET["efl_mm"] / TARGET["f_number"]
    print(f"epd for F/1.85 = {epd:.6f}")

    # Clear semi-diameters.  The patent does not publish every effective
    # semi-diameter.  Anchors:
    #   * Emb2 TTL/SD72 = 1.439  -> SD72 = 6.9/1.439 = 4.795 mm (S14 effective
    #     semi-diameter; the scaled value is consistent with the paraxial
    #     chief+marginal ray envelope and with the asphere validity range)
    #   * Emb2 SD61/SD62 = 0.896 -> S11/S12 semi-diameter ratio
    #   * remaining surfaces: max(paraxial on-axis marginal, paraxial
    #     off-axis chief at 42.5 deg) + 0.10..0.16 mm margin, while keeping
    #     every sampled surface gap positive.  S11 is limited by the
    #     S11/S12 edge gap to 3.18 mm (> the 3.15 mm chief-ray height).
    sd72 = raw["stated"]["ttl_mm"] / 1.439
    s11 = 3.18
    s12 = s11 / 0.896
    semis = [1.65, 1.45, 1.42, 1.36, 1.48, 1.79, 1.98, 2.10, 2.43, 2.78, s11, s12, 3.85, sd72 * s]
    semis = [round(float(x), 4) for x in semis]
    print("patent SD72 (unscaled) =", sd72, "mm; semis =", semis)
    ir = assemble_ir(raw, surfaces, s, epd, semis)
    g = geometry(ir)
    print("geometry valid:", g["valid"], "min gap:", g["min_gap_mm"], "ttl:", g["ttl_mm"])
    print("edge gaps:", [round(x["min_mm"], 4) for x in g["gaps"]])
    if g["valid"]:
        validate(ir)
        par = ParaxialBackend().analyze(ir, {}, "first_order")
        print("engine paraxial first_order:", json.dumps(par))
        path = OUT / "cn114721126a-emb2-adapted.json"
        path.write_text(json.dumps(ir, indent=2, ensure_ascii=False), encoding="utf8")
        print("wrote", path)
        meta = {
            "scale": s,
            "raw_efl_555": efl555,
            "raw_efl_588": efl588,
            "epd_mm": epd,
            "semis": semis,
            "geometry": g,
            "paraxial": par,
            "air_equiv_extra_unscaled_mm": air_equiv_extra,
        }
        (OUT / "cn114721126a-emb2-adapted.meta.json").write_text(
            json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf8"
        )
    else:
        print("could not satisfy geometry with margin")


def assemble_ir(raw, surfaces, s, epd, semis):
    st = raw["stated"]
    desc = (
        f"{raw['source']['publication']} Embodiment 2 (Jiangxi Oufei Optics; "
        f"f={st['f_mm']} mm @555nm, FNO={st['fno']}, HFOV={st['hfov_deg']} deg, "
        f"TTL={st['ttl_mm']} mm). Uniformly scaled by {s:.6f} so d-line EFL = 5.52 mm. "
        "Front stop (0.497 mm before L1 per patent table, sign convention noted in report) "
        "approximated at S1. IR-cut filter (0.210 mm, nd 1.517) folded into air-equivalent "
        "back focus. EPD set to 5.52/1.85=2.9838 mm for target F/1.85. Clear semi-diameters: "
        "S14 from the patent TTL/SD72=1.439 (SD72 treated as the effective semi-diameter), "
        "S11/S12 from the patent SD61/SD62=0.896, S1-S10 and S13 from the paraxial "
        "on-axis marginal / 42.5 deg off-axis chief-ray envelope plus 0.10-0.16 mm margin, "
        "with S11 reduced to the largest value keeping the sampled S11/S12 edge gap positive. "
        "The patent publishes no full set of clear apertures; these are estimates. "
        "Validation (robust aiming, live-ray): geometry valid, engine paraxial EFL 5.52 mm / "
        "F/1.85 / TTL 6.736 mm. On-axis pupil fill 100%; live RMS ~19.6 um; on-axis sampled "
        "MTF at 125 lp/mm = 0.609/0.609/0.594 at 0.55/0.555/0.588 um. Off-axis live fill "
        "= 0.995/0.972/0.868 at fields 0.3/0.5/0.8 (MTF 125 lp/mm low, 0.46/0.23/0.00 in "
        "the sagittal direction); fields 0.9 and 1.0 have zero live rays (S11 clear aperture "
        "/ surface-domain limit). On-axis MTF is below the 0.83 target and the edge field is "
        "not covered: research seed only, not a passing design. The stated F/1.88 may use a "
        "nonstandard FNO definition: at a standard F/1.85 aperture this prescription shows "
        "large spherical aberration, while at EPD ~1.90 mm (standard F/2.90) the robust "
        "on-axis MTF125 rises to ~0.75. "
        "Not a production qualification."
    )
    out = {
        "schema_version": 1,
        "name": "7P patent seed · CN114721126A Emb2 adapted",
        "source": {
            "kind": "patent-example",
            "url": raw["source"]["url"],
            "pdf_url": raw["source"]["pdf_url"],
            "publication": raw["source"]["publication"],
            "embodiment": "2",
            "description": desc,
        },
        "epd_mm": epd,
        "fov_deg": 85.0,
        "image_height_mm": 5.16,
        "stop_surface": 1,
        "surfaces": [],
    }
    ns = len(surfaces)
    for k, r in enumerate(surfaces):
        i = r["surface"]
        mat = {}
        if i % 2 == 1:
            mat = {"nd": r["nd"], "vd": r["vd"]}
        else:
            mat = "AIR"
        out["surfaces"].append(
            {
                "id": f"S{i}",
                "curvature": (1.0 / r["radius_mm"]) if r["radius_mm"] not in (float("inf"), float("-inf")) else 0.0,
                "conic": r["k"],
                "asphere": [float(x) for x in r["A"]],
                "thickness_mm": r["thickness_mm"],
                "semi_diameter_mm": float(semis[k]),
                "material_after": mat,
            }
        )
    return out


if __name__ == "__main__":
    main()
