"""Extract text from a downloaded patent PDF into a UTF-8 .txt file.

Usage: python extract_pdf.py <pdf> [out.txt]
Uses PyMuPDF (fitz).  Some Chinese patent PDFs lack a usable ToUnicode map, so
CJK glyphs can come out garbled while Latin letters and digits stay readable.
"""
import pathlib
import sys

import fitz  # PyMuPDF


def main():
    src = pathlib.Path(sys.argv[1])
    out = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_suffix(".txt")
    doc = fitz.open(src)
    chunks = []
    for i, page in enumerate(doc):
        chunks.append(f"\n===== PAGE {i + 1} =====\n")
        chunks.append(page.get_text())
    out.write_text("".join(chunks), encoding="utf8")
    print(out, len(chunks))


if __name__ == "__main__":
    main()
