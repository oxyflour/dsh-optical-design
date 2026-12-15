"""Parse US11635587B2 example tables from the locally saved Google Patents HTML.

Output: us11635587-examples.json (all lengths in mm, angles in degrees).
The parser is intentionally independent of the optical engine.
"""
from __future__ import annotations

import json
import pathlib
import re

from bs4 import BeautifulSoup

HERE = pathlib.Path(__file__).resolve().parent
HTML = pathlib.Path(r"C:\Users\oxyfl\AppData\Local\Temp\US11635587.html")
OUT = HERE / "us11635587-examples.json"


def norm(text: str) -> str:
    return (
        text.replace("\u2212", "-")
        .replace("\u2009", " ")
        .replace("\u00a0", " ")
        .replace("E-", "e-")
        .replace("E+", "e+")
        .strip()
    )


def rows(table):
    out = []
    for tr in table.find_all("tr"):
        cells = [norm(c.get_text(" ", strip=True)) for c in tr.find_all(["td", "th"])]
        if any(cells):
            out.append(cells)
    return out


def number(text: str):
    text = norm(text)
    if text.lower() in ("infinity", "inf", "∞"):
        return None  # infinite radius / distance
    return float(text)


def find_surface_tables(tables):
    result = []
    for t in tables:
        rs = rows(t)
        flat = " ".join(" ".join(r) for r in rs)
        if "(Object)" in flat and "Image Plane" in flat and "2*" in flat and "15*" in flat:
            result.append(t)
    return result


def find_meta_tables(tables):
    result = []
    for t in tables:
        flat = " ".join(" ".join(r) for r in rows(t))
        if re.search(r"TABLE\s+\d", flat) and re.search(r"Example\s+\d", flat) and "f =" in flat:
            result.append(t)
    return result


def parse_meta(table):
    txt = " ".join(" ".join(r) for r in rows(table))
    txt = re.sub(r"\s+", " ", txt)
    ex = int(re.search(r"Example\s+(\d+)", txt).group(1))
    def grab(name, pattern):
        m = re.search(pattern, txt)
        if not m:
            raise ValueError(f"missing {name} in: {txt[:200]}")
        return float(m.group(1))
    return {
        "index": ex,
        "f_mm": grab("f", r"f\s*=\s*([-+0-9.]+)"),
        "fno": grab("fno", r"Fno\s*=\s*([-+0-9.]+)"),
        "hfov_deg": grab("omega", r"ω\(°\)\s*=\s*([-+0-9.]+)"),
        "ih_mm": grab("ih", r"ih\s*=\s*([-+0-9.]+)"),
        "ttl_mm": grab("ttl", r"TTL\s*=\s*([-+0-9.]+)"),
    }


def parse_surface_table(table):
    stop = None
    surfaces = {}
    filter_rows = []
    for r in rows(table):
        joined = " ".join(r)
        if "(Object)" in joined:
            continue
        if "Image Plane" in joined:
            continue
        if "(Stop)" in joined:
            # distance to the next surface as printed (negative for front stop in this patent)
            stop = {"printed_d_mm": number(r[3]) if len(r) > 3 and r[3] else None}
            continue
        # surface rows have an empty leading cell in the patent tables
        m = None
        pos = None
        for pos, cell in enumerate(r):
            m = re.match(r"^(\d+)(\*?)$", cell.strip())
            if m:
                break
        if not m:
            continue
        idx = int(m.group(1))
        asphere = m.group(2) == "*"
        radius = number(r[pos + 1])
        d = number(r[pos + 2])
        nd = number(r[pos + 3]) if len(r) > pos + 3 and r[pos + 3] else None
        vd = number(r[pos + 4]) if len(r) > pos + 4 and r[pos + 4] else None
        rec = {"surface": idx, "radius_mm": radius, "d_mm": d, "asphere": asphere,
               "nd": nd, "vd": vd}
        if idx <= 15:
            surfaces[idx] = rec
        else:
            filter_rows.append(rec)
    return stop, surfaces, filter_rows


