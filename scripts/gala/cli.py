"""Command-line access to the v3 pipeline; every generated image is a candidate."""

import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys

from . import __version__
from .artifacts import read_image
from .backends import ImportBackend, MeasuredBackend
from .model import canonical, loads
from .workflow import Pipeline, read_snapshot


def _read_json(path):
    return loads(read_snapshot(path).decode("utf-8"))


def _write_output(path, raw):
    """Reserve a new output exclusively and remove an interrupted partial write."""
    path = Path(path).absolute()
    if not path.parent.is_dir() or any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError("Output requires an existing nonsymlink parent and a new file")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                 getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return str(path)


def _summary(run):
    task = run.get("task", run)
    result = {"task_id": task["task_id"], "task_sha256": task["task_sha256"],
              "state": run["state"], "revision": run["revision"],
              "review_provenance": run.get("data", {}).get("review", {}).get("provenance", "not_recorded"),
              "user_approval": "not_recorded"}
    for field in ("artifact", "failure", "rejection", "batch_id", "batch_index"):
        if field in run.get("data", {}):
            result[field] = run["data"][field]
    return result


def _request_options(parser):
    parser.add_argument("request", help="Structured design request JSON")
    parser.add_argument("--reference", help="Actual reference PNG or JPEG")
    parser.add_argument("--source-request", help="Source structured request JSON for a bounded edit")
    parser.add_argument("--regions", help="Changed-field pixel regions JSON for a bounded edit")
    parser.add_argument("--task-id", help="Optional workspace-unique task ID")


def _font_options(parser):
    parser.add_argument("--font", required=True, help="Actual font file used for measured rendering")
    parser.add_argument("--font-index", type=int, default=0, help="Font collection face index")


def _create_arguments(arguments):
    return {"reference": arguments.reference,
            "source_request": _read_json(arguments.source_request) if arguments.source_request else None,
            "regions": _read_json(arguments.regions) if arguments.regions else None,
            "task_id": arguments.task_id}


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--version", action="version", version=__version__)
    result.add_argument("--workspace", required=True, help="Private local run workspace")
    commands = result.add_subparsers(dest="command", required=True)
    _request_options(commands.add_parser("create", help="Compile and snapshot a new task"))
    batch_create = commands.add_parser("batch-create", help="Compile an ordered batch from explicit item requests")
    batch_create.add_argument("input", help="JSON object with exactly series_id and items")
    batch_inspect = commands.add_parser("batch-inspect", help="Verify every reviewed member of a compiled batch")
    batch_inspect.add_argument("batch_id")
    run = commands.add_parser("run", help="Create, render and inspect a measured candidate")
    _request_options(run)
    _font_options(run)
    generate = commands.add_parser("generate", help="Render a compiled task as a candidate")
    generate.add_argument("task")
    _font_options(generate)
    ingest = commands.add_parser("ingest", help="Import and inspect an externally generated image")
    ingest.add_argument("task")
    ingest.add_argument("image")
    for command, help_text in (
        ("inspect", "Check a generated candidate"),
        ("status", "Show the current run state"),
        ("prepare", "Print the complete explicit task for an authorized external host"),
    ):
        item = commands.add_parser(command, help=help_text)
        item.add_argument("task")
    for command, help_text in (
        ("preview", "Write an unapproved candidate preview to a new file"),
        ("review-template", "Write an unfilled review form to a new JSON file"),
    ):
        item = commands.add_parser(command, help=help_text)
        item.add_argument("task")
        item.add_argument("output")
    review = commands.add_parser("review", help="Record actual observations from a completed review JSON")
    review.add_argument("task")
    review.add_argument("report")
    reject = commands.add_parser("reject", help="Record an explicit rejection")
    reject.add_argument("task")
    reject.add_argument("reason")
    export = commands.add_parser("export", help="Export a candidate with its accepted recorded review")
    export.add_argument("task")
    export.add_argument("destination", help="New output directory")
    for command, help_text in (
        ("recover-export", "Reconcile an interrupted export without regenerating or overwriting"),
        ("fail-interrupted", "Mark an interrupted generation or export failed without retrying"),
    ):
        item = commands.add_parser(command, help=help_text)
        item.add_argument("task")
        item.add_argument("--worker-stopped", action="store_true", required=True,
                          help="Confirm that the old worker has stopped")
    return result


def main(argv=None):
    arguments = parser().parse_args(argv)
    try:
        pipeline = Pipeline(arguments.workspace)
        command = arguments.command
        if command == "create":
            output = _summary(pipeline.create(_read_json(arguments.request), **_create_arguments(arguments)))
        elif command == "batch-create":
            descriptor = _read_json(arguments.input)
            if not isinstance(descriptor, dict) or set(descriptor) != {"series_id", "items"}:
                raise ValueError("Batch input must contain exactly series_id and items")
            output = pipeline.create_batch(descriptor["items"], descriptor["series_id"])
        elif command == "batch-inspect":
            output = pipeline.inspect_batch(arguments.batch_id)
        elif command == "run":
            output = _summary(pipeline.run(_read_json(arguments.request),
                              MeasuredBackend(arguments.font, arguments.font_index),
                              **_create_arguments(arguments)))
        elif command == "generate":
            output = _summary(pipeline.generate(arguments.task,
                              MeasuredBackend(arguments.font, arguments.font_index)))
        elif command == "ingest":
            pipeline.generate(arguments.task, ImportBackend(arguments.image))
            output = _summary(pipeline.inspect(arguments.task))
        elif command == "inspect":
            output = _summary(pipeline.inspect(arguments.task))
        elif command == "status":
            output = _summary(pipeline.status(arguments.task))
        elif command == "prepare":
            payload = pipeline.prepare(arguments.task)
            output = {"task": payload.task, "reference_bytes_included": False}
        elif command == "preview":
            raw = pipeline.candidate_bytes(arguments.task)
            record = read_image(raw, Path(arguments.output).name)
            output = {"task_id": arguments.task, "kind": "candidate_preview",
                      "path": _write_output(arguments.output, raw),
                      "artifact_sha256": record["sha256"], "user_approval": "not_recorded"}
        elif command == "review-template":
            report = pipeline.draft_review(arguments.task)
            output = {"task_id": arguments.task, "kind": "unfilled_review_template",
                      "path": _write_output(arguments.output, canonical(report)),
                      "decision": "pending"}
        elif command == "review":
            output = _summary(pipeline.review(arguments.task, _read_json(arguments.report)))
        elif command == "reject":
            output = _summary(pipeline.reject(arguments.task, arguments.reason))
        elif command == "export":
            output = pipeline.export(arguments.task, arguments.destination)
        elif command == "recover-export":
            output = pipeline.recover_export(arguments.task)
        elif command == "fail-interrupted":
            output = _summary(pipeline.store.fail_interrupted(arguments.task))
        else:
            raise ValueError("Unsupported command")
        print(json.dumps(output, ensure_ascii=False, sort_keys=True, allow_nan=False))
        return 0
    except (ValueError, OSError, TypeError, KeyError, sqlite3.Error) as exc:
        print(json.dumps({"command": arguments.command, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
