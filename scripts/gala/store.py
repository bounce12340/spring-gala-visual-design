"""Local, durable run state and immutable content snapshots.

Checksums detect changed bytes; this store is not an authentication boundary against
an operator who can rewrite the database and its checksums. Keep the workspace
private. Failed or interrupted runs are never silently retried.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import tempfile


MAX_BLOB_BYTES = 100 * 1024 * 1024
TRANSITIONS = {
    "compiled": {"generating"},
    "generating": {"candidate", "failed"},
    "candidate": {"checked", "failed"},
    "checked": {"reviewed", "rejected"},
    "reviewed": {"exporting", "rejected"},
    "exporting": {"exported", "failed"},
    "exported": set(),
    "failed": set(),
    "rejected": set(),
}


def _canonical(value):
    def check_keys(item):
        if isinstance(item, dict):
            if any(not isinstance(key, str) for key in item):
                raise ValueError("JSON object keys must be strings")
            for child in item.values():
                check_keys(child)
        elif isinstance(item, (list, tuple)):
            for child in item:
                check_keys(child)
    check_keys(value)
    try:
        return json.dumps(value, sort_keys=True, ensure_ascii=False,
                          separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("Storage data must be finite JSON") from exc


def _decode(text):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate stored JSON key")
            result[key] = value
        return result
    def finite(value):
        raise ValueError("Non-finite stored JSON")
    return json.loads(text, object_pairs_hook=unique, parse_constant=finite)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _hash_text(text):
    return _sha(text.encode("utf-8"))


def _task_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", value):
        raise ValueError("Task ID must contain 1–100 letters, digits, underscores or hyphens")


def _digest(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("Expected a lowercase SHA-256 digest")


def _timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _no_symlink(path):
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError("Symlinked storage paths are not supported")


class Store:
    """One private workspace, with state transitions serialized by SQLite."""

    def __init__(self, root):
        root = Path(root).expanduser().absolute()
        _no_symlink(root)
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.root = root.resolve(strict=True)
        self.blobs = self.root / "blobs"
        self.database = self.root / "runs.sqlite3"
        _no_symlink(self.blobs)
        self.blobs.mkdir(exist_ok=True, mode=0o700)
        self._check_paths()
        # Pre-create with private permissions; sqlite otherwise uses the process umask.
        try:
            fd = os.open(self.database, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                         getattr(os, "O_NOFOLLOW", 0), 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        with self._transaction(write=True) as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS store_meta "
                               "(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            connection.execute("INSERT OR IGNORE INTO store_meta VALUES ('schema_version', '1')")
            version = connection.execute("SELECT value FROM store_meta WHERE key='schema_version'").fetchone()[0]
            if version != "1":
                raise ValueError("Unsupported store schema version")
            connection.execute("""CREATE TABLE IF NOT EXISTS tasks (
                task_id TEXT PRIMARY KEY, payload TEXT NOT NULL, payload_sha256 TEXT NOT NULL,
                state TEXT NOT NULL, revision INTEGER NOT NULL,
                data TEXT NOT NULL, data_sha256 TEXT NOT NULL)""")
            connection.execute("""CREATE TABLE IF NOT EXISTS events (
                task_id TEXT NOT NULL REFERENCES tasks(task_id), revision INTEGER NOT NULL,
                from_state TEXT, to_state TEXT NOT NULL, timestamp TEXT NOT NULL,
                data TEXT NOT NULL, PRIMARY KEY(task_id, revision))""")

    def _check_paths(self):
        for path in (self.root, self.blobs, self.database,
                     Path(str(self.database) + "-journal"),
                     Path(str(self.database) + "-wal"), Path(str(self.database) + "-shm")):
            _no_symlink(path)
        if not self.root.is_dir() or not self.blobs.is_dir():
            raise ValueError("Storage directories are missing")
        if self.database.exists() and not self.database.is_file():
            raise ValueError("Storage database must be a regular file")

    @contextmanager
    def _transaction(self, write=False):
        self._check_paths()
        connection = sqlite3.connect(self.database, timeout=10, isolation_level=None)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("PRAGMA synchronous=FULL")
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    def create(self, task, *, initial_data=None):
        if not isinstance(task, dict):
            raise ValueError("Task must be a JSON object")
        _task_id(task.get("task_id"))
        _digest(task.get("task_sha256"))
        version = task.get("schema_version")
        if not ((isinstance(version, str) and version.strip()) or
                (type(version) is int and version > 0)):
            raise ValueError("Task schema version is required")
        payload = _canonical(task)
        if initial_data is None:
            initial_data = {}
        if not isinstance(initial_data, dict):
            raise ValueError("Initial run data must be a JSON object")
        initial_payload = _canonical(initial_data)
        task_id = task["task_id"]
        with self._transaction(write=True) as connection:
            try:
                connection.execute("INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?, ?)",
                                   (task_id, payload, _hash_text(payload), "compiled", 0,
                                    initial_payload, _hash_text(initial_payload)))
            except sqlite3.IntegrityError as exc:
                raise ValueError("Task ID already exists in this workspace") from exc
            connection.execute("INSERT INTO events VALUES (?, ?, ?, ?, ?, ?)",
                               (task_id, 0, None, "compiled", _timestamp(), initial_payload))
            return self._get(connection, task_id)

    def _get(self, connection, task_id):
        row = connection.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
        if row is None:
            raise ValueError("Unknown task ID")
        if _hash_text(row["payload"]) != row["payload_sha256"]:
            raise ValueError("Stored task snapshot checksum mismatch")
        if _hash_text(row["data"]) != row["data_sha256"]:
            raise ValueError("Stored task data checksum mismatch")
        task = _decode(row["payload"])
        if task.get("task_id") != task_id:
            raise ValueError("Stored task identity mismatch")
        data = _decode(row["data"])
        events = [dict(event) for event in connection.execute(
            "SELECT revision, from_state, to_state, timestamp, data FROM events "
            "WHERE task_id=? ORDER BY revision", (task_id,))]
        state, merged = None, {}
        for revision, event in enumerate(events):
            if event["revision"] != revision or event["from_state"] != state:
                raise ValueError("Stored event sequence mismatch")
            if (revision == 0 and event["to_state"] != "compiled") or (
                    revision > 0 and event["to_state"] not in TRANSITIONS.get(state, set())):
                raise ValueError("Stored state transition mismatch")
            event["data"] = _decode(event["data"])
            if not isinstance(event["data"], dict):
                raise ValueError("Stored event data must be an object")
            merged.update(event["data"])
            state = event["to_state"]
        if not events or len(events) != row["revision"] + 1 or state != row["state"] or merged != data:
            raise ValueError("Stored state does not match its event history")
        return {"task": task, "state": state, "revision": row["revision"],
                "data": data, "events": events}

    def get(self, task_id):
        _task_id(task_id)
        with self._transaction() as connection:
            return self._get(connection, task_id)

    def transition(self, task_id, expected_state, new_state, data, expected_revision=None):
        _task_id(task_id)
        if new_state not in TRANSITIONS.get(expected_state, set()):
            raise ValueError("Illegal state transition")
        if not isinstance(data, dict):
            raise ValueError("Transition data must be a JSON object")
        if expected_revision is not None and (type(expected_revision) is not int or expected_revision < 0):
            raise ValueError("Expected revision must be a nonnegative integer")
        event_data = _canonical(data)
        with self._transaction(write=True) as connection:
            current = self._get(connection, task_id)
            if current["state"] != expected_state:
                raise ValueError("Stale task state")
            if expected_revision is not None and current["revision"] != expected_revision:
                raise ValueError("Stale task revision")
            merged = _canonical({**current["data"], **_decode(event_data)})
            revision = current["revision"] + 1
            connection.execute("UPDATE tasks SET state=?, revision=?, data=?, data_sha256=? "
                               "WHERE task_id=?", (new_state, revision, merged, _hash_text(merged), task_id))
            connection.execute("INSERT INTO events VALUES (?, ?, ?, ?, ?, ?)",
                               (task_id, revision, expected_state, new_state, _timestamp(), event_data))
            return self._get(connection, task_id)

    def fail_interrupted(self, task_id):
        """Record a host-confirmed interruption; this does not detect process death.

        The caller must establish that the worker has stopped. In particular, a
        published export directory may survive a crash before the database commit;
        recovery never treats that as an automatically successful export or retry.
        """
        current = self.get(task_id)
        if current["state"] not in {"generating", "exporting"}:
            raise ValueError("Only an interrupted generating or exporting run can be marked failed")
        reason = "interrupted_generation" if current["state"] == "generating" else "interrupted_export"
        return self.transition(task_id, current["state"], "failed", {
            "failure": {"reason": reason, "retry": "create_a_new_task"}
        }, expected_revision=current["revision"])

    def put_blob(self, raw):
        if not isinstance(raw, bytes) or len(raw) > MAX_BLOB_BYTES:
            raise ValueError("Blob must be bytes no larger than 100 MiB")
        self._check_paths()
        digest = _sha(raw)
        target = self.blobs / digest
        fd, temporary = tempfile.mkstemp(prefix=".pending-", dir=self.blobs)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                # Atomic, exclusive publication: never replace an existing snapshot.
                os.link(temporary, target, follow_symlinks=False)
            except FileExistsError:
                self.read_blob(digest)
            else:
                directory = os.open(self.blobs, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
        finally:
            os.unlink(temporary)
        return digest

    def read_blob(self, digest):
        _digest(digest)
        self._check_paths()
        path = self.blobs / digest
        _no_symlink(path)
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BLOB_BYTES:
                raise ValueError("Unsafe blob type or size")
            raw = stream.read(MAX_BLOB_BYTES + 1)
        if len(raw) > MAX_BLOB_BYTES or _sha(raw) != digest:
            raise ValueError("Stored blob checksum mismatch")
        return raw
