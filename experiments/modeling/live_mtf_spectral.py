"""Optional F/C-line (486/656 nm) live-pupil MTF for the primary candidates."""
import json
import pathlib
import sys
import warnings

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments" / "modeling"))
import live_mtf as lm  # noqa: E402

CANDIDATES = [
    ("ep_emb2_anchor", ROOT / "experiments/ep-patent/candidates/ep4148478b1-emb2-anchor.json",
     ("chief_ray", "centroid")),
    ("ep_emb5_anchor", ROOT / "experiments/ep-patent/candidates/ep4148478b1-emb5-anchor.json",
     ("chief_ray", "centroid")),
    ("us_ex3_field08", ROOT / "experiments/us-patent/candidates/us11635587-ex3-field08-seed.json",
     ("chief_ray", "centroid")),
    ("web_latest", ROOT / "experiments/web-seeds/candidates/cn114721126a-emb2-adapted.json",
     ("chief_ray", "centroid")),
    ("ep_emb2_opt2", ROOT / "experiments/ep-patent/candidates/ep4148478b1-emb2-opt2.json",
     ("chief_ray",)),
    ("ep_emb5_opt2", ROOT / "experiments/ep-patent/candidates/ep4148478b1-emb5-opt2.json",
     ("chief_ray",)),
]

results = []
for label, path, strategies in CANDIDATES:
    print("evaluating", label)
    res = lm.evaluate_candidate(
        path, fields=(0.0, 0.3, 0.5, 0.8), wavelengths=(0.486, 0.656),
        strategies=strategies, num_rays=32, frequency_lp_mm=125.0,
    )
    res["label"] = label
    results.append(res)

out = ROOT / "experiments/modeling/live_mtf_spectral.json"
out.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf8")
print("wrote", out)
