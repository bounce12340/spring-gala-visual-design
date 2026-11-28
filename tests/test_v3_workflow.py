"""Observable v3 workflow boundaries with synthetic fixtures, not native QA.

Accepted reviews below are test-only self-review records used to exercise state
and evidence binding. They are not human approval or proof of visual correctness.
"""
import hashlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from gala.backends import Candidate, ImportBackend, MeasuredBackend
from gala.model import expected_observations, loads
from gala.workflow import Pipeline


def request(title="活動公告", *, size=(160, 90)):
    return {"template": "event-cover", "canvas": {"aspect_ratio": "16:9", "width": size[0], "height": size[1]},
            "content": {"title": title}, "constraints": {"output_count": 1}}


def picture(color="white", size=(160, 90)):
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, format="PNG")
    return out.getvalue()


def modified(raw, points):
    with Image.open(io.BytesIO(raw)) as source:
        image = source.convert("RGB")
    for point in points:
        image.putpixel(point, (0, 0, 0))
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


class SyntheticBackend:
    name = "synthetic-test-fixture"

    def __init__(self, raw=None):
        self.raw = picture() if raw is None else raw
        self.seen = None

    def generate(self, payload):
        self.seen = payload
        return Candidate(self.raw, "fixture.png", payload.task["task_sha256"],
                         {"synthetic": True, "native_generation": False})


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.pipeline = Pipeline(self.root / "workspace")

    def checked(self, value=None, raw=None):
        return self.pipeline.run(request() if value is None else value, SyntheticBackend(raw))

    def synthetic_review(self, run):
        """Populate a test record; never use this helper as actual artwork review."""
        report = self.pipeline.draft_review(run["task"]["task_id"])
        report["reviewer"] = {"name": "Synthetic fixture runner", "kind": "self"}
        report["decision"] = "accept"
        report["observed_fields"] = expected_observations(run["task"])
        report["checks"] = {key: {"status": "pass", "evidence": "Synthetic integration assertion only; no native or human review."}
                            for key in report["checks"]}
        report["notes"] = "Test-only self-review record, not evidence of visual acceptance."
        return report

    def accepted(self, value=None, raw=None):
        run = self.checked(value, raw)
        return self.pipeline.review(run["task"]["task_id"], self.synthetic_review(run))

    def edit_case(self, raw=None):
        source = request("活動公告")
        target = request("集合提醒")
        target["edit"] = {"editable": ["content.title"]}
        reference = self.root / "source.png"
        reference.write_bytes(picture() if raw is None else raw)
        run = self.pipeline.create(target, reference=reference, source_request=source,
                                   regions={"content.title": [10, 10, 120, 50]})
        return run, reference

    def test_full_lifecycle_exports_exact_snapshot_and_evidence(self):
        raw = picture("navy")
        compiled = self.pipeline.create(request(), task_id="complete-fixture")
        self.assertEqual(compiled["state"], "compiled")
        generated = self.pipeline.generate("complete-fixture", SyntheticBackend(raw))
        self.assertEqual(generated["state"], "candidate")
        checked = self.pipeline.inspect("complete-fixture")
        self.assertEqual(checked["state"], "checked")
        reviewed = self.pipeline.review("complete-fixture", self.synthetic_review(checked))
        self.assertEqual(reviewed["state"], "reviewed")
        destination = self.root / "delivery"
        manifest = self.pipeline.export("complete-fixture", destination)
        self.assertEqual(self.pipeline.status("complete-fixture")["state"], "exported")
        self.assertEqual((destination / "fixture.png").read_bytes(), raw)
        self.assertEqual(loads((destination / "manifest.json").read_bytes()), manifest)
        for name, digest in manifest["files"].items():
            self.assertEqual(hashlib.sha256((destination / name).read_bytes()).hexdigest(), digest)
        self.assertEqual(manifest["review_kind"], "self")
        self.assertEqual(manifest["reviewer_identity"], "not_authenticated")
        self.assertEqual(manifest["independence"], "not_verified")
        self.assertEqual(manifest["user_approval"], "not_recorded")
        self.assertEqual([event["to_state"] for event in self.pipeline.store.get("complete-fixture")["events"]],
                         ["compiled", "generating", "candidate", "checked", "reviewed", "exporting", "exported"])

    def test_missing_or_unfinished_review_blocks_export(self):
        checked = self.checked()
        task_id = checked["task"]["task_id"]
        with self.assertRaises(ValueError):
            self.pipeline.export(task_id, self.root / "missing-review")
        with self.assertRaises(ValueError):
            self.pipeline.review(task_id, self.pipeline.draft_review(task_id))
        self.assertEqual(self.pipeline.status(task_id)["state"], "checked")
        self.assertFalse((self.root / "missing-review").exists())

    def test_wrong_topic_with_correct_geometry_is_not_auto_accepted(self):
        # A plain blue rectangle contains none of the requested text.
        checked = self.checked(request("活動公告"), picture("blue"))
        task_id = checked["task"]["task_id"]
        self.assertEqual(checked["state"], "checked")
        self.assertEqual(checked["data"]["checks"]["format_and_geometry"], "pass")
        self.assertEqual(checked["data"]["checks"]["content_review"], "not_verified")
        with self.assertRaises(ValueError):
            self.pipeline.export(task_id, self.root / "wrong-topic")

    def test_wrong_observed_value_prevents_acceptance(self):
        checked = self.checked()
        report = self.synthetic_review(checked)
        report["observed_fields"]["content.title"] = "錯誤內容"
        with self.assertRaisesRegex(ValueError, "Observed content"):
            self.pipeline.review(checked["task"]["task_id"], report)
        self.assertEqual(self.pipeline.status(checked["task"]["task_id"])["state"], "checked")

    def test_missing_required_review_check_prevents_acceptance(self):
        checked = self.checked()
        report = self.synthetic_review(checked)
        report["checks"].pop("language")
        with self.assertRaisesRegex(ValueError, "review checks"):
            self.pipeline.review(checked["task"]["task_id"], report)

    def test_stale_review_cannot_cross_task_or_artifact(self):
        first = self.checked(raw=picture("navy"))
        second = self.checked(raw=picture("white"))
        report = self.synthetic_review(first)
        with self.assertRaisesRegex(ValueError, "Stale review"):
            self.pipeline.review(second["task"]["task_id"], report)
        # Even changing task binding alone cannot reuse the previous artifact record.
        report["task_sha256"] = second["task"]["task_sha256"]
        with self.assertRaisesRegex(ValueError, "Stale review"):
            self.pipeline.review(second["task"]["task_id"], report)

    def test_imported_candidate_is_snapshotted_before_external_file_changes(self):
        image = self.root / "external.png"
        original = picture("white")
        image.write_bytes(original)
        compiled = self.pipeline.create(request())
        task_id = compiled["task"]["task_id"]
        self.pipeline.generate(task_id, ImportBackend(image))
        image.write_bytes(picture("navy"))
        checked = self.pipeline.inspect(task_id)
        self.assertEqual(self.pipeline.candidate_bytes(task_id), original)
        self.assertEqual(checked["data"]["artifact"]["sha256"], hashlib.sha256(original).hexdigest())
        self.assertEqual(checked["data"]["backend_metadata"]["method"], "import")

    def test_reference_snapshot_survives_external_file_replacement(self):
        compiled, external = self.edit_case()
        original = external.read_bytes()
        external.write_bytes(picture("navy"))
        backend = SyntheticBackend(modified(original, [(20, 20)]))
        task_id = compiled["task"]["task_id"]
        self.pipeline.generate(task_id, backend)
        self.assertEqual(backend.seen.reference_bytes, original)
        checked = self.pipeline.inspect(task_id)
        self.assertEqual(checked["data"]["checks"]["edit_regression"]["pixel_regression"], "pass")

    def test_stored_blob_tamper_blocks_export(self):
        reviewed = self.accepted()
        task_id = reviewed["task"]["task_id"]
        blob = self.pipeline.store.blobs / reviewed["data"]["artifact"]["sha256"]
        blob.write_bytes(picture("navy"))
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.pipeline.export(task_id, self.root / "tampered")
        self.assertFalse((self.root / "tampered").exists())

    def test_failing_backend_records_terminal_failure_without_export(self):
        class FailedBackend:
            name = "synthetic-failure"
            def generate(self, payload):
                raise RuntimeError("Synthetic provider failure")
        compiled = self.pipeline.create(request())
        task_id = compiled["task"]["task_id"]
        with self.assertRaisesRegex(RuntimeError, "Synthetic provider"):
            self.pipeline.generate(task_id, FailedBackend())
        run = self.pipeline.store.get(task_id)
        self.assertEqual(run["state"], "failed")
        self.assertNotIn("artifact", run["data"])
        with self.assertRaises(ValueError):
            self.pipeline.export(task_id, self.root / "failed")
        with self.assertRaises(ValueError):
            self.pipeline.generate(task_id, SyntheticBackend())

    def test_different_task_provider_response_fails_generation(self):
        class MismatchedBackend:
            name = "synthetic-mismatch"
            def generate(self, payload):
                return Candidate(picture(), "fixture.png", "0" * 64)
        compiled = self.pipeline.create(request())
        task_id = compiled["task"]["task_id"]
        with self.assertRaisesRegex(ValueError, "different task"):
            self.pipeline.generate(task_id, MismatchedBackend())
        self.assertEqual(self.pipeline.status(task_id)["state"], "failed")

    def test_bad_geometry_fails_inspection_and_cannot_be_reviewed(self):
        compiled = self.pipeline.create(request())
        task_id = compiled["task"]["task_id"]
        self.pipeline.generate(task_id, SyntheticBackend(picture(size=(160, 120))))
        with self.assertRaisesRegex(ValueError, "aspect ratio"):
            self.pipeline.inspect(task_id)
        self.assertEqual(self.pipeline.status(task_id)["state"], "failed")
        with self.assertRaises(ValueError):
            self.pipeline.draft_review(task_id)

    def test_unchanged_edit_fails_mandatory_regression(self):
        compiled, reference = self.edit_case()
        task_id = compiled["task"]["task_id"]
        self.pipeline.generate(task_id, SyntheticBackend(reference.read_bytes()))
        with self.assertRaisesRegex(ValueError, "did not change"):
            self.pipeline.inspect(task_id)
        self.assertEqual(self.pipeline.status(task_id)["state"], "failed")

    def test_edit_outside_locked_region_boundary_fails(self):
        compiled, reference = self.edit_case()
        task_id = compiled["task"]["task_id"]
        wrong = modified(reference.read_bytes(), [(20, 20), (130, 70)])
        self.pipeline.generate(task_id, SyntheticBackend(wrong))
        with self.assertRaisesRegex(ValueError, "outside"):
            self.pipeline.inspect(task_id)
        self.assertEqual(self.pipeline.status(task_id)["state"], "failed")
        with self.assertRaises(ValueError):
            self.pipeline.export(task_id, self.root / "escaped-edit")

    def test_operator_records_user_rejection_and_export_stays_blocked(self):
        reviewed = self.accepted()
        task_id = reviewed["task"]["task_id"]
        self.pipeline.reject(task_id, "Synthetic user rejection fixture: layout must be revised.")
        self.assertEqual(self.pipeline.status(task_id)["state"], "rejected")
        with self.assertRaises(ValueError):
            self.pipeline.export(task_id, self.root / "rejected")
        with self.assertRaises(ValueError):
            self.pipeline.review(task_id, reviewed["data"]["review"]["report"])

    def test_rejected_review_does_not_need_fabricated_observations(self):
        checked = self.checked()
        task_id = checked["task"]["task_id"]
        report = self.pipeline.draft_review(task_id)
        report["reviewer"] = {"name": "Synthetic rejecting observer", "kind": "self"}
        report["decision"] = "reject"
        report["notes"] = "The synthetic plain image contains no requested title."
        run = self.pipeline.review(task_id, report)
        self.assertEqual(run["state"], "rejected")
        self.assertIsNone(run["data"]["review"]["report"]["observed_fields"]["content.title"])

    def test_runtime_payload_and_review_objects_cannot_mutate_snapshots(self):
        backend = SyntheticBackend()
        compiled = self.pipeline.create(request())
        task_id = compiled["task"]["task_id"]
        self.pipeline.generate(task_id, backend)
        backend.seen.task["request"]["content"]["title"] = "外部修改"
        checked = self.pipeline.inspect(task_id)
        report = self.synthetic_review(checked)
        self.pipeline.review(task_id, report)
        report["observed_fields"]["content.title"] = "再次修改"
        report["checks"]["language"]["status"] = "fail"
        recorded = self.pipeline.store.get(task_id)
        self.assertEqual(recorded["task"]["request"]["content"]["title"], "活動公告")
        self.assertEqual(recorded["data"]["review"]["report"]["observed_fields"]["content.title"], "活動公告")
        self.assertEqual(recorded["data"]["review"]["report"]["checks"]["language"]["status"], "pass")

    def test_trusted_digest_string_cannot_upgrade_review_provenance(self):
        checked = self.checked()
        report = self.synthetic_review(checked)
        report["trusted_attestation_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "credentials"):
            self.pipeline.review(checked["task"]["task_id"], report)

    def test_measured_source_to_target_edit_and_export(self):
        # Real renderer and actual installed font; still a synthetic self-review.
        font_info = subprocess.check_output(
            ["fc-match", "-f", "%{file}\n%{index}\n", "Noto Serif CJK TC:style=Bold"], text=True).splitlines()
        backend = MeasuredBackend(font_info[0], int(font_info[1]))
        source_request = request("活動公告", size=(1600, 900))
        source = self.pipeline.run(source_request, backend)
        source_id = source["task"]["task_id"]
        source_path = self.root / "measured-source.png"
        source_path.write_bytes(self.pipeline.candidate_bytes(source_id))
        box = source["data"]["backend_metadata"]["layout"]["fields"]["title"]["box"]
        target = request("集合提醒", size=(1600, 900))
        target["edit"] = {"editable": ["content.title"], "reference": source_path.name}
        edited = self.pipeline.run(target, backend, reference=source_path,
                                   source_request=source_request, regions={"content.title": box})
        task_id = edited["task"]["task_id"]
        self.assertEqual(edited["data"]["backend_metadata"]["source_correspondence"], "exact_decoded_pixels")
        self.assertEqual(edited["data"]["checks"]["edit_regression"]["pixel_regression"], "pass")
        self.assertGreater(edited["data"]["checks"]["edit_regression"]["changed_pixel_count"], 0)
        self.assertEqual(edited["data"]["backend_metadata"]["layout"]["fields"]["title"]["source"], "集合提醒")
        self.pipeline.review(task_id, self.synthetic_review(edited))
        manifest = self.pipeline.export(task_id, self.root / "measured-delivery")
        self.assertEqual((self.root / "measured-delivery/artwork.png").read_bytes(), self.pipeline.candidate_bytes(task_id))
        self.assertEqual(manifest["review_kind"], "self")
        self.assertEqual(manifest["user_approval"], "not_recorded")


if __name__ == "__main__":
    unittest.main()
