"""Call the shared optical service (read/analyze/import) and print JSON.

Usage: python service_call.py '<op>' '<json args>' [pretty]
The token/base URL come from experiments/service.json.  Never prints the token.
"""
import json
import pathlib
import sys
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
service = json.loads((ROOT / "experiments" / "service.json").read_text(encoding="utf8"))


def call(op, args):
    body = {"op": op, "args": args}
    req = urllib.request.Request(
        service["base"] + "/api",
        data=json.dumps(body, ensure_ascii=False).encode("utf8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + service["token"],
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=600) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        return {"ok": False, "http_status": exc.code, "error": exc.read().decode("utf8", "replace")}


if __name__ == "__main__":
    op = sys.argv[1]
    args = {}
    if len(sys.argv) > 2:
        raw = sys.argv[2]
        if raw.startswith("@"):
            raw = pathlib.Path(raw[1:]).read_text(encoding="utf8")
        args = json.loads(raw)
    result = call(op, args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
