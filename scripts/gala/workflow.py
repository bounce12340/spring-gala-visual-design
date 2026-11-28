"""The only v3 orchestration path from a request to a reviewed export.

This is a local operator-owned workspace, not a sandbox against its owner. Stored
checksums establish byte correspondence, not reviewer identity or human truth.
"""

from pathlib import Path
import hashlib
import os

from . import __version__
from .artifacts import MAX_BYTES, check_batch, check_edit, check_image, read_image
from .backends import Candidate, GenerationInput
from .model import canonical, compile_task, digest, loads, validate_task
from .reviews import review_template, validate_review
from .store import Store


def read_snapshot(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Input exceeds the image byte limit")
    return raw


def _write_new(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


class Pipeline:
    def __init__(self, workspace):
        self.store = Store(workspace)

    def _compile(self, request, *, reference=None, source_request=None, regions=None, task_id=None):
        raw = read_snapshot(reference) if reference is not None else None
        record = read_image(raw, Path(reference).name) if raw is not None else None
        task = compile_task(request, reference=record, source_request=source_request,
                            regions=regions, task_id=task_id)
        if task["edit_plan"]:
            check_image(raw, record["name"], task["source_request"]["canvas"])
        if raw is not None:
            self.store.put_blob(raw)
        return task

    def create(self, request, **options):
        return self.store.create(self._compile(request, **options))

    def _load(self, task_id):
        run = self.store.get(task_id)
        validate_task(run["task"])
        reference = run["task"]["reference"]
        if reference is not None:
            raw = self.store.read_blob(reference["sha256"])
            if canonical(read_image(raw, reference["name"])) != canonical(reference):
                raise ValueError("Reference snapshot metadata changed")
        return run

    def status(self, task_id):
        run = self._load(task_id)
        return {"task_id": task_id, "task_sha256": run["task"]["task_sha256"],
                "state": run["state"], "revision": run["revision"],
                "review_provenance": run["data"].get("review", {}).get("provenance", "not_recorded"),
                "user_approval": "not_recorded", "data": run["data"]}

    def prepare(self, task_id):
        run = self._load(task_id)
        if run["state"] != "compiled":
            raise ValueError("Only a compiled task may be prepared for generation")
        task = run["task"]
        raw = self.store.read_blob(task["reference"]["sha256"]) if task["reference"] else None
        return GenerationInput(canonical(task), raw)

    def generate(self, task_id, backend):
        run = self._load(task_id)
        if run["state"] != "compiled":
            raise ValueError("Generation requires a compiled task; create a new run for a retry")
        if not hasattr(backend, "generate") or not isinstance(getattr(backend, "name", None), str) or not backend.name.strip():
            raise ValueError("Provide an explicit named backend")
        payload = self.prepare(task_id)
        claimed = self.store.transition(task_id, "compiled", "generating", {"backend": backend.name},
                                        expected_revision=run["revision"])
        try:
            result = backend.generate(payload)
            if not isinstance(result, Candidate) or result.task_sha256 != run["task"]["task_sha256"]:
                raise ValueError("Provider returned a different task or invalid candidate")
            record = read_image(result.raw, result.name)
            # Snapshot metadata too; never preserve a mutable provider-owned object.
            metadata = loads(canonical(result.metadata))
            self.store.put_blob(result.raw)
            return self.store.transition(task_id, "generating", "candidate",
                {"artifact": record, "backend_metadata": metadata}, expected_revision=claimed["revision"])
        except Exception as exc:
            self.store.transition(task_id, "generating", "failed",
                                  {"failure": {"stage": "generation", "reason": str(exc)[:1000]}},
                                  expected_revision=claimed["revision"])
            raise

    def _checks(self, run):
        task, record = run["task"], run["data"]["artifact"]
        raw = self.store.read_blob(record["sha256"])
        actual = check_image(raw, record["name"], task["request"]["canvas"])
        if canonical(actual) != canonical(record):
            raise ValueError("Artifact metadata or snapshot changed")
        result = {"artifact": actual, "format_and_geometry": "pass",
                  "content_review": "not_verified", "language_review": "not_verified",
                  "visual_review": "not_verified", "edit_regression": "not_applicable"}
        if task["edit_plan"]:
            before = self.store.read_blob(task["reference"]["sha256"])
            result["edit_regression"] = check_edit(before, raw, task["edit_plan"]["regions"],
                                                    task["edit_plan"]["changed_fields"])
        return result

    def inspect(self, task_id):
        run = self._load(task_id)
        if run["state"] != "candidate":
            raise ValueError("Inspection requires a generated candidate")
        try:
            checks = self._checks(run)
        except Exception as exc:
            self.store.transition(task_id, "candidate", "failed",
                                  {"failure": {"stage": "inspection", "reason": str(exc)[:1000]}},
                                  expected_revision=run["revision"])
            raise
        return self.store.transition(task_id, "candidate", "checked",
                                     {"checks": checks, "checks_sha256": digest(checks)},
                                     expected_revision=run["revision"])

    def run(self, request, backend, **kwargs):
        task_id = self.create(request, **kwargs)["task"]["task_id"]
        self.generate(task_id, backend)
        return self.inspect(task_id)

    def candidate_bytes(self, task_id):
        run = self._load(task_id)
        if "artifact" not in run["data"]:
            raise ValueError("This run has no candidate")
        return self.store.read_blob(run["data"]["artifact"]["sha256"])

    def draft_review(self, task_id):
        run = self._load(task_id)
        if run["state"] != "checked":
            raise ValueError("Review requires a checked candidate")
        return review_template(run["task"], run["data"]["artifact"])

    def review(self, task_id, report):
        run = self._load(task_id)
        if run["state"] != "checked":
            raise ValueError("Review requires a checked candidate")
        self._verify_checks(run)
        record = validate_review(run["task"], run["data"]["artifact"], report)
        state = "reviewed" if report["decision"] == "accept" else "rejected"
        return self.store.transition(task_id, "checked", state, {"review": record},
                                     expected_revision=run["revision"])

    def reject(self, task_id, reason):
        """Record an explicit rejection, including one after an accepted review."""
        run = self._load(task_id)
        if run["state"] not in {"checked", "reviewed"} or not isinstance(reason, str) or not reason.strip():
            raise ValueError("A checked/reviewed candidate and rejection reason are required")
        return self.store.transition(task_id, run["state"], "rejected", {"rejection": reason},
                                     expected_revision=run["revision"])

    def _verify_checks(self, run):
        checks = self._checks(run)
        if digest(checks) != run["data"].get("checks_sha256") or canonical(checks) != canonical(run["data"].get("checks")):
            raise ValueError("Stored checks no longer match the actual task and artifact")

    def _ready(self, task_id, states=("reviewed",)):
        run = self._load(task_id)
        if run["state"] not in states:
            raise ValueError("Export requires completed checks and an accepted recorded review")
        self._verify_checks(run)
        review = validate_review(run["task"], run["data"]["artifact"], run["data"]["review"]["report"])
        if review["report"]["decision"] != "accept" or canonical(review) != canonical(run["data"]["review"]):
            raise ValueError("Accepted review evidence changed")
        return run

    def _export_payload(self, run):
        artifact = run["data"]["artifact"]
        files = {artifact["name"]: self.store.read_blob(artifact["sha256"]),
                 "task.json": canonical(run["task"]), "checks.json": canonical(run["data"]["checks"]),
                 "review.json": canonical(run["data"]["review"])}
        manifest = {"schema_version": 1, "engine_version": __version__, "task_id": run["task"]["task_id"],
                    "task_sha256": run["task"]["task_sha256"], "artifact": artifact,
                    "checks_sha256": run["data"]["checks_sha256"],
                    "review_sha256": run["data"]["review"]["review_sha256"],
                    "review_kind": run["data"]["review"]["report"]["reviewer"]["kind"],
                    "review_provenance": "operator_recorded", "reviewer_identity": "not_authenticated",
                    "independence": "not_verified", "user_approval": "not_recorded",
                    "delivery_status": "exported_with_recorded_review",
                    "files": {name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()}}
        if run["data"].get("export_engine_version"):
            manifest["engine_version"] = run["data"]["export_engine_version"]
        if run["data"].get("batch_id"):
            manifest.update(batch_id=run["data"]["batch_id"], batch_index=run["data"]["batch_index"])
        return files, manifest

    def export(self, task_id, destination):
        run = self._ready(task_id)
        if run["data"].get("batch_id"):
            self.inspect_batch(run["data"]["batch_id"])
        destination = Path(destination).absolute()
        if destination.exists() or destination.is_symlink() or not destination.parent.is_dir() or any(p.is_symlink() for p in destination.parents):
            raise ValueError("Export requires a new directory under an existing nonsymlink parent")
        files, manifest = self._export_payload(run)
        claimed = self.store.transition(task_id, "reviewed", "exporting",
                                        {"export_destination": str(destination), "export_engine_version": __version__},
                                        expected_revision=run["revision"])
        made = []
        owned = False
        try:
            destination.mkdir()  # Exclusive reservation; never overwrite an existing delivery.
            owned = True
            for name, raw in files.items():
                path = destination / name
                made.append(path)
                _write_new(path, raw)
            # This is the completion marker. No cross-filesystem/database atomicity is claimed.
            marker = destination / "manifest.json"
            made.append(marker)
            _write_new(marker, canonical(manifest))
            self.store.transition(task_id, "exporting", "exported",
                                  {"export_manifest_sha256": digest(manifest)}, expected_revision=claimed["revision"])
        except Exception as exc:
            if owned:
                for path in reversed(made):
                    path.unlink(missing_ok=True)
                try:
                    destination.rmdir()
                except OSError:
                    pass
            current = self.store.get(task_id)
            if current["state"] == "exporting" and current["revision"] == claimed["revision"]:
                self.store.transition(task_id, "exporting", "failed",
                                      {"failure": {"stage": "export", "reason": str(exc)[:1000]}},
                                      expected_revision=current["revision"])
            raise
        return manifest

    def recover_export(self, task_id):
        """Reconcile a completed directory after an interrupted DB transition.

        The operator must first establish that the old worker has stopped.
        Nothing is regenerated or overwritten.
        """
        run = self._ready(task_id, states=("exporting",))
        if run["data"].get("batch_id"):
            self.inspect_batch(run["data"]["batch_id"])
        directory = Path(run["data"]["export_destination"])
        if directory.is_symlink() or any(p.is_symlink() for p in directory.parents):
            raise ValueError("Unsafe recovery directory")
        files, manifest = self._export_payload(run)
        expected = {**files, "manifest.json": canonical(manifest)}
        if set(p.name for p in directory.iterdir()) != set(expected):
            raise ValueError("Incomplete or unexpected export files")
        for name, raw in expected.items():
            path = directory / name
            if path.is_symlink() or path.read_bytes() != raw:
                raise ValueError("Export recovery content mismatch: " + name)
        self.store.transition(task_id, "exporting", "exported",
                              {"export_manifest_sha256": digest(manifest), "export_recovered": True},
                              expected_revision=run["revision"])
        return manifest

    def create_batch(self, items, series_id):
        """Compile an explicit order before generation; each item owns one request.

        If an item is invalid, already compiled tasks remain resumable drafts.
        No successful batch descriptor is created for a partial batch.
        """
        if not isinstance(items, list) or not items or not isinstance(series_id, str) or not series_id.strip():
            raise ValueError("An ordered nonempty batch and series ID are required")
        tasks = []
        for item in items:
            if not isinstance(item, dict) or "request" not in item or set(item) - {"request", "reference", "source_request", "regions", "task_id"}:
                raise ValueError("Invalid batch item")
            request = loads(canonical(item["request"]))
            if not isinstance(request, dict):
                raise ValueError("Each batch request must be a structured JSON object")
            if request.get("series_id", series_id) != series_id:
                raise ValueError("Conflicting batch series ID")
            request["series_id"] = series_id
            options = {key: value for key, value in item.items() if key != "request"}
            tasks.append(self._compile(request, **options))
        ids = [task["task_id"] for task in tasks]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate task ID in batch")
        members = [{"task_id": task["task_id"], "task_sha256": task["task_sha256"]} for task in tasks]
        descriptor = {"schema_version": 1, "series_id": series_id, "members": members}
        batch_id = self.store.put_blob(canonical(descriptor))
        for index, task in enumerate(tasks):
            self.store.create(task, initial_data={"batch_id": batch_id, "batch_index": index})
        return {"batch_id": batch_id, **descriptor}

    def inspect_batch(self, batch_id):
        descriptor = loads(self.store.read_blob(batch_id))
        if (not isinstance(descriptor, dict) or set(descriptor) != {"schema_version", "series_id", "members"}
                or descriptor["schema_version"] != 1 or not isinstance(descriptor["members"], list) or not descriptor["members"]):
            raise ValueError("Invalid compiled batch descriptor")
        ids = [member["task_id"] for member in descriptor["members"]]
        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate task in batch")
        # An exporting member already has accepted review and immutable snapshots.
        # It need not finish publication before another member can be reconciled.
        runs = [self._ready(task_id, states=("reviewed", "exporting", "exported")) for task_id in ids]
        if any(run["data"].get("batch_id") != batch_id or run["data"].get("batch_index") != index
               for index, run in enumerate(runs)):
            raise ValueError("Batch membership or order differs from compiled run records")
        if any(run["task"]["task_sha256"] != member["task_sha256"]
               for run, member in zip(runs, descriptor["members"])):
            raise ValueError("Batch task identity mismatch")
        if any(run["task"]["request"].get("series_id") != descriptor["series_id"] for run in runs):
            raise ValueError("Batch member series mismatch")
        records = [run["data"]["artifact"] for run in runs]
        checked = check_batch(records)
        members = [{"task_id": run["task"]["task_id"], "task_sha256": run["task"]["task_sha256"],
                    "artifact_sha256": run["data"]["artifact"]["sha256"],
                    "review_sha256": run["data"]["review"]["review_sha256"]} for run in runs]
        return {"batch_id": batch_id, "series_id": descriptor["series_id"], "members": members,
                "batch_evidence_sha256": digest(members),
                "checks": checked, "series_visual_review": "operator_recorded_per_member",
                "independence": "not_verified", "user_approval": "not_recorded"}
