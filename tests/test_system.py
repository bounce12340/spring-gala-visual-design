"""System tests using fictional fixtures only; no external calls."""
import importlib.util
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT/"scripts"/(name+".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


renderer = module("render-template")
validator = module("validate-skill")
packager = module("build-package")


def fixture(name):
    return json.loads((ROOT/"examples"/name).read_text(encoding="utf-8"))


class SystemTests(unittest.TestCase):
    def test_structure(self):
        self.assertEqual(validator.validate(), [])

    def test_prize_exact_fields(self):
        req = fixture("render-prize.json")
        self.assertTrue(renderer.compare_text(renderer.render(req["template"], req["fields"]), req["fields"]))

    def test_game_exact_fields(self):
        req = fixture("render-game.json")
        self.assertTrue(renderer.compare_text(renderer.render(req["template"], req["fields"]), req["fields"]))

    def test_cross_task_rejected(self):
        req = fixture("render-game.json")
        with self.assertRaises(ValueError):
            renderer.render("event-cover", req["fields"])

    def test_extra_field_rejected(self):
        req = fixture("render-prize.json")
        req["fields"]["venue"] = "虛構會場"
        with self.assertRaises(ValueError):
            renderer.render(req["template"], req["fields"])

    def test_missing_field_rejected(self):
        req = fixture("render-prize.json")
        del req["fields"]["amount"]
        with self.assertRaises(ValueError):
            renderer.render(req["template"], req["fields"])

    def test_long_text_rejected(self):
        req = fixture("render-prize.json")
        req["fields"]["amount"] = "9"*50
        with self.assertRaises(ValueError):
            renderer.render(req["template"], req["fields"])

    def test_xml_escaping(self):
        req = fixture("render-prize.json")
        req["fields"]["title"] = "A&B < C"
        tree = renderer.render(req["template"], req["fields"])
        parsed = ET.ElementTree(ET.fromstring(ET.tostring(tree.getroot())))
        self.assertTrue(renderer.compare_text(parsed, req["fields"]))

    def test_amount_edit_preserves_other_nodes(self):
        req = fixture("render-prize.json")
        before = renderer.render(req["template"], req["fields"])
        req["fields"]["amount"] = "12,000 元"
        after = renderer.render(req["template"], req["fields"])
        renderer.fields_of(before)["amount"].text = ""
        renderer.fields_of(after)["amount"].text = ""
        self.assertEqual(ET.tostring(before.getroot()), ET.tostring(after.getroot()))

    def test_path_traversal_rejected(self):
        with self.assertRaises(ValueError):
            renderer.render("../private", {})

    def test_every_template_roundtrip(self):
        for name in renderer.TEMPLATES:
            with self.subTest(template=name):
                src = ET.parse(ROOT/"assets/templates"/(name+".svg"))
                fields = {k:n.text for k,n in renderer.fields_of(src).items()}
                self.assertTrue(renderer.compare_text(renderer.render(name, fields), fields))

    def test_package_reproducible_and_allowlisted(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            first = packager.build(ROOT, Path(a))
            second = packager.build(ROOT, Path(b))
            self.assertEqual(first.read_bytes(), second.read_bytes())
            with zipfile.ZipFile(first) as z:
                self.assertEqual(set(z.namelist()), {"spring-gala-visual-design/"+p for p in packager.FILES})
                self.assertIsNone(z.testzip())
            standalone = (Path(a)/"SKILL.standalone.md").read_text(encoding="utf-8")
            self.assertIn('version: "3.0.0"', standalone)
            self.assertIn("Workflow v3", standalone)


if __name__ == "__main__":
    unittest.main()
