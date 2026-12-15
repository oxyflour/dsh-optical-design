"""0.8F solver/aimer comparison after the robust-intersection finding.

Configurations:
  standard_engine: engine build + engine robust aimer + standard EvenAsphere
  robust_stop:     optimizer stop-surface aimer + vectorized robust intersection

Both use the live_mtf live-pupil method (32x32 uniform, intensity-weighted
Zernike, live mask, 125 lp/mm).  trace_valid is reported separately from live
fill: trace-valid = finite ray state across surfaces; live = trace-valid AND
intensity>0.  A false-valid gap is a solver artifact; a trace-valid but not
live ray is real vignetting.
"""
import json
import pathlib
import sys
import warnings

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments" / "modeling"))
import live_mtf as lm  # noqa: E402

CANDIDATES = [
    ("ep_emb2_anchor", ROOT / "experiments/ep-patent/candidates/ep4148478b1-emb2-anchor.json"),
    ("ep_emb2_opt2", ROOT / "experiments/ep-patent/candidates/ep4148478b1-emb2-opt2.json"),
    ("ep_emb5_anchor", ROOT / "experiments/ep-patent/candidates/ep4148478b1-emb5-anchor.json"),
    ("ep_emb5_opt2", ROOT / "experiments/ep-patent/candidates/ep4148478b1-emb5-opt2.json"),
    ("us_ex3_field08", ROOT / "experiments/us-patent/candidates/us11635587-ex3-field08-seed.json"),
    ("web_latest", ROOT / "experiments/web-seeds/candidates/cn114721126a-emb2-adapted.json"),
]
CONFIGS = [
    ("standard_engine", dict(robust_intersection=False, stop_aimer=False)),
    ("robust_stop", dict(robust_intersection=True, stop_aimer=True)),
]

out = []
for label, path in CANDIDATES:
    rec = {"label": label, "file": str(path), "configs": {}}
    for cname, cfg in CONFIGS:
        rec["configs"][cname] = {}
        for wl in (0.55, 0.588):
            print("evaluating", label, cname, wl)
            res = lm.evaluate_candidate(
                path, fields=(0.8,), wavelengths=(wl,),
                strategies=("chief_ray", "centroid", "best_fit"),
                robust_intersection=cfg["robust_intersection"],
                stop_aimer=cfg["stop_aimer"], with_trace_valid=True,
            )
            rec["configs"][cname][f"{wl}"] = res["rows"]
    out.append(rec)

path_out = ROOT / "experiments/modeling/live_mtf_robust_0p8.json"
path_out.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
print("wrote", path_out)

for rec in out:
    print("\n==", rec["label"], "==")
    for cname in ("standard_engine", "robust_stop"):
        for wl in (0.55, 0.588):
            rows = rec["configs"][cname][f"{wl}"]
            for row in rows:
                if row.get("strategy") != "chief_ray":
                    continue
                if "error" in row:
                    print(f" {cname} wl={wl} chief ERR {row['error']} trace_valid={row.get('trace_valid_fraction')}")
                else:
                    print(f" {cname} wl={wl} chief fill={row['pupil_fill']:.3f} "
                          f"live={row['live_samples']}/{row['total_samples']} "
                          f"trace_valid={row.get('trace_valid_fraction'):.3f} "
                          f"NAeff={row['na_effective']:.3f} "
                          f"S/T={row['mtf_live_sagittal']:.3f}/{row['mtf_live_tangential']:.3f} "
                          f"cond={row['zernike_condition']:.1e}")
