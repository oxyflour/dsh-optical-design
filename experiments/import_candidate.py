"""Import a complete lens IR JSON into the running optical library service."""
import json
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
service = json.loads((ROOT / "service.json").read_text(encoding="utf8"))
if len(sys.argv) < 3:
    raise SystemExit("usage: import_candidate.py <lens.json> <tag>")
lens = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf8"))
tag = sys.argv[2]
body = {"op": "import", "args": {"lens": lens, "tag": tag}}
request = urllib.request.Request(
    service["base"] + "/api",
    data=json.dumps(body, ensure_ascii=False).encode("utf8"),
    headers={
        "Content-Type": "application/json",
        "Authorization": "Bearer " + service["token"],
    },
    method="POST",
)
try:
    with urllib.request.urlopen(request, timeout=60) as response:
        result = json.load(response)
except Exception as exc:  # noqa: BLE001
    raise SystemExit(f"import failed: {exc}") from exc
if not result.get("ok"):
    raise SystemExit(f"import rejected: {result.get('error')}")
data = result.get("data", {})
print(json.dumps({
    "id": data.get("id"),
    "name": data.get("name"),
    "parent_id": data.get("parent_id"),
    "tag": data.get("tag"),
}, ensure_ascii=False))
