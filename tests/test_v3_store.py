"""Observable persistence and concurrency invariants for the local run store."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from gala.store import Store


def task(identifier="run-1", title="Synthetic test"):
    return {"task_id": identifier, "task_sha256": hashlib.sha256(title.encode()).hexdigest(),
            "schema_version": "1", "request": {"content": {"title": title}}}


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "workspace"
        self.store = Store(self.root)

    def test_snapshot_survives_restart_and_external_mutation(self):
        source = task()
        created = self.store.create(source)
        source["request"]["content"]["title"] = "mutated input"
        created["task"]["request"]["content"]["title"] = "mutated return"
        restored = Store(self.root).get("run-1")
        self.assertEqual(restored["task"]["request"]["content"]["title"], "Synthetic test")
        self.assertEqual(restored["state"], "compiled")
        self.assertEqual(restored["revision"], 0)

    def test_duplicate_identity_cannot_replace_different_content(self):
        self.store.create(task())
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.store.create(task(title="different content"))
        self.assertEqual(self.store.get("run-1")["task"], task())

    def test_initial_membership_is_snapshotted_with_initial_event(self):
        membership = {"batch_id": "a" * 64, "batch_index": 0, "context": {"label": "original"}}
        created = self.store.create(task(), initial_data=membership)
        membership["context"]["label"] = "changed input"
        created["data"]["context"]["label"] = "changed return"
        created["events"][0]["data"]["batch_id"] = "b" * 64
        restored = Store(self.root).get("run-1")
        expected = {"batch_id": "a" * 64, "batch_index": 0, "context": {"label": "original"}}
        self.assertEqual(restored["data"], expected)
        self.assertEqual(restored["events"][0]["data"], expected)
        advanced = self.store.transition("run-1", "compiled", "generating", {"backend": "fixture"})
        self.assertEqual(advanced["data"]["batch_id"], "a" * 64)
        with sqlite3.connect(self.store.database) as connection:
            connection.execute("UPDATE events SET data='{}' WHERE task_id='run-1' AND revision=0")
        with self.assertRaisesRegex(ValueError, "history"):
            self.store.get("run-1")

    def test_bad_initial_data_does_not_create_a_partial_run(self):
        for initial in ([], {"score": float("inf")}, {2: "invalid key"}):
            with self.subTest(initial=initial), self.assertRaises(ValueError):
                self.store.create(task(), initial_data=initial)
        with self.assertRaisesRegex(ValueError, "Unknown"):
            self.store.get("run-1")

    def test_safe_identifiers_and_finite_json(self):
        for identifier in ("../escape", "a/b", "", "x" * 101, "a b"):
            with self.subTest(identifier=identifier), self.assertRaises(ValueError):
                self.store.create(task(identifier))
        malformed = task()
        malformed["request"]["score"] = float("nan")
        with self.assertRaises(ValueError):
            self.store.create(malformed)
        malformed = task()
        malformed["request"][1] = "numeric key"
        with self.assertRaises(ValueError):
            self.store.create(malformed)

    def test_legal_lifecycle_merges_data_and_records_order(self):
        self.store.create(task())
        states = ["compiled", "generating", "candidate", "checked", "reviewed", "exporting", "exported"]
        for revision, (previous, current) in enumerate(zip(states, states[1:])):
            result = self.store.transition("run-1", previous, current,
                                           {current: "recorded"}, expected_revision=revision)
            self.assertEqual(result["revision"], revision + 1)
        restarted = Store(self.root).get("run-1")
        self.assertEqual([event["to_state"] for event in restarted["events"]], states)
        self.assertEqual(set(restarted["data"]), set(states[1:]))
        self.assertTrue(all(event["timestamp"].endswith("+00:00") for event in restarted["events"]))

    def test_cannot_skip_checks_or_reuse_stale_state(self):
        self.store.create(task())
        with self.assertRaisesRegex(ValueError, "Illegal"):
            self.store.transition("run-1", "compiled", "exported", {})
        with self.assertRaisesRegex(ValueError, "revision"):
            self.store.transition("run-1", "compiled", "generating", {}, expected_revision=4)
        self.store.transition("run-1", "compiled", "generating", {})
        with self.assertRaisesRegex(ValueError, "state"):
            self.store.transition("run-1", "compiled", "generating", {})
        self.assertEqual(self.store.get("run-1")["revision"], 1)

    def test_explicit_interruption_recovery_does_not_retry(self):
        self.store.create(task())
        self.store.transition("run-1", "compiled", "generating", {})
        restarted = Store(self.root)
        self.assertEqual(restarted.get("run-1")["state"], "generating")
        result = restarted.fail_interrupted("run-1")
        self.assertEqual(result["state"], "failed")
        self.assertEqual(result["data"]["failure"]["retry"], "create_a_new_task")
        with self.assertRaises(ValueError):
            restarted.transition("run-1", "failed", "generating", {})

    def test_concurrent_creation_has_one_winner(self):
        stores = [Store(self.root) for _ in range(8)]
        def create(store):
            try:
                store.create(task())
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(create, stores))
        self.assertEqual(results.count(True), 1)
        self.assertEqual(len(self.store.get("run-1")["events"]), 1)

    def test_concurrent_transition_has_one_winner(self):
        self.store.create(task())
        stores = [Store(self.root) for _ in range(8)]
        def advance(store):
            try:
                store.transition("run-1", "compiled", "generating", {}, expected_revision=0)
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(advance, stores))
        self.assertEqual(results.count(True), 1)
        self.assertEqual(self.store.get("run-1")["revision"], 1)

    def test_export_claim_is_exclusive_and_interruption_is_terminal(self):
        self.store.create(task())
        states = ["compiled", "generating", "candidate", "checked", "reviewed"]
        for previous, current in zip(states, states[1:]):
            self.store.transition("run-1", previous, current, {})
        stores = [Store(self.root) for _ in range(4)]
        def claim(store):
            try:
                store.transition("run-1", "reviewed", "exporting", {}, expected_revision=4)
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(list(pool.map(claim, stores)).count(True), 1)
        restarted = Store(self.root)
        self.assertEqual(restarted.get("run-1")["state"], "exporting")
        failed = restarted.fail_interrupted("run-1")
        self.assertEqual(failed["data"]["failure"]["reason"], "interrupted_export")
        with self.assertRaisesRegex(ValueError, "Stale task state"):
            self.store.transition("run-1", "exporting", "exported", {}, expected_revision=5)

    def test_concurrent_blob_writers_publish_one_complete_snapshot(self):
        stores = [Store(self.root) for _ in range(8)]
        raw = b"one immutable candidate" * 1000
        with ThreadPoolExecutor(max_workers=8) as pool:
            digests = list(pool.map(lambda store: store.put_blob(raw), stores))
        self.assertEqual(len(set(digests)), 1)
        self.assertEqual(self.store.read_blob(digests[0]), raw)
        self.assertEqual([path.name for path in self.store.blobs.iterdir()], [digests[0]])

    def test_database_error_rolls_back_state_and_event_together(self):
        self.store.create(task())
        with sqlite3.connect(self.store.database) as connection:
            connection.execute("CREATE TRIGGER refuse_event BEFORE INSERT ON events "
                               "WHEN NEW.revision > 0 BEGIN SELECT RAISE(ABORT, 'test interruption'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.transition("run-1", "compiled", "generating", {"attempt": "must roll back"})
        current = Store(self.root).get("run-1")
        self.assertEqual(current["state"], "compiled")
        self.assertEqual(current["revision"], 0)
        self.assertEqual(current["data"], {})
        self.assertEqual(len(current["events"]), 1)

    def test_payload_and_event_tampering_are_detected(self):
        self.store.create(task())
        with sqlite3.connect(self.store.database) as connection:
            payload = json.dumps(task(title="altered"))
            connection.execute("UPDATE tasks SET payload=? WHERE task_id='run-1'", (payload,))
        with self.assertRaisesRegex(ValueError, "snapshot checksum"):
            self.store.get("run-1")
        self.store.create(task("run-2"))
        with sqlite3.connect(self.store.database) as connection:
            connection.execute("UPDATE events SET to_state='exported' WHERE task_id='run-2'")
        with self.assertRaisesRegex(ValueError, "transition"):
            self.store.get("run-2")

    def test_blob_snapshot_is_deduplicated_and_checked_on_read(self):
        digest = self.store.put_blob(b"immutable reference")
        self.assertEqual(self.store.put_blob(b"immutable reference"), digest)
        self.assertEqual(Store(self.root).read_blob(digest), b"immutable reference")
        self.assertEqual([path.name for path in self.store.blobs.iterdir()], [digest])
        (self.store.blobs / digest).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.store.read_blob(digest)
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.store.put_blob(b"immutable reference")
        self.assertFalse(list(self.store.blobs.glob(".pending-*")))

    def test_blob_write_failure_leaves_no_partial_snapshot(self):
        with patch("gala.store.os.link", side_effect=OSError("test publication failure")):
            with self.assertRaises(OSError):
                self.store.put_blob(b"candidate")
        self.assertEqual(list(self.store.blobs.iterdir()), [])

    def test_symlinked_storage_or_blob_is_rejected(self):
        alias = Path(self.temp.name) / "alias"
        alias.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            Store(alias)
        target = Path(self.temp.name) / "outside"
        target.write_bytes(b"source")
        digest = hashlib.sha256(b"source").hexdigest()
        (self.store.blobs / digest).symlink_to(target)
        with self.assertRaises(ValueError):
            self.store.read_blob(digest)
        with self.assertRaises(ValueError):
            self.store.put_blob(b"source")


if __name__ == "__main__":
    unittest.main()
