"""Create engine-compatible 7P IR candidates for all eight embodiments.

Semi-diameters come from the anchor-based exact reconstruction in
eval_exact.py (exact_results.json).  The two internal stops are transferred to
the following lens-front surfaces (L3 front = IR S5, L5 front = IR S9) using
the published effective radii; if the stop is absent (Emb4/7, no S2) only S1
is transferred.  For Emb4/6/8 the published Y11 is smaller than the target
F/1.85 entrance-pupil radius, so the first clear semi-diameter is enlarged to
EPD/2 to keep the IR schema-valid; that adaptation is recorded in the source.
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent.parent / "engine"))

import lenslab as lab  # noqa: E402
import ir_lab  # noqa: E402
from model import validate, geometry  # noqa: E402


def geometry_safe(ex, scale, semis_scaled, fixed, floors, margin=0.02, max_iter=120):
    """Reduce unknown (then fixed) semis until every axial gap stays positive."""
    seq = ir_lab.lens_sequence(ex)
    semis = dict(semis_scaled)
    log = []
    for it in range(max_iter):
        lens = ir_lab.make_ir(ex, scale, {k: v / scale for k, v in semis.items()})
        g = geometry(lens)
        if g["valid"] and g["min_gap_mm"] > margin:
            return semis, log, g
        bad = min(g["gaps"], key=lambda x: x["min_mm"])
        i = int(bad["after"][1:])
        pair = []
        if i - 1 < len(seq):
            pair.append(seq[i - 1])
        if i < len(seq):
            pair.append(seq[i])
        # Prefer a surface that is not a published anchor / stop surface.
        choices = [pk for pk in pair if pk not in fixed] or pair
        # Prefer the surface with the larger semi.
        pk = max(choices, key=lambda k: semis.get(k, 0.0))
        old = semis.get(pk, 0.0)
        new = max(old * 0.98, floors.get(pk, 0.05))
        if new >= old - 1e-9:
            # Push the other adjacent surface if this one is at its floor.
            for other in pair:
                if other != pk and semis.get(other, 0.0) > floors.get(other, 0.05) + 1e-9:
                    semis[other] = max(semis[other] * 0.98, floors.get(other, 0.05))
                    log.append({"iter": it, "gap_after": bad["after"],
                                "reduced": other, "from": semis[other] / 0.98,
                                "to": semis[other]})
                    break
            else:
                break
        else:
            semis[pk] = new
            log.append({"iter": it, "gap_after": bad["after"], "min_gap_mm": bad["min_mm"],
                        "reduced": pk, "from": old, "to": new})
    return semis, log, geometry(ir_lab.make_ir(ex, scale, {k: v / scale for k, v in semis.items()}))


def main():
    results = json.loads((ROOT / "exact_results.json").read_text(encoding="utf8"))
    by_emb = {r["embodiment"]: r for r in results}
    outdir = ROOT / "candidates"
    outdir.mkdir(exist_ok=True)
    summary = []
    for emb in range(1, 9):
        ex = lab.get_example(emb)
        scale = lab.TARGET["efl_mm"] / ex["meta"]["f_mm"]
        seq = ir_lab.lens_sequence(ex)
        res = by_emb[emb]
        semis_scaled = {int(k): v for k, v in res["semis_scaled"].items()}
        stops = ex["stops"]
        semis_patent_scaled = {}
        for k in seq:
            semis_patent_scaled[k] = semis_scaled[k]
        # Transfer internal stops to the following lens-front surface.
        if "S1" in stops:
            l3f = seq[4]  # L3 front
            semis_patent_scaled[l3f] = semis_scaled[stops["S1"]["surface"]]
        if "S2" in stops:
            l5f = seq[8]
            semis_patent_scaled[l5f] = semis_scaled[stops["S2"]["surface"]]
        # Enforce schema: EPD/2 <= first clear semi-diameter.
        l1f = seq[0]
        enlarged_first = False
        if semis_patent_scaled[l1f] < lab.EPD_TARGET / 2:
            semis_patent_scaled[l1f] = lab.EPD_TARGET / 2
            enlarged_first = True
        # Geometry (edge-thickness) guard: unknown semis are reduced first, then
        # anchors/stop surfaces only if necessary.
        anchors = [seq[0], seq[10], seq[11], seq[13]]
        fixed = set(anchors)
        floors = {k: 0.25 for k in seq}
        floors[seq[0]] = max(lab.EPD_TARGET / 2, lab.EPD_TARGET / 2) / scale
        for key in ("S1", "S2"):
            if key in stops:
                surf = stops[key]["surface"]
                # following lens-front surface
                nxt = [s for s in seq if s > surf][0]
                fixed.add(nxt)
                floors[nxt] = stops[key]["effective_radius_mm"]
        for k in anchors:
            floors[k] = max(floors.get(k, 0.25), 0.70 * semis_patent_scaled[k])
        for k in seq:
            if k in fixed:
                floors[k] = max(floors.get(k, 0.05), 0.98 * semis_patent_scaled[k])
        semis_patent_scaled, geo_log, geo = geometry_safe(
            ex, scale, semis_patent_scaled, fixed, floors)
        semis_unscaled = {k: v / scale for k, v in semis_patent_scaled.items()}
        note = ("Internal stops S1/S2 transferred to L3/L5 front surfaces using published "
                "effective radii. ")
        if geo_log:
            note += ("Clear semi-diameters were reduced by the geometry/edge-thickness "
                     "guard; see candidate_engine_summary.json geometry_log. ")
        if "S2" not in stops:
            note += "No S2 stop exists in this embodiment (single internal stop). "
        if enlarged_first:
            note += ("Published Y11 effective radius is below the target F/1.85 "
                     "entrance-pupil radius; S1 clear semi was enlarged to EPD/2. ")
        note += (
            "Seed-candidate status: this is an adaptation approximation (the patent's "
            "three-stop geometry is represented in the engine IR by a single front stop "
            "and internal-stop clear semi-diameters; clear apertures use derived Y "
            "anchors and estimated bundle maxima). It is NOT validated to satisfy the "
            "full-field or MTF target and does NOT strictly pass them; it is intended "
            "only as a search seed. "
        )
        lens = ir_lab.make_ir(
            ex, scale, semis_unscaled,
            name=f"7P EP4148478B1 Emb{emb} anchor-adapted",
            tag=f"search-ep-patent-emb{emb}",
            source_note=note,
        )
        path = outdir / f"ep4148478b1-emb{emb}-anchor.json"
        path.write_text(json.dumps(lens, indent=2, ensure_ascii=False), encoding="utf8")
        try:
            validate(lens)
            v = "schema_ok"
        except Exception as e:  # noqa: BLE001
            v = f"schema_error: {type(e).__name__}: {e}"
        try:
            g = geometry(lens)
            geo = {"valid": g["valid"], "ttl_mm": g["ttl_mm"],
                   "min_gap_mm": g["min_gap_mm"]}
        except Exception as e:  # noqa: BLE001
            geo = {"error": f"{type(e).__name__}: {e}"}
        entry = {"embodiment": emb, "file": str(path.relative_to(ROOT)),
                 "validate": v, "geometry": geo, "enlarged_first": enlarged_first,
                 "geometry_log": geo_log,
                 "semis_scaled_mm": {str(k): round(v, 5) for k, v in sorted(semis_patent_scaled.items())}}
        try:
            fo = ir_lab.run_engine(lens, "first_order")
            entry["first_order"] = {k: fo[k] for k in ("efl_mm", "f_number", "ttl_mm")}
        except Exception as e:  # noqa: BLE001
            entry["first_order"] = {"error": f"{type(e).__name__}: {e}"}
        try:
            sp = ir_lab.run_engine(lens, "spot")
            entry["spot"] = sp["spot_um"]
        except Exception as e:  # noqa: BLE001
            entry["spot"] = {"error": f"{type(e).__name__}: {e}"}
        summary.append(entry)
        print(json.dumps(entry, ensure_ascii=False))
    (ROOT / "candidate_engine_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
