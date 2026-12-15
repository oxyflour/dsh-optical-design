"""Compare Optiland aiming modes with the stop-surface aimer, separating
finite (no-NaN) rays from live (intensity>0) rays.

This directly tests the engine's default paraxial aimer versus
`ray_tracer.set_aiming('robust'/'iterative')`.  It uses the standard
(engine-default) asphere intersection solver; the robust-intersection result
is reported by the other scripts.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "engine"))

import opt_core as C  # noqa: E402

DEFAULT_LENSES = [
    "7p-seed",
    "us11635587b2-ex1",
    "ep4148478b1-emb2",
    "experiments/ep-patent/candidates/ep4148478b1-emb2-anchor.json",
    "experiments/ep-patent/candidates/ep4148478b1-emb5-anchor.json",
    "experiments/us-patent/seeds/ex3-field08.json",
]


def spot_from_tr(tr):
    x = tr["x"][-1, :]
    y = tr["y"][-1, :]
    finite = tr["trace_valid"] & np.isfinite(x) & np.isfinite(y)
    live = tr["valid"] & np.isfinite(x) & np.isfinite(y)

    def rms(mask):
        if not mask.any():
            return None
        cx, cy = x[mask].mean(), y[mask].mean()
        return 1000.0 * float(np.sqrt(np.mean((x[mask] - cx) ** 2 + (y[mask] - cy) ** 2)))

    return {
        "trace_valid_frac": tr["coverage_trace"],
        "live_frac": tr["coverage_live"],
        "clear_frac": tr["coverage_clear"],
        "finite_rms_um": rms(finite),
        "live_rms_um": rms(live),
        "n_trace_fail": tr["n_trace_fail"],
    }


def one_lens(lens, modes=("paraxial", "robust", "iterative", "stop_surface"), fields=(0, .3, .5, .7, .8, 1.0)):
    out = {"name": lens.get("name"), "fields": {}}
    for mode in modes:
        o = C.build_optic(lens, stop_aimer=(mode == "stop_surface"))
        if mode not in ("stop_surface",):
            o.ray_tracer.set_aiming(mode)
        for f in fields:
            tr = C.trace_field(o, f, C._distribution("hexapolar", 5), 0.588, lens)
            key = f"{f:.1f}"
            if "error" in tr:
                out["fields"].setdefault(key, {})[mode] = {"error": tr["error"]}
            else:
                out["fields"].setdefault(key, {})[mode] = spot_from_tr(tr)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "logs" / "aimer_compare.json"))
    ap.add_argument("lenses", nargs="*", default=DEFAULT_LENSES)
    args = ap.parse_args()
    results = []
    for name in args.lenses:
        lens = C.load_seed(name) if name in C.SEED_PATHS else json.loads(pathlib.Path(name).read_text(encoding="utf8"))
        r = one_lens(lens)
        results.append(r)
        print("====", name, r["name"])
        for f, modes in r["fields"].items():
            def fmt(m):
                d = modes.get(m, {})
                if "error" in d:
                    return f"{m}=ERR"
                return (f"{m}[tr={d['trace_valid_frac']:.2f},live={d['live_frac']:.2f},"
                        f"fin={None if d['finite_rms_um'] is None else round(d['finite_rms_um'],1)},"
                        f"live_rms={None if d['live_rms_um'] is None else round(d['live_rms_um'],1)}]")
            print(f" field {f}: " + " | ".join(fmt(m) for m in ("paraxial", "robust", "iterative", "stop_surface")))
    pathlib.Path(args.out).write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf8")
    print("wrote", args.out)


if __name__ == "__main__":
    main()
