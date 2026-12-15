"""Helpers: Google Patents search + embodiment-stat extraction from cached pages."""
import json
import pathlib
import re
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


def page(pub):
    cache = HERE / "cache"
    cache.mkdir(exist_ok=True)
    path = cache / f"{pub}.html"
    if path.exists() and path.stat().st_size > 20000:
        return path.read_text(encoding="utf8")
    html = fetch(f"https://patents.google.com/patent/{pub}/en")
    path.write_text(html, encoding="utf8")
    time.sleep(1.2)
    return html


def xsearch(query, page_no=0, extra=""):
    inner = f"q={urllib.parse.quote_plus(query)}&page={page_no}"
    if extra:
        inner += "&" + extra
    url = "https://patents.google.com/xhr/query?url=" + urllib.parse.quote(inner, safe="")
    data = json.loads(fetch(url, timeout=45, retries=3))
    res = data.get("results", {})
    rows = []
    for cluster in res.get("cluster", []):
        for item in cluster.get("result", []):
            p = item.get("patent", {})
            rows.append({
                "pub": p.get("publication_number"),
                "title": p.get("title"),
                "priority": p.get("priority_date"),
                "publication": p.get("publication_date"),
                "assignee": p.get("assignee"),
                "pdf": p.get("pdf"),
            })
    return res.get("total_num_results"), rows


def text_of(html):
    text = re.sub(r"<[^>]+>", " ", html)
    text = text.replace("&nbsp;", " ").replace("&deg;", " deg ")
    return re.sub(r"[ \t]+", " ", text)


STAT_RE = re.compile(
    r"f\s*=\s*([0-9.]+)\s*mm[,\s]+(?:Fno|FNO|F#)\s*=\s*([0-9.]+)[,\s]+"
    r"(?:HFOV|FOV|2?ω)\s*=\s*([0-9.]+)",
    re.I,
)
TABLE_FLEX = re.compile(
    r"f\s*\[\s*mm\s*\]\s*([0-9.]+).{0,400}?Fno\s*([0-9.]+).{0,400}?"
    r"HFOV\s*\[\s*deg\.?\s*\]\s*([0-9.]+)",
    re.I | re.S,
)


def stats(html):
    text = text_of(html)
    out = []
    for rx in (STAT_RE, TABLE_FLEX):
        for m in rx.finditer(text):
            try:
                out.append(tuple(float(x) for x in m.groups()))
            except ValueError:
                continue
    return list(dict.fromkeys(out))


def is_seven(html):
    t = text_of(html)
    if re.search(r"seven lens(?: elements)?", t, re.I):
        return True
    if re.search(r"(?:first|1st)\s+lens.{0,200}seventh", t, re.I | re.S):
        return True
    if "七片" in t or "第七透镜" in t or "第七透鏡" in t:
        return True
    return False


def hits(st):
    return [
        (f, fno, fov) for (f, fno, fov) in st
        if 5.0 <= f <= 6.05 and 1.65 <= fno <= 2.05 and 39.0 <= fov <= 46.0
    ]
