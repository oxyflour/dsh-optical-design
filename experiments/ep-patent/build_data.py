"""Parse EP4148478B1 (Largan) embodiments 1-8 from the local Google Patents HTML.

Outputs experiments/ep-patent/patent_examples.json with full surface tables,
aspheric coefficients A4-A30, stop effective radii and first-order metadata.
The parser repairs obvious HTML/OCR corruptions and records every repair.
"""
import json
import pathlib
import re

from bs4 import BeautifulSoup

ROOT = pathlib.Path(__file__).resolve().parent
HTML = pathlib.Path(r"C:\Users\oxyfl\AppData\Local\Temp\EP4148478B1.html")

# Table indexes in the local HTML snapshot (surface table, then 3 asphere tables).
EMB_TABLES = {
    1: (0, [1, 2, 3]),
    2: (4, [5, 6, 7]),
    3: (9, [10, 11, 12]),
    4: (14, [15, 16, 17]),
    5: (19, [20, 21, 22]),
    6: (24, [25, 26, 27]),
    7: (29, [30, 31, 32]),
    8: (34, [35, 36, 37]),
}

REPAIRS = []


def clean(text):
    return " ".join(text.split())


def parse_number(token, where, fixes=None):
    """Parse a patent number, tolerating OCR artifacts (spaces, B for 8, etc.)."""
    original = token
    s = token.strip().replace(" ", "")
    s = s.replace("\u2212", "-")
    if s in ("", "-", "Plano", "Piano", "ASP", "Infinity"):
        return None
    # OCR: stray spaces already removed; 'B' usually is the digit 8 in the mantissa,
    # e.g. -1.33374440BE-03 -> -1.333744408E-03, and -B.994... -> -8.994...
    if "B" in s:
        s2 = s.replace("B", "8")
        REPAIRS.append({"where": where, "kind": "ocr-digit-B->8",
                        "original": original, "repaired": s2})
        s = s2
    # OCR: 'l' or 'I' can appear where digit 1 belongs in the exponent.
    s = s.replace("l", "1").replace("I", "1")
    try:
        return float(s)
    except ValueError:
        raise ValueError(f"cannot parse number {original!r} at {where}") from None


def cell_texts(tr):
    return [clean(c.get_text(" ", strip=True)) for c in tr.find_all(["th", "td"])]


def parse_surface_table(table):
    rows = [cell_texts(tr) for tr in table.find_all("tr")]
    meta = {}
    surfaces = []
    for i, cells in enumerate(rows):
        if not cells:
            continue
        joined = " | ".join(cells)
        if i == 0:
            continue
        if "f = " in joined and "Fno" in joined:
            m = re.search(r"f\s*=\s*([0-9.]+)\s*mm.*?Fno\s*=\s*([0-9.]+).*?HFOV\s*=\s*([0-9.]+)", joined)
            if m:
                meta = {"f_mm": float(m.group(1)), "fno": float(m.group(2)),
                        "hfov_deg": float(m.group(3))}
            continue
        if "Effective radius" in joined or "Reference wavelength" in joined:
            continue
        # Numeric surface row starts with an integer.
        if not re.match(r"^\d+$", cells[0]):
            continue
        idx = int(cells[0])
        label = cells[1] if len(cells) > 1 else ""
        # Locate the radius value: for "Object" the radius is 'Plano'/'Piano'.
        # General row layout: idx, label, radius, [ASP], thickness, [material,index,abbe,focal]
        rest = cells[2:]
        radius_token = rest[0] if rest else ""
        radius = parse_number(radius_token, f"surface {idx} radius")
        is_asp = False
        pos = 1
        if pos < len(rest) and rest[pos].upper() == "ASP":
            is_asp = True
            pos += 1
        thickness_token = rest[pos] if pos < len(rest) else ""
        thickness = parse_number(thickness_token, f"surface {idx} thickness")
        material = None
        nd = vd = focal = None
        after = rest[pos + 1:]
        if after:
            material = after[0] or None
        nums = [parse_number(a, f"surface {idx} extra") for a in after[1:]]
        nums = [n for n in nums if n is not None]
        if len(nums) >= 1:
            nd = nums[0]
        if len(nums) >= 2:
            vd = nums[1]
        if len(nums) >= 3:
            focal = nums[2]
        surfaces.append({
            "surface": idx,
            "label": label,
            "radius_mm": radius,
            "is_asphere": is_asp,
            "thickness_mm": thickness,
            "material": material,
            "nd": nd,
            "vd": vd,
            "focal_mm": focal,
        })
    return meta, surfaces


