"""Download a PDF from a URL into raw/ (external data only)."""
import pathlib
import sys
import urllib.request

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)


def main():
    url, name = sys.argv[1], sys.argv[2]
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    print("got", len(data), data[:4])
    if data[:4] == b"%PDF":
        out = pathlib.Path(__file__).resolve().parent / "raw" / name
        out.write_bytes(data)
        print("saved", out)


if __name__ == "__main__":
    main()
