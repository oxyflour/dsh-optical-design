import json, pathlib
p=pathlib.Path(r"experiments/modeling/live_mtf_spectral.json")
data=json.loads(p.read_text(encoding="utf8"))
for c in data:
    for r in c.get("rows",[]):
        r["solver"]="standard_engine_robust_aimer"
p.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding="utf8")
print("updated", p)
