"""More flexible embodiment-stat extraction for cached Google Patents pages."""
import re
import sys

sys.path.insert(0, "experiments/web-seeds")
import gpatent_scan as G

STAT_FLEX = re.compile(
    r"f\s*=\s*([0-9.]+)\s*mm[^\d]{0,50}?(?:Fno(?:\([^)]*\))?|FNO|F#)\s*=\s*([0-9.]+)"
    r"[^\d]{0,50}?(?:HFOV|FOV)\s*=\s*([0-9.]+)",
    re.I,
)
TABLE_FLEX = re.compile(
    r"f\s*\[\s*mm\s*\]\s*([0-9.]+).{0,400}?Fno\s*([0-9.]+).{0,400}?"
    r"HFOV\s*\[\s*deg\.?\s*\]\s*([0-9.]+)",
    re.I | re.S,
)
CN_FLEX = re.compile(
    r"f\s*[=＝]\s*([0-9.]+)\s*mm.{0,80}?(?:FNO|Fno|光圈数|光圈值)\s*[=＝]\s*([0-9.]+)"
    r".{0,80}?(?:HFOV|半视场角|最大视场角的一半)\s*[=＝]?\s*([0-9.]+)",
    re.I | re.S,
)


def stats(html):
    text = re.sub(r"<[^>]+>", " ", html).replace("&nbsp;", " ")
    text = re.sub(r"[ \t]+", " ", text)
    out = []
    for rx in (STAT_FLEX, TABLE_FLEX, CN_FLEX, G.STAT_RE):
        for m in rx.finditer(text):
            try:
                out.append(tuple(float(x) for x in m.groups()))
            except ValueError:
                continue
    return list(dict.fromkeys(out))


if __name__ == "__main__":
    pubs = sys.argv[1:]
    for pub in pubs:
        try:
            html = G.page(pub)
            st = stats(html)
            seven = bool(re.search(r"seven lens|七(?:片|枚)|seventh lens element", html, re.I))
            hits = [s for s in st if 5.1 <= s[0] <= 5.85 and 1.6 <= s[1] <= 2.05 and 40 <= s[2] <= 46]
            print(pub, "seven=", seven, "n=", len(st), "hits=", hits)
            print("   all:", st)
        except Exception as exc:  # noqa: BLE001
            print(pub, "ERR", exc)
