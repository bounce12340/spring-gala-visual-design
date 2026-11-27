"""Run: python -m unittest discover -s tests -p 'test_*.py'"""
import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


quality = load_module("quality", "evaluate-quality.py")
content = load_module("content", "validate-content.py")


def fixture(name):
    return json.loads((ROOT / "examples" / name).read_text(encoding="utf-8"))


class QualityTests(unittest.TestCase):
    def setUp(self):
        self.report = fixture("qa-report.json")

    def test_example(self):
        result = quality.evaluate(self.report)
        self.assertEqual(result["weighted_score"], 96.25)
        self.assertEqual(result["delivery_status"], "pass")
        self.assertEqual(result["user_approval"], "pending")

    def test_critical_veto(self):
        self.report["defects"][0]["severity"] = "critical"
        self.assertEqual(quality.evaluate(self.report)["delivery_status"], "fail")

    def test_major_veto(self):
        self.report["defects"][0]["severity"] = "major"
        self.assertEqual(quality.evaluate(self.report)["delivery_status"], "fail")

    def test_missing_visual_inspection(self):
        self.report["visual_inspected"] = False
        self.assertEqual(quality.evaluate(self.report)["delivery_status"], "not_verified")

    def test_unknown_score(self):
        self.report["scores"]["readability"].update(status="not_verified", score=None)
        result = quality.evaluate(self.report)
        self.assertIsNone(result["weighted_score"])
        self.assertEqual(result["delivery_status"], "not_verified")

    def test_na_renormalization(self):
        self.report["series_task"] = self.report["edit_task"] = False
        for key in ("series_consistency", "editing_precision"):
            self.report["scores"][key].update(status="not_applicable", score=None)
        for key in ("series_consistency", "locked_elements"):
            self.report["verification"][key]["status"] = "not_applicable"
        self.assertEqual(quality.evaluate(self.report)["weighted_score"], 95.94)

    def test_na_core_rejected(self):
        self.report["scores"]["information_accuracy"].update(status="not_applicable", score=None)
        with self.assertRaises(ValueError):
            quality.evaluate(self.report)

    def test_required_check_cannot_be_na(self):
        self.report["verification"]["text_accuracy"]["status"] = "not_applicable"
        with self.assertRaises(ValueError):
            quality.evaluate(self.report)

    def test_unrounded_threshold(self):
        for entry in self.report["scores"].values():
            entry["score"] = 89.999
        result = quality.evaluate(self.report)
        self.assertEqual(result["weighted_score"], 90.0)
        self.assertEqual(result["delivery_status"], "fail")
        self.assertEqual(result["grade"], "B")

    def test_known_failure_precedes_unknown(self):
        self.report["visual_inspected"] = False
        self.report["gates"]["G2"]["status"] = "fail"
        self.assertEqual(quality.evaluate(self.report)["delivery_status"], "fail")


class ContentTests(unittest.TestCase):
    def setUp(self):
        self.request = fixture("design-request.json")

    def test_example(self):
        self.assertEqual(content.validate(self.request), [])

    def test_wrong_breakdown(self):
        self.request["content"]["awards"][0]["breakdown"][0]["amount"] += 1
        self.assertTrue(content.validate(self.request))

    def test_advancement(self):
        self.request["content"].update(participant_count=4, advancing_count=5)
        self.assertTrue(content.validate(self.request))

    def test_ratio(self):
        self.request["canvas"]["height"] = 700
        self.assertTrue(content.validate(self.request))

    def test_edit_conflict(self):
        self.request["edit"] = {"locked": ["title"], "editable": ["title"]}
        self.assertTrue(content.validate(self.request))

    def test_negative_amount(self):
        self.request["content"]["awards"][0]["amount"] = -1
        self.assertTrue(content.validate(self.request))


if __name__ == "__main__":
    unittest.main()