def parse_asphere_tables(tables):
    """Return {surface: {'conic': k, 'A4':..., ..., 'A30':...}}."""
    data = {}
    for table in tables:
        rows = [cell_texts(tr) for tr in table.find_all("tr")]
        if not rows:
            continue
        # First row is the table caption ("Table N - Aspheric Coefficients").
        hi = next(i for i, r in enumerate(rows) if r and r[0].startswith("Surface"))
        header = rows[hi]
        cols = []
        for j, h in enumerate(header[1:], start=1):
            if re.match(r"^\d+$", h):
                cols.append((j, int(h)))
        for row in rows[hi + 1:]:
            key = row[0].replace(" ", "").replace("=", "")
            if not key:
                continue
            if key in ("k", "K"):
                field = "conic"
            else:
                key = key.replace("AB", "A8")  # OCR: AB = A8
                m = re.match(r"^A(\d+)$", key)
                if not m:
                    raise ValueError(f"unknown asphere row key {row[0]!r}")
                field = "A" + m.group(1)
            for j, surf in cols:
                tok = row[j] if j < len(row) else ""
                where = f"surface {surf} {field}"
                if tok.strip() == "":
                    continue
                val = parse_number(tok, where)
                if val is None:
                    continue
                d = data.setdefault(surf, {})
                d[field] = val
    return data


def main():
    soup = BeautifulSoup(HTML.read_text(encoding="utf8"), "lxml")
    tables = soup.find_all("table")
    examples = []
    text = " ".join(soup.get_text(" ", strip=True).split())

    for emb, (stab, atabs) in EMB_TABLES.items():
        meta, surfaces = parse_surface_table(tables[stab])
        asphere = parse_asphere_tables([tables[i] for i in atabs])
        # Stop radii from the surface-table caption text, in document order.
        # Locate the table's own caption region by scanning the surface table rows.
        caption = " ".join(" ".join(cell_texts(tr)) for tr in tables[stab].find_all("tr"))
        stops = {}
        for m in re.finditer(r"Effective radius of Surface (\d+)\s*\(stop (S\d)\)\s*is\s*([0-9.]+)\s*mm", caption):
            stops[m.group(2)] = {"surface": int(m.group(1)), "effective_radius_mm": float(m.group(3))}
        # Lens elements: rows labeled Lens N with ASP, map to lens number.
        lens_rows = [s for s in surfaces if s["label"].startswith("Lens ")]
        asp_surfs = sorted(asphere)
        # Every aspheric table surface must belong to a lens surface and vice versa.
        lens_surface_ids = []
        for s in surfaces:
            if s["is_asphere"]:
                lens_surface_ids.append(s["surface"])
        assert sorted(lens_surface_ids) == asp_surfs, (emb, lens_surface_ids, asp_surfs)
        examples.append({
            "embodiment": emb,
            "table_caption": clean(tables[stab].find_all("tr")[0].get_text(" ", strip=True)),
            "meta": meta,
            "surfaces": surfaces,
            "asphere": {str(k): v for k, v in sorted(asphere.items())},
            "stops": stops,
            "lens_count": len(lens_rows),
            "aspheric_surface_count": len(asp_surfs),
        })

    out = {
        "patent": "EP4148478B1",
        "assignee": "Largan Precision Co Ltd",
        "source_html": str(HTML),
        "reference_wavelength_nm": 587.6,
        "design_wavelengths_nm": [486, 588, 656],
        "stop_order": ["ST (aperture stop, before L1)", "S1 (between L2 and L3)", "S2 (between L4 and L5, table surface 11)"],
        "repairs": REPAIRS,
        "examples": examples,
    }
    (ROOT / "patent_examples.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
    print("wrote patent_examples.json; repairs:", json.dumps(REPAIRS, indent=2))
    for ex in examples:
        m = ex["meta"]
        print(f"Emb{ex['embodiment']}: f={m.get('f_mm')} Fno={m.get('fno')} HFOV={m.get('hfov_deg')} "
              f"lenses={ex['lens_count']} aspheres={ex['aspheric_surface_count']} stops={ex['stops']}")


if __name__ == "__main__":
    main()
