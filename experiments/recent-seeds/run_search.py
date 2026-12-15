"""Run a batch of Google Patents queries (recent priority dates) and print hits."""
import json
import sys
import time
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scan_lib as S  # noqa: E402

QUERIES = [
    # Exact-ish prescription numbers in patents with tables as text
    '"f = 5.52"',
    '"f = 5.5" "Fno = 1.85"',
    '"f = 5.52 mm" "Fno = 1.85"',
    '"f = 5.53" "Fno = 1.85"',
    '"f = 5.54" "Fno = 1.85"',
    '"f = 5.55" "Fno = 1.85"',
    '"f = 5.5" "Fno = 1.8" "seven lens"',
    '"HFOV = 42.5" "Fno = 1.85"',
    '"HFOV = 42.4" "Fno = 1.85"',
    '"HFOV = 42.6" "Fno = 1.85"',
    'f=5.52 Fno=1.85',
    'f=5.52 "Fno=1.85"',
    '5.52 1.85 42.5 seven lens',
    '5.52mm 1.85 42.5',
    '"EFL = 5.52"',
    '"EFL=5.52"',
    '"f=5.52mm"',
    '焦距 5.52 光圈数 1.85 视场角 42.5 七片',
    '焦距5.52 光圈数1.85 半视场角42.5',
    '"Fno = 1.85" "HFOV = 42.5"',
    '"Fno=1.85" "HFOV=42.5"',
    '"Fno=1.85" "HFOV=42.4"',
    '"Fno=1.85" "HFOV=42.6"',
    '"Fno=1.8" "HFOV=42.5"',
]


def main():
    extra = "after=priority:20230101&before=priority:20261231"
    all_rows = []
    for q in QUERIES:
        try:
            total, rows = S.xsearch(q, 0, extra=extra)
        except Exception as exc:  # noqa: BLE001
            print(f"QUERY ERR {q}: {exc}")
            continue
        print(f"\n=== {q} === total={total}", flush=True)
        for r in rows:
            print(f"  {r['pub']} | prio {r['priority']} | {r['title']} | {r['assignee']}", flush=True)
            r["query"] = q
            all_rows.append(r)
        time.sleep(2.0)
    (HERE / "results" / "search_hits.json").write_text(
        json.dumps(all_rows, indent=2, ensure_ascii=False), encoding="utf8"
    )


if __name__ == "__main__":
    main()
