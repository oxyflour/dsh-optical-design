"""Populate target-frequency 550 nm MTF runs for every library design that
does not yet have one, so the workbench can show target gaps for all
prescriptions.  Runs are stored through the same App operation used by the
service; this script is safe to rerun and skips designs already covered.
"""
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
from service import App  # noqa: E402

DB = pathlib.Path.home() / ".dsh" / "optical-design" / "library.sqlite3"
SETTINGS = {
    "device": "cpu",
    "pixel_pitch_um": 1.0,
    "wavelength_um": 0.55,
    "pupil_grid": 32,
    "curve": False,
    "ray_aiming": "robust",
}

app = App(str(DB))
rows = app.call("list", {})
missing = [row for row in rows if not (row.get("gap") or {}).get("mtf_complete")]
print(f"designs={len(rows)} missing_target_mtf={len(missing)}", flush=True)
for index, row in enumerate(missing, 1):
    print(f"[{index}/{len(missing)}] {row['id']} {row['name'][:72]}", flush=True)
    started = time.perf_counter()
    try:
        run = app.call("analyze", {
            "id": row["id"],
            "backend": "optiland",
            "mode": "mtf",
            "settings": SETTINGS,
        })
        print(f"  ok run={run['id']} elapsed={time.perf_counter() - started:.1f}s", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"  ERROR {type(exc).__name__}: {str(exc)[:400]}", flush=True)
print("done", flush=True)
