"""Focused demonstrated regressions, not native-provider quality claims."""
import copy
import io
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from gala.backends import CallableBackend
from gala.model import compile_task, loads
from gala.workflow import Pipeline


def request(title="歡迎大家進入會場"):
    return {"template": "event-cover", "canvas": {"aspect_ratio": "16:9", "width": 160, "height": 90},
            "content": {"title": title}, "constraints": {"output_count": 1}}


class RegressionTests(unittest.TestCase):
    def test_known_simplified_phrase_is_flagged_without_flagging_traditional(self):
        compile_task(request())
        with self.assertRaises(ValueError):
            compile_task(request("欢迎大家进入会场"))

    def test_exact_quoted_exception_preserves_supplied_content(self):
        value = request("欢迎大家进入会场")
        value["language"] = {"exceptions": [{"path": "content.title", "text": value["content"]["title"],
                                               "reason": "Explicitly quoted fictional source"}]}
        self.assertEqual(compile_task(value)["request"]["content"]["title"], value["content"]["title"])

    def test_explicit_invalid_id_is_not_replaced_with_a_generated_one(self):
        for value in ("", 0, False):
            with self.subTest(value=value), self.assertRaises(ValueError):
                compile_task(request(), task_id=value)

    def test_complete_provider_prompt_and_explicit_inputs_only(self):
        with tempfile.TemporaryDirectory() as directory:
            pipeline = Pipeline(Path(directory) / "workspace")
            first = pipeline.create(request("第一項活動"))
            second = pipeline.create(request("第二項活動"))
            seen = {}
            raw = io.BytesIO()
            Image.new("RGB", (160, 90), "navy").save(raw, format="PNG")
            def provider(**kwargs):
                seen.update(kwargs)
                return {"raw": raw.getvalue(), "name": "fixture.png", "task_sha256": kwargs["task_sha256"]}
            result = pipeline.generate(second["task"]["task_id"], CallableBackend(provider, "synthetic-protocol-fixture"))
            self.assertEqual(set(seen), {"prompt", "reference_bytes", "canvas", "task_sha256", "output_count"})
            self.assertIn("第二項活動", seen["prompt"])
            self.assertNotIn("第一項活動", seen["prompt"])
            self.assertIsNone(seen["reference_bytes"])
            self.assertEqual(result["data"]["backend_metadata"]["provider_isolation"], "not_verified")
            self.assertEqual(pipeline.status(first["task"]["task_id"])["state"], "compiled")

    def test_provider_cannot_omit_task_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            pipeline = Pipeline(directory)
            run = pipeline.create(request())
            with self.assertRaises(ValueError):
                pipeline.generate(run["task"]["task_id"], CallableBackend(lambda **kwargs: {"raw": b""}))
            self.assertEqual(pipeline.status(run["task"]["task_id"])["state"], "failed")

    def test_task_ids_are_unique_within_persistent_workspace(self):
        with tempfile.TemporaryDirectory() as directory:
            Pipeline(directory).create(request(), task_id="same-id")
            with self.assertRaises(ValueError):
                Pipeline(directory).create(request("第二項活動"), task_id="same-id")

    def test_same_label_is_allowed_in_an_independent_workspace(self):
        with tempfile.TemporaryDirectory() as directory:
            a = Pipeline(Path(directory) / "a").create(request(), task_id="same-id")
            b = Pipeline(Path(directory) / "b").create(request(), task_id="same-id")
            self.assertEqual(a["state"], b["state"])

    def test_malformed_source_and_batch_requests_fail_with_input_errors(self):
        target = request()
        target["edit"] = {"editable": ["content.title"]}
        with self.assertRaisesRegex(ValueError, "structured JSON object"):
            compile_task(target, source_request=[], reference={"name": "source.png"}, regions={})
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "structured JSON object"):
                Pipeline(directory).create_batch([{"request": []}], "fictional-series")

    def test_empty_or_overlapping_masks_fail_before_generation(self):
        source = request("原始標題")
        source["content"]["stage"] = "第一關"
        target = copy.deepcopy(source)
        target["content"].update(title="新標題", stage="第二關")
        target["edit"] = {"editable": ["content.title", "content.stage"]}
        reference = {"name": "source.png", "sha256": "0" * 64, "size": [160, 90]}
        for regions in (
            {"content.title": [0, 0, 80, 90], "content.stage": [80, 0, 160, 90]},
            {"content.title": [0, 0, 100, 60], "content.stage": [90, 50, 150, 80]},
        ):
            with self.subTest(regions=regions), self.assertRaises(ValueError):
                compile_task(target, source_request=source, reference=reference, regions=regions)


if __name__ == "__main__":
    unittest.main()
