"""Subprocess coverage for the actual operator entry point; no fabricated reviews."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / "scripts" / "gala.py"
sys.path.insert(0, str(ROOT / "scripts"))
from gala import __version__ as ENGINE_VERSION


class CliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.workspace = self.directory / "workspace"
        self.request = self.directory / "request.json"
        self.request.write_text(json.dumps({
            "template": "event-cover", "canvas": {"aspect_ratio": "16:9", "width": 320, "height": 180},
            "content": {"title": "Synthetic example"}, "constraints": {"output_count": 1},
        }), encoding="utf-8")
        self.image = self.directory / "input.png"
        Image.new("RGB", (320, 180), "navy").save(self.image)

    def cli(self, *args, code=0):
        result = subprocess.run([sys.executable, str(ENTRY), "--workspace", str(self.workspace),
                                 *map(str, args)], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        if code == 0:
            return json.loads(result.stdout)
        self.assertFalse(result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        return result.stderr

    def create(self, task_id="cli-example", **kwargs):
        args = ["create", self.request, "--task-id", task_id]
        for key, value in kwargs.items():
            args.extend(["--" + key.replace("_", "-"), value])
        return self.cli(*args)

    def checked(self):
        self.create()
        return self.cli("ingest", "cli-example", self.image)

    def test_create_prepare_and_restart_status(self):
        initial = self.create(reference=self.image)
        self.assertEqual(initial["state"], "compiled")
        prepared = self.cli("prepare", "cli-example")
        self.assertEqual(prepared["task"]["task_sha256"], initial["task_sha256"])
        self.assertEqual(prepared["task"]["reference"]["sha256"], hashlib.sha256(self.image.read_bytes()).hexdigest())
        self.assertIn("Synthetic example", prepared["task"]["prompt"])
        self.assertIs(prepared["reference_bytes_included"], False)
        self.assertNotIn("reference_bytes", prepared)
        self.assertEqual(self.cli("status", "cli-example")["state"], "compiled")
        self.cli("create", self.request, "--task-id", "cli-example", code=2)

    def test_ingest_preview_and_pending_review_never_export(self):
        checked = self.checked()
        self.assertEqual(checked["state"], "checked")
        preview = self.directory / "candidate.png"
        result = self.cli("preview", "cli-example", preview)
        self.assertEqual(result["kind"], "candidate_preview")
        self.assertEqual(preview.read_bytes(), self.image.read_bytes())
        review = self.directory / "review.json"
        result = self.cli("review-template", "cli-example", review)
        self.assertEqual(result["decision"], "pending")
        form = json.loads(review.read_text())
        self.assertTrue(all(value is None for value in form["observed_fields"].values()))
        self.cli("review", "cli-example", review, code=2)
        self.cli("export", "cli-example", self.directory / "delivery", code=2)
        self.assertFalse((self.directory / "delivery").exists())
        self.assertEqual(self.cli("status", "cli-example")["state"], "checked")

    def test_preview_and_review_form_never_overwrite(self):
        self.checked()
        existing = self.directory / "existing.png"
        existing.write_bytes(b"keep these original bytes")
        self.cli("preview", "cli-example", existing, code=2)
        self.assertEqual(existing.read_bytes(), b"keep these original bytes")
        review = self.directory / "review.json"
        review.write_text("original", encoding="utf-8")
        self.cli("review-template", "cli-example", review, code=2)
        self.assertEqual(review.read_text(), "original")
        self.cli("preview", "cli-example", self.directory / "wrong.jpg", code=2)
        self.assertFalse((self.directory / "wrong.jpg").exists())

    def test_bad_image_geometry_fails_run_and_blocks_review(self):
        self.create()
        wrong = self.directory / "wrong.png"
        Image.new("RGB", (200, 200), "red").save(wrong)
        self.cli("ingest", "cli-example", wrong, code=2)
        self.assertEqual(self.cli("status", "cli-example")["state"], "failed")
        self.cli("review-template", "cli-example", self.directory / "review.json", code=2)

    def test_explicit_rejection_is_terminal(self):
        self.checked()
        result = self.cli("reject", "cli-example", "The visible text has not been rendered")
        self.assertEqual(result["state"], "rejected")
        self.cli("export", "cli-example", self.directory / "delivery", code=2)

    def test_duplicate_json_keys_and_unknown_task_are_rejected(self):
        self.request.write_text('{"template":"event-cover","template":"game-rules"}', encoding="utf-8")
        self.cli("create", self.request, code=2)
        self.cli("status", "does-not-exist", code=2)

    def test_recovery_requires_stopped_worker_confirmation(self):
        self.create()
        for command in ("recover-export", "fail-interrupted"):
            self.cli(command, "cli-example", code=2)
            self.cli(command, "cli-example", "--worker-stopped", code=2)
        self.assertEqual(self.cli("status", "cli-example")["state"], "compiled")

    def test_module_entry_point(self):
        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT / "scripts")
        result = subprocess.run([sys.executable, "-m", "gala", "--version"], env=env,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), ENGINE_VERSION)

    def test_batch_creation_preserves_order_and_requires_member_reviews(self):
        request = json.loads(self.request.read_text())
        source = self.directory / "batch.json"
        source.write_text(json.dumps({"series_id": "synthetic-series", "items": [
            {"request": request, "task_id": "second"},
            {"request": request, "task_id": "first"},
        ]}), encoding="utf-8")
        result = self.cli("batch-create", source)
        self.assertEqual([member["task_id"] for member in result["members"]], ["second", "first"])
        self.assertEqual(result["series_id"], "synthetic-series")
        self.assertEqual(self.cli("status", "second")["state"], "compiled")
        self.cli("batch-inspect", result["batch_id"], code=2)

    def test_batch_input_rejects_extra_top_level_fields(self):
        source = self.directory / "batch.json"
        source.write_text(json.dumps({"series_id": "synthetic-series", "items": [], "approve": True}),
                          encoding="utf-8")
        self.cli("batch-create", source, code=2)

    @unittest.skipUnless(shutil.which("fc-match"), "Font discovery unavailable")
    def test_measured_run_stops_at_checked_candidate(self):
        matched = subprocess.run(["fc-match", "-f", "%{file}\n%{index}", "Noto Serif CJK TC:style=Bold"],
                                 capture_output=True, text=True, check=True).stdout.splitlines()
        data = json.loads(self.request.read_text())
        data["canvas"].update(width=1600, height=900)
        data["content"]["title"] = "範例活動"
        self.request.write_text(json.dumps(data), encoding="utf-8")
        result = self.cli("run", self.request, "--task-id", "measured", "--font", matched[0],
                          "--font-index", matched[1])
        self.assertEqual(result["state"], "checked")
        self.assertEqual(result["artifact"]["size"], [1600, 900])
        self.assertEqual(result["review_provenance"], "not_recorded")
        self.assertEqual(result["user_approval"], "not_recorded")


if __name__ == "__main__":
    unittest.main()
