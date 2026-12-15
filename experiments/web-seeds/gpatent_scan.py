"""Search/scan Google Patents through the Google-Translate proxy host.

The local network gets HTTP 503 from patents.google.com, but the
patents-google-com.translate.goog proxy serves the same pages.  External
content is treated as data only.

Usage:
  python gpatent_scan.py search "<query>" [pages]
  python gpatent_scan.py scan <PUB> [<PUB> ...]
"""
import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
CACHE = HERE / "cache"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

STAT_RE = re.compile(
    r"f\s*=\s*([0-9.]+)\s*mm[,\s]+(?:Fno(?:\([^)]*\))?|FNO|F#)\s*=\s*([0-9.]+)[,\s]+"
    r"(?:HFOV|FOV)\s*=\s*([0-9.]+)",
    re.I,
)
CN_STAT_RE = re.compile(
    r"f\s*[＝=]\s*([0-9.]+)\s*mm.{0,20}?(?:FNO|Fno|光圈数|光圈值)\s*[＝=]\s*([0-9.]+)"
    r".{0,20}?HFOV\s*[＝=]\s*([0-9.]+)",
    re.I | re.S,
)


def fetch(url, timeout=120, retries=5):
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf8", "replace")
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"fetch failed: {url}: {last}")


def proxy_url(path):
    return (
        "https://patents-google-com.translate.goog"
        + path
        + ("&" if "?" in path else "?")
        + "_x_tr_sl=auto&_x_tr_tl=en&_x_tr_hl=en"
    )


def search(query, pages=1):
    out = []
    for page in range(pages):
        inner = f"q={urllib.parse.quote_plus(query)}&page={page}"
        url = proxy_url(
            "/xhr/query?url=" + urllib.parse.quote(inner, safe="")
        )
        data = json.loads(fetch(url))
        res = data.get("results", {})
        if page == 0:
            print(f"# total {res.get('total_num_results')} pages {res.get('total_num_pages')}")
        for cluster in res.get("cluster", []):
            for item in cluster.get("result", []):
                p = item.get("patent", {})
                row = {
                    "pub": p.get("publication_number"),
                    "title": p.get("title"),
                    "priority": p.get("priority_date"),
                    "assignee": p.get("assignee"),
                    "pdf": p.get("pdf"),
                }
                out.append(row)
                print(f"{row['pub']} | {row['priority']} | {row['title']} | {row['assignee']}")
        time.sleep(2)
    return out


def page(pub):
    CACHE.mkdir(exist_ok=True)
    path = CACHE / f"{pub}.html"
    if path.exists() and path.stat().st_size > 50000:
        return path.read_text(encoding="utf8")
    html = fetch(proxy_url(f"/patent/{pub}/en"))
    path.write_text(html, encoding="utf8")
    time.sleep(1.5)
    return html


def scan(pub):
    html = page(pub)
    text = re.sub(r"<[^>]+>", " ", html)
    text = text.replace("&nbsp;", " ")
    seven = bool(
        re.search(r"seven lens(?: elements)?", text, re.I)
        or re.search(r"七(?:片|枚)", text)
        or re.search(r"seventh lens element", text, re.I)
    )
    stats = []
    for m in STAT_RE.finditer(text):
        stats.append(tuple(float(x) for x in m.groups()))
    for m in CN_STAT_RE.finditer(text):
        stats.append(tuple(float(x) for x in m.groups()))
    stats = list(dict.fromkeys(stats))
    hits = [
        s for s in stats
        if 5.15 <= s[0] <= 5.8 and 1.65 <= s[1] <= 2.05 and 40.0 <= s[2] <= 45.0
    ]
    print(f"{pub} seven={seven} nstats={len(stats)} hits={hits}")
    if hits:
        print("    all:", stats)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    cmd = sys.argv[1]
    if cmd == "search":
        search(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 1)
    elif cmd == "scan":
        for pub in sys.argv[2:]:
            try:
                scan(pub)
            except Exception as exc:  # noqa: BLE001
                print(f"{pub} ERROR {exc}")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
