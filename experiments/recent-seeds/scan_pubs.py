"""Scan Google Patents pages for 7P + f/Fno/HFOV stats and report."""
import sys
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scan_lib as S  # noqa: E402


def main():
    for pub in sys.argv[1:]:
        try:
            html = S.page(pub)
        except Exception as exc:  # noqa: BLE001
            print(f"{pub} FETCH ERR {exc}")
            continue
        st = S.stats(html)
        h = S.hits(st)
        print(f"\n=== {pub} seven={S.is_seven(html)} nstats={len(st)} hits={h}")
        for s in st:
            print("   ", s)
        if not st:
            # try to show paragraph snippets with f= / Fno
            import re
            t = S.text_of(html)
            for m in re.finditer(r"f\s*=\s*[0-9.]+\s*mm", t):
                print("   raw:", t[max(0, m.start() - 60): m.end() + 120].replace("\n", " ")[:240])
                break
            print("   len", len(html))


if __name__ == "__main__":
    main()
