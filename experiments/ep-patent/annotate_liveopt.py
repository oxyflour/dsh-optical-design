"""Append final independent check metrics and limitations to the live-MTF
optimized candidate descriptions (in-place JSON descriptions)."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent
check = {e["name"]: e for e in json.loads((ROOT / "livemtf_check.json").read_text())}


def row(name, wl, field, strategy="chief_ray"):
    e = check[name]
    return next((r for r in e["rows"] if r.get("wavelength_um") == wl
                 and r.get("strategy") == strategy and r.get("field") == field), None)


def fmt(v):
    return "n/a" if v is None else f"{v:.3f}"


for emb in (2, 5):
    path = ROOT / "candidates" / f"ep4148478b1-emb{emb}-liveopt.json"
    if not path.exists():
        continue
    name = f"ep{emb}_liveopt"
    if name not in check:
        continue
    lens = json.loads(path.read_text(encoding="utf8"))
    desc = lens.get("source", {}).get("description", "")
    if "Final check (live-pupil MTF" in desc:
        continue
    parts = []
    for wl in (0.55, 0.588):
        parts.append(f"{wl} um:")
        for f in (0.0, 0.3, 0.5):
            r = row(name, wl, f)
            if r is None:
                continue
            if r.get("error"):
                parts.append(f"  f={f}: ERROR; fill={r.get('pupil_fill')}")
            else:
                parts.append(
                    f"  f={f}: S/T={fmt(r.get('mtf_live_sagittal'))}/"
                    f"{fmt(r.get('mtf_live_tangential'))}, fill={fmt(r.get('pupil_fill'))}")
    desc += " Final check (live-pupil MTF, chief_ray, 32x32): " + " | ".join(parts) + "."
    desc += (" 0.8F is NOT scored (chief_ray fill=0; stop/aperture repair pending). "
             "The target minima 0.83/0.79/0.72/0.66 are NOT met at 0.3/0.5; this is a "
             "research seed only, not a strict target-passing design.")
    if emb == 5:
        desc += (" The 550 nm axis MTF meets 0.83, but the 588 nm axis MTF falls from "
                 "0.784 to 0.774 as a trade-off; a hard 588 nm floor run accepted no "
                 "single-variable moves. Clear semi-diameters and EPD were held fixed; "
                 "only optical surfaces were changed and renormalized to EFL 5.52 mm.")
    if emb == 2:
        desc += (" This EP2 live-MTF candidate is not clearly better at 0.3F than EP2 opt2; "
                 "it was kept as an experimental seed and was not imported.")
    lens.setdefault("source", {})["description"] = desc
    path.write_text(json.dumps(lens, indent=2, ensure_ascii=False), encoding="utf8")
    print("updated", path.name)
