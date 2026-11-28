"""Independent batch/export regression probes with synthetic branch fixtures.

Every accepted review in this file is explicitly synthetic. These tests exercise
binding, ordering and publication controls; they do not certify image content,
native generation, visual quality, human approval or reviewer independence.
"""
from concurrent.futures import ThreadPoolExecutor
import copy
import io
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from PIL import Image, PngImagePlugin

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from gala import workflow
from gala.backends import Candidate
from gala.model import canonical, expected_observations, loads
from gala.workflow import Pipeline


def request(title="測試甲"):
    return {"template": "event-cover",
            "canvas": {"aspect_ratio": "16:9", "width": 160, "height": 90},
            "content": {"title": title}, "constraints": {"output_count": 1}}


def picture(color="navy", *, metadata=None, dpi=None):
    buffer = io.BytesIO()
    options = {}
    if metadata is not None:
        text = PngImagePlugin.PngInfo()
        text.add_text("fixture", metadata)
        options["pnginfo"] = text
    if dpi is not None:
        options["dpi"] = (dpi, dpi)
    Image.new("RGB", (160, 90), color).save(buffer, format="PNG", **options)
    return buffer.getvalue()


class SyntheticBackend:
    name = "independent-synthetic-fixture"

    def __init__(self, raw):
        self.raw = raw

    def generate(self, payload):
        return Candidate(self.raw, "fixture.png", payload.task["task_sha256"],
                         {"synthetic": True, "native_generation": False})


class BatchAndRecoveryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.pipeline = Pipeline(self.root / "workspace")

    def batch(self):
        return self.pipeline.create_batch(
            [{"request": request("測試甲")}, {"request": request("測試乙")}],
            "synthetic-series")

    def accept_fixture(self, task_id, raw):
        self.pipeline.generate(task_id, SyntheticBackend(raw))
        checked = self.pipeline.inspect(task_id)
        report = self.pipeline.draft_review(task_id)
        report.update(reviewer={"name": "Synthetic control-flow fixture", "kind": "self"},
                      decision="accept", observed_fields=expected_observations(checked["task"]),
                      notes="Synthetic branch fixture only; no actual image approval.")
        for check in report["checks"].values():
            check.update(status="pass", evidence="Synthetic control-flow assertion only.")
        return self.pipeline.review(task_id, report)

    def reviewed_run(self):
        compiled = self.pipeline.create(request())
        task_id = compiled["task"]["task_id"]
        self.accept_fixture(task_id, picture())
        return task_id

    def reviewed_batch(self, second=None):
        batch = self.batch()
        for member, raw in zip(batch["members"], [picture(), second or picture("white")]):
            self.accept_fixture(member["task_id"], raw)
        return batch

    def interrupt_after_marker(self, task_id, destination):
        transition = self.pipeline.store.transition
        def interrupted(identifier, expected_state, new_state, data, **kwargs):
            if new_state == "exported":
                raise KeyboardInterrupt("Synthetic process stop after completion marker")
            return transition(identifier, expected_state, new_state, data, **kwargs)
        with patch.object(self.pipeline.store, "transition", side_effect=interrupted):
            with self.assertRaises(KeyboardInterrupt):
                self.pipeline.export(task_id, destination)

    def test_duplicate_members_cannot_bypass_batch_check_with_individual_exports(self):
        # Regression for the observed hole: both individual exports previously
        # succeeded before a subsequent batch check discovered duplicate bytes.
        batch = self.reviewed_batch(second=picture())
        for index, member in enumerate(batch["members"]):
            destination = self.root / f"duplicate-{index}"
            with self.assertRaisesRegex(ValueError, "Duplicate output"):
                self.pipeline.export(member["task_id"], destination)
            self.assertFalse(destination.exists())
            self.assertEqual(self.pipeline.status(member["task_id"])["state"], "reviewed")

    def test_metadata_only_variants_do_not_become_distinct_batch_artwork(self):
        first, second = picture(metadata="first"), picture(metadata="second")
        self.assertNotEqual(first, second)
        batch = self.batch()
        for member, raw in zip(batch["members"], (first, second)):
            self.accept_fixture(member["task_id"], raw)
        with self.assertRaisesRegex(ValueError, "decoded pixels"):
            self.pipeline.export(batch["members"][0]["task_id"], self.root / "metadata-duplicate")
        self.assertFalse((self.root / "metadata-duplicate").exists())

    def test_incomplete_member_blocks_whole_batch_delivery(self):
        batch = self.batch()
        first, second = [member["task_id"] for member in batch["members"]]
        self.accept_fixture(first, picture())
        with self.assertRaises(ValueError):
            self.pipeline.export(first, self.root / "incomplete-batch")
        self.assertFalse((self.root / "incomplete-batch").exists())
        self.assertEqual(self.pipeline.status(second)["state"], "compiled")

    def test_compiled_order_survives_restart_and_sequential_exports(self):
        batch = self.reviewed_batch()
        self.pipeline = Pipeline(self.root / "workspace")
        inspected = self.pipeline.inspect_batch(batch["batch_id"])
        self.assertEqual([member["task_id"] for member in inspected["members"]],
                         [member["task_id"] for member in batch["members"]])
        self.assertEqual(inspected["checks"]["artifact_count"], 2)
        for index, member in enumerate(batch["members"]):
            destination = self.root / f"ordered-{index}"
            manifest = self.pipeline.export(member["task_id"], destination)
            self.assertEqual(manifest["batch_id"], batch["batch_id"])
            self.assertEqual(manifest["batch_index"], index)
            self.assertEqual((destination / "fixture.png").read_bytes(),
                             self.pipeline.candidate_bytes(member["task_id"]))
        self.assertEqual([self.pipeline.status(member["task_id"])["state"]
                          for member in batch["members"]], ["exported", "exported"])

    def test_rehashed_reordered_descriptor_cannot_reassign_members(self):
        batch = self.reviewed_batch()
        descriptor = loads(self.pipeline.store.read_blob(batch["batch_id"]))
        descriptor["members"].reverse()
        changed_id = self.pipeline.store.put_blob(canonical(descriptor))
        self.assertNotEqual(changed_id, batch["batch_id"])
        with self.assertRaisesRegex(ValueError, "membership or order"):
            self.pipeline.inspect_batch(changed_id)
        self.assertEqual(self.pipeline.inspect_batch(batch["batch_id"])["batch_id"], batch["batch_id"])

    def test_rejected_member_prevents_export_of_another_member(self):
        batch = self.reviewed_batch()
        first, second = [member["task_id"] for member in batch["members"]]
        self.pipeline.reject(second, "Synthetic rejection of the second candidate")
        with self.assertRaises(ValueError):
            self.pipeline.export(first, self.root / "rejected-batch")
        self.assertFalse((self.root / "rejected-batch").exists())

    def test_actual_source_dpi_must_match_source_contract(self):
        source = request()
        source["canvas"]["dpi"] = 300
        target = copy.deepcopy(source)
        target["content"]["title"] = "測試乙"
        target["edit"] = {"editable": ["content.title"]}
        reference = self.root / "source.png"
        reference.write_bytes(picture(dpi=72))
        with self.assertRaisesRegex(ValueError, "DPI mismatch"):
            self.pipeline.create(target, reference=reference, source_request=source,
                                 regions={"content.title": [10, 10, 120, 50]})

    def test_complete_interrupted_export_recovers_across_engine_upgrade(self):
        task_id = self.reviewed_run()
        destination = self.root / "interrupted-complete"
        self.interrupt_after_marker(task_id, destination)
        original_manifest = loads((destination / "manifest.json").read_bytes())
        self.assertEqual(self.pipeline.status(task_id)["state"], "exporting")
        self.pipeline = Pipeline(self.root / "workspace")
        with patch.object(workflow, "__version__", "synthetic-next-engine"):
            recovered = self.pipeline.recover_export(task_id)
        self.assertEqual(recovered, original_manifest)
        self.assertEqual(self.pipeline.status(task_id)["state"], "exported")

    def test_interrupted_partial_directory_is_not_recovered_or_overwritten(self):
        task_id = self.reviewed_run()
        destination = self.root / "interrupted-partial"
        write = workflow._write_new
        def interrupted(path, raw):
            if path.name == "manifest.json":
                raise KeyboardInterrupt("Synthetic process stop before completion marker")
            return write(path, raw)
        with patch.object(workflow, "_write_new", side_effect=interrupted):
            with self.assertRaises(KeyboardInterrupt):
                self.pipeline.export(task_id, destination)
        self.assertTrue((destination / "fixture.png").is_file())
        self.assertFalse((destination / "manifest.json").exists())
        before = {path.name: path.read_bytes() for path in destination.iterdir()}
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            self.pipeline.recover_export(task_id)
        self.assertEqual(before, {path.name: path.read_bytes() for path in destination.iterdir()})
        self.pipeline.store.fail_interrupted(task_id)
        self.assertEqual(self.pipeline.status(task_id)["state"], "failed")

    def test_changed_completed_directory_blocks_recovery(self):
        task_id = self.reviewed_run()
        destination = self.root / "changed-complete"
        self.interrupt_after_marker(task_id, destination)
        (destination / "fixture.png").write_bytes(picture("white"))
        with self.assertRaisesRegex(ValueError, "content mismatch"):
            self.pipeline.recover_export(task_id)
        self.assertEqual(self.pipeline.status(task_id)["state"], "exporting")

    def test_caught_export_write_error_cleans_only_this_unpublished_delivery(self):
        task_id = self.reviewed_run()
        destination = self.root / "failed-delivery"
        write = workflow._write_new
        def failing(path, raw):
            if path.name == "review.json":
                raise OSError("Synthetic write failure")
            return write(path, raw)
        with patch.object(workflow, "_write_new", side_effect=failing):
            with self.assertRaisesRegex(OSError, "Synthetic write"):
                self.pipeline.export(task_id, destination)
        self.assertFalse(destination.exists())
        self.assertEqual(self.pipeline.status(task_id)["state"], "failed")

    def test_two_interrupted_batch_members_can_recover_without_a_deadlock(self):
        batch = self.reviewed_batch()
        ids = [member["task_id"] for member in batch["members"]]
        destinations = [self.root / f"interrupted-member-{index}" for index in range(2)]
        # Both workers complete preflight before either claims its export, then
        # both stop after writing their own completion markers.
        barrier = threading.Barrier(2, timeout=5)
        inspect = self.pipeline.inspect_batch
        transition = self.pipeline.store.transition
        def simultaneous_preflight(*args, **kwargs):
            result = inspect(*args, **kwargs)
            barrier.wait()
            return result
        def interrupted(identifier, expected_state, new_state, data, **kwargs):
            if new_state == "exported":
                raise KeyboardInterrupt("Synthetic stop of a batch export worker")
            return transition(identifier, expected_state, new_state, data, **kwargs)
        with patch.object(self.pipeline, "inspect_batch", side_effect=simultaneous_preflight), \
                patch.object(self.pipeline.store, "transition", side_effect=interrupted):
            with ThreadPoolExecutor(max_workers=2) as executor:
                futures = [executor.submit(self.pipeline.export, task_id, destination)
                           for task_id, destination in zip(ids, destinations)]
                for future in futures:
                    with self.assertRaises(KeyboardInterrupt):
                        future.result(timeout=10)
        self.assertEqual([self.pipeline.status(task_id)["state"] for task_id in ids],
                         ["exporting", "exporting"])
        for task_id, destination in zip(ids, destinations):
            self.assertTrue((destination / "manifest.json").is_file())
            self.pipeline.recover_export(task_id)
        self.assertEqual([self.pipeline.status(task_id)["state"] for task_id in ids],
                         ["exported", "exported"])


if __name__ == "__main__":
    unittest.main()
