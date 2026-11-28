#!/usr/bin/env python3
"""Exercise the built ZIP independently of the source checkout.

One measured candidate is rendered. No review is completed and no approval is
fabricated. Export must remain blocked until an actual review is recorded.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

from PIL import Image

SOURCE_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIRECTORY = "spring-gala-visual-design"
TASK_ID = "package-smoke"


def extract_package(archive: Path, destination: Path) -> Path:
    """Accept bounded regular ZIP members under exactly one package directory."""
    with zipfile.ZipFile(archive) as package:
        members = package.infolist()
        if not members or len(members) > 500 or sum(item.file_size for item in members) > 20 * 1024 * 1024:
            raise ValueError("Unexpected package member count or expanded size")
        names = set()
        for item in members:
            relative = PurePosixPath(item.filename)
            mode = item.external_attr >> 16
            if (item.filename in names or relative.is_absolute() or ".." in relative.parts
                    or "\\" in item.filename or not relative.parts
                    or relative.parts[0] != PACKAGE_DIRECTORY or item.flag_bits & 1
                    or stat.S_ISLNK(mode)
                    or stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR)):
                raise ValueError("Unsafe or unexpected package entry: " + item.filename)
            names.add(item.filename)
            target = destination.joinpath(*relative.parts)
            if not target.resolve().is_relative_to(destination.resolve()):
                raise ValueError("Package path escapes extraction directory")
            if item.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with package.open(item) as source, target.open("xb") as output:
                    shutil.copyfileobj(source, output)
    root = destination / PACKAGE_DIRECTORY
    for required in ("scripts/gala.py", "scripts/validate-skill.py", "scripts/gala/__init__.py", "examples/v3-game.json"):
        if not (root / required).is_file():
            raise ValueError("Required packaged entry is missing: " + required)
    return root


def font_selection() -> tuple[str, int]:
    font = os.environ.get("GALA_TEST_FONT")
    if font:
        index = int(os.environ.get("GALA_TEST_FONT_INDEX", "0"))
    else:
        probe = subprocess.run(
            ["fc-match", "-f", "%{file}\n%{index}\n", "Noto Serif CJK TC:style=Bold"],
            text=True, capture_output=True, check=True, timeout=30)
        lines = probe.stdout.splitlines()
        if len(lines) < 2:
            raise ValueError("Fontconfig did not return a font path and collection index")
        font, index = lines[0], int(lines[1])
    path = Path(font).expanduser().resolve(strict=True)
    if not path.is_file() or index < 0:
        raise ValueError("An existing font file and nonnegative collection index are required")
    return str(path), index


def smoke(archive: Path) -> dict:
    archive = archive.resolve(strict=True)
    font, font_index = font_selection()
    environment = dict(os.environ)
    environment.pop("PYTHONPATH", None)
    environment.pop("PYTHONHOME", None)
    environment["PYTHONNOUSERSITE"] = "1"
    with tempfile.TemporaryDirectory(prefix="gala-package-smoke-") as temporary:
        temporary_root = Path(temporary)
        root = extract_package(archive, temporary_root / "extracted")
        workspace = temporary_root / "private-runs"

        def execute(arguments, *, expected_code=0):
            result = subprocess.run(
                [sys.executable, "-E", "-s", *map(str, arguments)], cwd=root,
                env=environment, text=True, capture_output=True, timeout=60)
            if result.returncode != expected_code:
                raise AssertionError(
                    f"Packaged command exited {result.returncode}, expected {expected_code}: {arguments}\n"
                    f"stdout: {result.stdout}\nstderr: {result.stderr}")
            return result

        def cli(*arguments, expected_code=0):
            result = execute(["scripts/gala.py", "--workspace", workspace, *arguments],
                             expected_code=expected_code)
            return json.loads(result.stdout if expected_code == 0 else result.stderr)

        # The child interpreter must resolve every core module from this extraction.
        provenance = execute(["-c", (
            "import json, pathlib, sys; sys.path.insert(0, 'scripts'); "
            "import gala, gala.workflow, gala.model, gala.legacy; "
            "print(json.dumps({'root': str(pathlib.Path.cwd()), "
            "'modules': [str(pathlib.Path(x.__file__).resolve()) for x in "
            "(gala, gala.workflow, gala.model, gala.legacy)], "
            "'legacy_root': str(gala.legacy.ROOT.resolve())}))"
        )])
        loaded = json.loads(provenance.stdout)
        if Path(loaded["root"]) != root or Path(loaded["legacy_root"]) != root:
            raise AssertionError("Packaged interpreter is using the wrong project root")
        if any(not Path(module).is_relative_to(root) for module in loaded["modules"]):
            raise AssertionError("Packaged interpreter leaked imports from outside the extraction")

        validation = json.loads(execute(["scripts/validate-skill.py"]).stdout)
        if validation.get("status") != "pass" or validation.get("errors"):
            raise AssertionError("Extracted package structure failed validation")

        run = cli("run", "examples/v3-game.json", "--font", font, "--font-index", font_index,
                  "--task-id", TASK_ID)
        if run.get("task_id") != TASK_ID or run.get("state") != "checked":
            raise AssertionError("Packaged render did not produce a checked candidate")
        if run.get("artifact", {}).get("size") != [1600, 900]:
            raise AssertionError("Packaged render reported incorrect dimensions")
        if run.get("user_approval") != "not_recorded":
            raise AssertionError("Rendering must not fabricate user approval")

        preview = temporary_root / "candidate.png"
        preview_result = cli("preview", TASK_ID, preview)
        with Image.open(preview) as image:
            image.load()
            if image.format != "PNG" or image.size != (1600, 900):
                raise AssertionError("Actual packaged preview is not a 1600 × 900 PNG")
        preview_digest = hashlib.sha256(preview.read_bytes()).hexdigest()
        if (preview_result.get("kind") != "candidate_preview"
                or preview_result.get("artifact_sha256") != preview_digest
                or run["artifact"]["sha256"] != preview_digest):
            raise AssertionError("Preview bytes do not match the recorded candidate")

        review_file = temporary_root / "unfilled-review.json"
        draft = cli("review-template", TASK_ID, review_file)
        review = json.loads(review_file.read_text(encoding="utf-8"))
        if (draft.get("decision") != "pending" or review.get("decision") != "pending"
                or not review.get("observed_fields")
                or any(value is not None for value in review["observed_fields"].values())
                or any(check.get("status") != "not_checked" for check in review["checks"].values())
                or review.get("reviewer", {}).get("name") != ""):
            raise AssertionError("Draft review was prefilled with unobserved claims")
        if review.get("artifact_sha256") != preview_digest or review.get("task_sha256") != run["task_sha256"]:
            raise AssertionError("Draft review is not bound to the packaged task and candidate")

        destination = temporary_root / "must-not-export"
        blocked = cli("export", TASK_ID, destination, expected_code=2)
        if not blocked.get("error") or destination.exists():
            raise AssertionError("Unreviewed package candidate was exported")
        status = cli("status", TASK_ID)
        if (status.get("state") != "checked" or status.get("review_provenance") != "not_recorded"
                or status.get("user_approval") != "not_recorded"
                or status.get("task_sha256") != run["task_sha256"]):
            raise AssertionError("Blocked export changed the candidate or its review state")
        return {"status": "pass", "scope": "extracted ZIP CLI workflow", "render_count": 1,
                "actual_png_size": [1600, 900], "task_state": status["state"],
                "review_decision": review["decision"], "unreviewed_export": "blocked",
                "source_checkout_imports": "none", "native_generation": "not_tested",
                "user_approval": "not_recorded"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path,
                        default=SOURCE_ROOT / "dist/spring-gala-visual-design.zip")
    arguments = parser.parse_args()
    print(json.dumps(smoke(arguments.archive), ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
