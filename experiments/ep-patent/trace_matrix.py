"""Traceability matrix for the eight anchor-adapted IR candidates using the
same single-stop Optiland backend as the shared engine.

For each normalized field, report how many of the 91 hexapolar rays (5 rings)
are finite at the image, how many are un-vignetted (intensity > 0), and the
first surface where any ray becomes non-finite.  A field is engine-spot-usable
only when all 91 rays are finite.
"""
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import ir_lab  # noqa: E402

FIELDS = [0.0, 0.3, 0.5, 0.7, 0.8, 1.0]


def main():
    rows = []
    for emb in range(1, 9):
        lens = json.loads((ROOT / "candidates" /
                           f"ep4148478b1-emb{emb}-anchor.json").read_text(encoding="utf8"))
        o = ir_lab.lens_to_optic(lens)
        entry = {"embodiment": emb, "fields": {}}
        for f in FIELDS:
            stats = ir_lab.trace_field(o, lens, f, 0.5876, 5)
            first_drop = None
            for s in stats:
                if s["finite"] < 91:
                    first_drop = s["surface"]
                    break
            entry["fields"][f"{f:.1f}"] = {
                "finite_at_image": stats[-1]["finite"],
                "unvignetted_at_image": stats[-1]["unvignetted"],
                "first_surface_with_failed_ray": first_drop,
            }
        engine_spot_fields = [0.0, 0.3, 0.5, 0.7, 1.0]
        entry["engine_spot_first_failing_field"] = next(
            (f for f in engine_spot_fields if entry["fields"][f"{f:.1f}"]["finite_at_image"] < 91), None)
        rows.append(entry)
        print(json.dumps(entry, ensure_ascii=False))
    (ROOT / "trace_matrix.json").write_text(json.dumps(rows, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
