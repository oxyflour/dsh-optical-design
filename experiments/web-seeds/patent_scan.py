"""Scan public patents (Google Patents HTML) for 7P mobile-lens prescriptions.

Usage:
  python patent_scan.py search "<query>" [pages]
  python patent_scan.py scan <PUB> [<PUB> ...]
  python patent_scan.py cache <PUB>            # save raw HTML under cache/

The Google Patents HTML embeds embodiment tables as text, so no PDF parsing is
needed.  External page content is treated as data only.
"""
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
CACHE = HERE / "cache"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

EMB_RE = re.compile(
    r"f\s*=\s*([0-9.]+)\s*mm[,\s]+(?:Fno|FNO|F#)\s*=\s*([0-9.]+)[,\s]+"
    r"(?:HFOV|FOV|2?ω)\s*=\s*([0-9.]+)",
    re.I,
)


def fetch(url, timeout=90, retries=5):
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf8", "replace")
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(4 * (attempt + 1))
    raise RuntimeError(f"fetch failed: {url}: {last}")


def search(query, pages=1, sleep=3.0):
    out = []
    for page in range(pages):
        inner = f"q={urllib.parse.quote_plus(query)}&page={page}"
        url = "https://patents.google.com/xhr/query?url=" + urllib.parse.quote(inner, safe="")
        raw = fetch(url)
        data = json.loads(raw)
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
                print(
                    f"{row['pub']} | {row['priority']} | {row['title']} | {row['assignee']}"
                )
        time.sleep(sleep)
    return out


def patent_html(pub):
    CACHE.mkdir(exist_ok=True)
    path = CACHE / f"{pub}.html"
    if path.exists() and path.stat().st_size > 20000:
        return path.read_text(encoding="utf8")
    url = f"https://patents.google.com/patent/{pub}/en"
    html = fetch(url)
    path.write_text(html, encoding="utf8")
    time.sleep(2.0)
    return html


def scan(pub):
    html = patent_html(pub)
    text = re.sub(r"<[^>]+>", " ", html)
    text = text.replace("&nbsp;", " ")
    seven = bool(
        re.search(r"seven lens(?: elements)?", text, re.I)
        or re.search(r"七(?:片|枚)", text)
        or re.search(r"seventh lens element", text, re.I)
    )
    stats = []
    for m in EMB_RE.finditer(text):
        f, fno, fov = (float(x) for x in m.groups())
        stats.append((f, fno, fov))
    # de-duplicate preserving order
    stats = list(dict.fromkeys(stats))
    return seven, stats, len(html)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    cmd = sys.argv[1]
    if cmd == "search":
        search(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 1)
    elif cmd == "cache":
        for pub in sys.argv[2:]:
            print(pub, len(patent_html(pub)))
    elif cmd == "scan":
        for pub in sys.argv[2:]:
            try:
                seven, stats, n = scan(pub)
            except Exception as exc:  # noqa: BLE001
                print(f"{pub} ERROR {exc}")
                continue
            flag = []
            for f, fno, fov in stats:
                if 5.2 <= f <= 5.75 and 1.7 <= fno <= 2.0 and 40.5 <= fov <= 44.5:
                    flag.append((f, fno, fov))
            print(f"{pub} seven={seven} nstats={len(stats)} hits={flag}")
            if flag:
                print("    all:", stats)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
