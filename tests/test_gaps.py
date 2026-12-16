"""Target-gap calculations used by the workbench."""
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
from gaps import build_gap  # noqa: E402


class GapTests(unittest.TestCase):
    def setUp(self):
        self.target = json.loads((ROOT / "examples" / "7p-target.json").read_text(encoding="utf8"))
        self.lens = json.loads((ROOT / "examples" / "7p-seed.json").read_text(encoding="utf8"))
        self.lens["image_height_mm"] = self.target["image_height_mm"]
        self.settings = {
            "device": "cpu", "pixel_pitch_um": 1.0, "wavelength_um": 0.55,
            "pupil_grid": 32, "curve": False, "ray_aiming": "robust",
        }
        self.metrics = {
            "mode": "mtf", "backend": "optiland", "settings": self.settings,
            "efl_mm": 5.52, "f_number": 1.85, "ttl_mm": 6.8,
            "image_height_real_mm": 5.16, "paraxial_focus_offset_mm": 0.0,
            "mtf": [
                {"field": 0.0, "frequency_lp_mm": 125.0, "sagittal": 0.84, "tangential": 0.84},
                {"field": 0.3, "frequency_lp_mm": 125.0, "sagittal": 0.80, "tangential": 0.79},
                {"field": 0.5, "frequency_lp_mm": 125.0, "sagittal": 0.73, "tangential": 0.701},
                {"field": 0.8, "frequency_lp_mm": 125.0, "sagittal": 0.67, "tangential": 0.66},
            ],
        }

    def make_run(self):
        return {"id": "run-1", "kind": "analyze", "status": "ok",
                "created": "2026-01-01T00:00:00+00:00", "result": self.metrics}

    def test_full_target_gap(self):
        gap = build_gap(self.lens, self.target, [self.make_run()])
        summary = gap["summary"]
        self.assertTrue(summary["available"])
        self.assertTrue(summary["mtf_complete"])
        self.assertEqual(summary["mtf_fields_total"], 4)
        self.assertEqual(summary["mtf_fields_pass"], 3)
        self.assertEqual(summary["mtf_rows_pass"], 7)
        self.assertEqual(summary["worst_field"], 0.5)
        self.assertEqual(summary["worst_orientation"], "tangential")
        self.assertAlmostEqual(summary["worst_gap"], 0.701 - 0.72)
        self.assertTrue(summary["ttl_pass"])
        self.assertTrue(summary["config_pass"])
        self.assertFalse(summary["mtf_all_pass"])
        self.assertIsNotNone(summary["merit"])
        self.assertEqual(gap["target"]["mtf_frequency_lp_mm"], 125.0)

    def test_missing_run_and_nominal_targets(self):
        gap = build_gap(self.lens, self.target, [])
        summary = gap["summary"]
        self.assertFalse(summary["available"])
        self.assertFalse(summary["mtf_complete"])
        self.assertIsNone(summary["ttl_pass"])
        self.assertTrue(summary["config_pass"])
        efl = next(row for row in gap["measurements"] if row["key"] == "efl_mm")
        self.assertEqual(efl["status"], "missing")
        self.assertIsNone(efl["actual"])
        self.assertEqual([row["status"] for row in gap["mtf"]], ["missing"] * 4)

    def test_first_order_run_is_not_mistaken_for_mtf(self):
        self.metrics = {
            "mode": "first_order", "backend": "paraxial", "settings": self.settings,
            "efl_mm": 5.52, "f_number": 1.85, "ttl_mm": 6.8,
            "image_height_real_mm": None, "paraxial_focus_offset_mm": 0.0, "mtf": [],
        }
        gap = build_gap(self.lens, self.target, [self.make_run()])
        summary = gap["summary"]
        self.assertTrue(summary["available"])
        self.assertFalse(summary["mtf_complete"])
        self.assertTrue(summary["ttl_pass"])
        self.assertIsNone(summary["merit"])
        self.assertEqual(gap["source"]["mode"], "first_order")

    def test_wrong_frequency_is_incomplete(self):
        for row in self.metrics["mtf"]:
            row["frequency_lp_mm"] = 62.5
        gap = build_gap(self.lens, self.target, [self.make_run()])
        self.assertFalse(gap["summary"]["mtf_complete"])
        self.assertEqual([row["status"] for row in gap["mtf"]], ["missing"] * 4)

    def test_latest_complete_run_wins(self):
        older = self.make_run()
        older["id"] = "older"
        newer = self.make_run()
        newer["id"] = "newer"
        newer["result"]["mtf"][0]["sagittal"] = 0.82
        newer["result"]["mtf"][0]["tangential"] = 0.82
        gap = build_gap(self.lens, self.target, [newer, older])
        self.assertEqual(gap["source"]["run_id"], "newer")
        self.assertFalse(gap["mtf"][0]["pass"])


if __name__ == "__main__":
    unittest.main()
