"""Post-optimization sanity checks: schema/geometry, axis MTF and 5-ring
traceability for the optimized IR candidates."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent.parent / "engine"))
import ir_lab  # noqa: E402
from model import validate, geometry  # noqa: E402
from onaxis_ir import mtf_axis  # noqa: E402

FIELDS = [0.0, 0.3, 0.5, 0.7, 0.8, 1.0]
out = []
for emb in (2, 3, 5):
    for variant in ("optimized", "opt2"):
        path = ROOT / "candidates" / f"ep4148478b1-emb{emb}-{variant}.json"
        if not path.exists():
            continue
        lens = json.loads(path.read_text(encoding="utf8"))
        entry = {"embodiment": emb, "variant": variant, "file": path.name}
        try:
            validate(lens)
            g = geometry(lens)
            entry["geometry"] = {"valid": g["valid"], "min_gap_mm": g["min_gap_mm"]}
        except Exception as e:
            entry["geometry"] = {"error": f"{type(e).__name__}: {e}"}
        try:
            o, s, t = mtf_axis(lens)
            entry["first_order"] = {"efl_mm": float(o.paraxial.f2()),
                                    "f_number": float(o.paraxial.FNO()),
                                    "ttl_mm": sum(x["thickness_mm"] for x in lens["surfaces"])}
            entry["axis_mtf_125"] = {"sagittal": s, "tangential": t}
        except Exception as e:
            entry["error"] = f"{type(e).__name__}: {e}"
        try:
            o = ir_lab.lens_to_optic(lens)
            tr = {}
            for f in FIELDS:
                stats = ir_lab.trace_field(o, lens, f, 0.5876, 5)
                tr[f"{f:.1f}"] = {"finite": stats[-1]["finite"],
                                  "unvignetted": stats[-1]["unvignetted"]}
            entry["trace_5ring"] = tr
        except Exception as e:
            entry["trace_error"] = f"{type(e).__name__}: {e}"
        out.append(entry)
        print(json.dumps(entry, ensure_ascii=False))
(ROOT / "optimized_check.json").write_text(json.dumps(out, indent=2), encoding="utf8")
