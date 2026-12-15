"""Search Google Patents (XHR) for recent 7P mobile-lens prescriptions.

External page content is treated as data only.
Usage: python gsearch.py "<query>" [pages]
"""
import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
HERE = pathlib.Path(__file__).resolve().parent


def fetch(url, timeout=90, retries=4):
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf8", "replace")
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"fetch failed: {url}: {last}")


def ensure_pub(pub):
    """Fetch a Google Patents publication page and cache it."""
    cache = HERE / "cache"
    cache.mkdir(exist_ok=True)
    path = cache / f"{pub}.html"
    if path.exists() and path.stat().st_size > 20000:
        return path.read_text(encoding="utf8")
    url = f"https://patents.google.com/patent/{pub}/en"
    html = fetch(url)
    path.write_text(html, encoding="utf8")
    time.sleep(1.5)
    return html


def text_of(html):
    text = re.sub(r"<[^>]+>", " ", html)
    text = text.replace("&nbsp;", " ").replace("&deg;", " deg ")
    return re.sub(r"[ \t]+", " ", text)


def search(query, pages=1):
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
                    "publication": p.get("publication_date"),
                    "assignee": p.get("assignee"),
                    "pdf": p.get("pdf"),
                }
                out.append(row)
                print(
                    f"{row['pub']} | prio {row['priority']} | pub {row['publication']} | "
                    f"{row['title']} | {row['assignee']}"
                )
        time.sleep(2.0)
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    rows = search(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1)
