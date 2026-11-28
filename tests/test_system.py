"""System tests using fictional fixtures only; no external calls."""
from collections import Counter
import importlib.util
import json
import re
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from gala import __version__ as ENGINE_VERSION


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
            self.assertIn(f'version: "{ENGINE_VERSION}"', standalone)
            self.assertIn("Workflow v3", standalone)


    def test_standalone_resources_resolve_at_the_packaged_version(self):
        """A fresh host can discover runtime, schema and every linked local resource."""
        with tempfile.TemporaryDirectory() as temporary:
            archive = packager.build(ROOT, Path(temporary))
            standalone = (Path(temporary) / "SKILL.standalone.md").read_text(encoding="utf-8")
            targets = re.findall(r"\[[^\]]+\]\(([^)]+)\)", standalone)
            repository = "https://github.com/bounce12340/spring-gala-visual-design"
            raw_repository = "https://raw.githubusercontent.com/bounce12340/spring-gala-visual-design"
            tag = "v" + ENGINE_VERSION
            runtime_url = f"{repository}/releases/download/{tag}/{archive.name}"
            source_url = f"{repository}/tree/{tag}"
            schema_url = f"{raw_repository}/{tag}/schemas/design-request.schema.json"
            self.assertIn(runtime_url, targets)
            self.assertIn(source_url, targets)
            self.assertIn(schema_url, targets)
            self.assertTrue(all(urlsplit(target).scheme or urlsplit(target).netloc for target in targets))

            intended = Counter()
            external = Counter()
            source_files = ["SKILL.md", *[f"references/{name}.md" for name in packager.STANDALONE_REFERENCES]]
            for source in source_files:
                original = (ROOT / source).read_text(encoding="utf-8")
                for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", original):
                    parsed = urlsplit(target)
                    if parsed.scheme or parsed.netloc:
                        external[target] += 1
                        continue
                    resolved = ((ROOT / source).parent / unquote(parsed.path)).resolve() if parsed.path else (ROOT / source).resolve()
                    self.assertTrue(resolved.is_relative_to(ROOT.resolve()))
                    self.assertTrue(resolved.exists())
                    intended[(resolved.relative_to(ROOT).as_posix(), parsed.query, parsed.fragment)] += 1

            converted = Counter()
            for target in targets:
                if target in {runtime_url, source_url, schema_url}:
                    continue
                parsed = urlsplit(target)
                for view in ("blob", "tree"):
                    prefix = f"/bounce12340/spring-gala-visual-design/{view}/{tag}/"
                    if parsed.netloc == "github.com" and parsed.path.startswith(prefix):
                        relative = unquote(parsed.path[len(prefix):])
                        resolved = ROOT / relative
                        self.assertTrue(resolved.exists(), target)
                        self.assertEqual(view, "tree" if resolved.is_dir() else "blob")
                        converted[(relative, parsed.query, parsed.fragment)] += 1
                        break
                else:
                    self.assertIn(target, external, "Unexpected or unpinned portable link")
            self.assertEqual(converted, intended)
            for target, count in external.items():
                self.assertGreaterEqual(targets.count(target), count)

            with zipfile.ZipFile(archive) as package:
                members = set(package.namelist())
                schema = json.loads(package.read("spring-gala-visual-design/schemas/design-request.schema.json"))
                self.assertIn("canvas", schema["properties"])
                self.assertIn("content", schema["properties"])
                self.assertIn("spring-gala-visual-design/scripts/gala.py", members)
                for relative, _, _ in converted:
                    prefix = "spring-gala-visual-design/" + relative
                    if (ROOT / relative).is_dir():
                        self.assertTrue(any(name.startswith(prefix.rstrip("/") + "/") for name in members))
                    else:
                        self.assertIn(prefix, members)

    def test_standalone_link_conversion_preserves_source_context_and_fragments(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "source"
            for relative in packager.FILES:
                destination = root / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, destination)
            document = root / "references/templates.md"
            external = "[External](http://example.test/reference?mode=1#detail)"
            mail = "[Contact](mailto:fixture@example.test)"
            document.write_text(document.read_text(encoding="utf-8") +
                '\n## Fragment target\n\n[This document](#fragment-target)\n'
                '[Sibling](workflow-v3.md#workflow-v3)\n'
                '[Schema](../schemas/design-request.schema.json#/properties/canvas)\n'
                '[Asset directory](../assets/templates/)\n' + external + '\n' + mail + '\n', encoding="utf-8")
            out = Path(temporary) / "output"
            packager.build(root, out)
            standalone = (out / "SKILL.standalone.md").read_text(encoding="utf-8")
            base = "https://github.com/bounce12340/spring-gala-visual-design"
            tag = "v" + ENGINE_VERSION
            for expected in (
                f"[This document]({base}/blob/{tag}/references/templates.md#fragment-target)",
                f"[Sibling]({base}/blob/{tag}/references/workflow-v3.md#workflow-v3)",
                f"[Schema]({base}/blob/{tag}/schemas/design-request.schema.json#/properties/canvas)",
                f"[Asset directory]({base}/tree/{tag}/assets/templates)", external, mail,
            ):
                self.assertIn(expected, standalone)

    def test_standalone_rejects_missing_or_excluded_local_resources(self):
        for destination in ("missing.md", "../../private.md", "../private/reference.png"):
            with self.subTest(destination=destination), self.assertRaises(ValueError):
                packager.versioned_links(f"[Resource]({destination})", "references/templates.md",
                                         ENGINE_VERSION, packager.FILES)


if __name__ == "__main__":
    unittest.main()