def parse_asphere_tables(tables):
    """Return a list of per-table dicts {surface_number: {'conic':k,'A4':...}}."""
    out = []
    for t in tables:
        rs = rows(t)
        if not rs:
            continue
        header = " ".join(rs[0])
        if not re.search(r"(Second|Third|Fourth|Fifth|Sixth|Seventh|Eighth|Ninth|Tenth|Eleventh|Twelfth|Thirteenth|Fourteenth|Fifteenth) Surface", header):
            continue
        # header cells contain e.g. 'Second Surface', 'Third Surface', ...
        ordinal = {"Second": 2, "Third": 3, "Fourth": 4, "Fifth": 5, "Sixth": 6,
                   "Seventh": 7, "Eighth": 8, "Ninth": 9, "Tenth": 10,
                   "Eleventh": 11, "Twelfth": 12, "Thirteenth": 13,
                   "Fourteenth": 14, "Fifteenth": 15}
        cols = []
        for cell in rs[0]:
            m = re.match(r"(Second|Third|Fourth|Fifth|Sixth|Seventh|Eighth|Ninth|Tenth|Eleventh|Twelfth|Thirteenth|Fourteenth|Fifteenth) Surface", cell)
            if m:
                cols.append(ordinal[m.group(1)])
        # rows: k, A4, ..., A20
        data = {}
        for r in rs[1:]:
            key = r[0].strip()
            if key not in ("k", "A4", "A6", "A8", "A10", "A12", "A14", "A16", "A18", "A20"):
                continue
            vals = [number(v) for v in r[1:1 + len(cols)]]
            data[key] = vals
        table_data = {}
        for j, surf in enumerate(cols):
            rec = table_data.setdefault(surf, {"conic": 0.0, "asphere": [0.0] * 9})
            if "k" in data:
                rec["conic"] = data["k"][j]
            for n, key in enumerate(["A4", "A6", "A8", "A10", "A12", "A14", "A16", "A18", "A20"]):
                if key in data:
                    rec["asphere"][n] = data[key][j]
        out.append(table_data)
    return out


def main():
    soup = BeautifulSoup(HTML.read_text(encoding="utf8", errors="replace"), "html.parser")
    tables = soup.find_all("table")
    metas = find_meta_tables(tables)
    surface_tables = find_surface_tables(tables)
    asphere_tables = parse_asphere_tables(tables)
    print("meta tables", len(metas), "surface tables", len(surface_tables),
          "asphere tables", len(asphere_tables))
    examples = []
    for k, (mt, st) in enumerate(zip(metas, surface_tables)):
        asphere = {}
        for part in asphere_tables[2 * k:2 * k + 2]:
            asphere.update(part)
        meta = parse_meta(mt)
        stop, surfaces, extra = parse_surface_table(st)
        ex = meta["index"]
        lens = []
        for i in range(2, 16):
            s = surfaces[i]
            a = asphere[i]
            lens.append({
                "patent_surface": i,
                "radius_mm": s["radius_mm"],
                "d_mm": s["d_mm"],
                "nd": s["nd"],
                "vd": s["vd"],
                "conic": a["conic"],
                "asphere_A4_A20": a["asphere"],
            })
        # remaining rows after surface 15: filter surfaces 18,19 and image plane
        post = extra
        filter_front = next((p for p in post if p["surface"] == 18), None)
        filter_back = next((p for p in post if p["surface"] == 19), None)
        exrec = {
            **meta,
            "source": "US11635587B2",
            "stop_printed_d_mm": stop["printed_d_mm"] if stop else None,
            "stop_interpretation": "aperture stop lies on the object side of L1 (patent text); printed d is negative",
            "surfaces_2_15": lens,
            "filter": {
                "front_radius_mm": filter_front["radius_mm"] if filter_front else None,
                "thickness_mm": filter_front["d_mm"] if filter_front else None,
                "nd": filter_front["nd"] if filter_front else None,
                "vd": filter_front["vd"] if filter_front else None,
                "to_image_after_filter_mm": filter_back["d_mm"] if filter_back else None,
            },
        }
        examples.append(exrec)
    OUT.write_text(json.dumps({"patent": "US11635587B2", "examples": examples},
                              indent=2, ensure_ascii=False), encoding="utf8")
    print("wrote", OUT)
    for e in examples:
        print(e["index"], e["f_mm"], e["fno"], e["hfov_deg"], e["ih_mm"], e["ttl_mm"],
              "stop d", e["stop_printed_d_mm"], "filter", e["filter"])


if __name__ == "__main__":
    main()
