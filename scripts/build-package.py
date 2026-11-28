#!/usr/bin/env python3
"""Build standalone instructions and deterministic allowlisted package."""
import ast
import posixpath
import re
import os
import stat
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import quote, unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dist"
REPOSITORY = "https://github.com/bounce12340/spring-gala-visual-design"
RAW_REPOSITORY = "https://raw.githubusercontent.com/bounce12340/spring-gala-visual-design"
REFERENCES = (
    "design-system", "templates", "workflows", "quality-checklist",
    "preferences-and-anti-patterns", "agent-portability", "quality-gates",
    "evaluation-rubric", "defect-classification", "reviewer-protocol", "workflow-v3", "migration-v3",
    "regression-testing", "feedback-protocol", "hybrid-rendering", "visual-examples", "system-verification", "layered-rendering", "master-registry", "fidelity-routing", "native-generation-benchmark", "hardening-v23", "execution-v24",
)
TEMPLATES = ("event-cover","prize-announcement","prize-ranking","game-rules",
             "game-video","event-flow","queue-guidance","general-notice")
STANDALONE_REFERENCES = ("design-system", "templates", "preferences-and-anti-patterns",
                         "workflow-v3", "migration-v3", "native-generation-benchmark")
FILES = [
    "SKILL.md", "README.md", "CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md", ".gitignore", "assets/README.md",
    "assets/design-tokens.json", "assets/templates/README.md",
    *[f"assets/templates/{x}.svg" for x in TEMPLATES],
    *[f"references/{x}.md" for x in REFERENCES],
    "schemas/qa-report.schema.json", "schemas/design-request.schema.json",
    "examples/annual-event.yaml", "examples/qa-report.json", "examples/qa-report.yaml",
    "examples/design-request.json", "examples/render-prize.json", "examples/render-game.json",
    "tests/acceptance-cases.md", "tests/quality-benchmark.md", "tests/regression-cases.md",
    "tests/test_quality.py", "tests/test_system.py", "tests/verification-matrix.md",
    "scripts/README.md", "scripts/evaluate-quality.py", "scripts/validate-content.py",
    "scripts/render-template.py", "scripts/validate-skill.py", "scripts/build-package.py",
    "requirements-dev.txt", "requirements-layered.txt",
    "assets/layered/README.md", "assets/layered/layouts.json",
    "assets/layered/prize-announcement.svg", "assets/layered/game-rules.svg",
    "examples/layered-prize.json", "examples/layered-game.json", "examples/master-registry.json",
    "scripts/render-layered.py", "tests/test_layered.py", "tests/visual-regression-v21.md",
    "assets/premium/README.md", *[f"assets/premium/{x}.svg" for x in ("coins","trophy","gift","tablet","megaphone","music")],
    "scripts/replay-master.py", "tests/test_replay.py", "examples/private-master-manifest.json",
    "scripts/contracts.py", "scripts/task-gate.py", "scripts/render-adaptive.py", "scripts/normalize-print.py", "tests/test_hardening.py", "tests/defect-register-v23.md", "scripts/language-review.py", "scripts/generation-adapter.py", "tests/test_execution.py", "tests/defect-register-v24.md",
    "scripts/gala.py",
    *[f"scripts/gala/{name}.py" for name in ("__init__", "__main__", "legacy", "model", "artifacts", "backends", "reviews", "store", "workflow", "cli")],
    *[f"tests/test_v3_{name}.py" for name in ("artifacts", "model", "store", "workflow", "cli", "batch", "regressions")],
    "examples/v3-game.json", "tests/defect-disposition-v3.md", "tests/verification-v3.0.0.md", "tests/verification-v3.0.1.md",
]


def package_version(data):
    """Read gala.__version__ from the packaged source without executing it."""
    source = ast.parse(data["scripts/gala/__init__.py"].decode("utf-8"))
    versions = [ast.literal_eval(node.value) for node in source.body
                if isinstance(node, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == "__version__"
                        for target in node.targets)]
    if len(versions) != 1 or not isinstance(versions[0], str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", versions[0]):
        raise ValueError("One literal gala.__version__ is required for versioned package links")
    return versions[0]


def versioned_links(text, source_path, version, files):
    """Preserve inline resource links when relocating source Markdown into one file.

    Relative paths are resolved from the original document, including fragment-only
    links. Directory targets use GitHub's tree view; files use its blob view.
    Only allowlisted resources are linkable, so the portable document cannot point
    at a missing or privately excluded local file. External links stay untouched.
    """
    pattern = re.compile(r"(?P<open>!?\[[^\]\n]*\]\()(?P<target><[^>\n]*>|[^\s)\n]+)(?P<title>\s+(?:\"[^\"]*\"|'[^']*'))?(?P<close>\))")

    def convert(match):
        destination = match["target"]
        bracketed = destination.startswith("<") and destination.endswith(">")
        raw = destination[1:-1] if bracketed else destination
        parsed = urlsplit(raw)
        if parsed.scheme or parsed.netloc:
            return match.group(0)
        local = unquote(parsed.path)
        if local.startswith("/") or "\\" in local:
            raise ValueError("Unsafe local Markdown link: " + raw)
        resolved = posixpath.normpath(posixpath.join(str(PurePosixPath(source_path).parent), local)) if local else source_path
        if resolved == ".." or resolved.startswith("../"):
            raise ValueError("Local Markdown link escapes the package: " + raw)
        if resolved in files:
            view = "blob"
        elif resolved == "." or any(path.startswith(resolved.rstrip("/") + "/") for path in files):
            view = "tree"
        else:
            raise ValueError("Local Markdown link is not a packaged resource: " + source_path + " -> " + raw)
        url = f"{REPOSITORY}/{view}/v{version}"
        if resolved != ".":
            url += "/" + quote(resolved, safe="/")
        if parsed.query:
            url += "?" + parsed.query
        if parsed.fragment:
            url += "#" + parsed.fragment
        if bracketed:
            url = "<" + url + ">"
        return match["open"] + url + (match["title"] or "") + match["close"]

    return pattern.sub(convert, text)


def standalone_document(data):
    version = package_version(data)
    tag = "v" + version
    entrypoint = versioned_links(data["SKILL.md"].decode("utf-8"), "SKILL.md", version, data)
    frontmatter = re.match(r"\A---\r?\n.*?\r?\n---(?:\r?\n|$)", entrypoint, re.DOTALL)
    if frontmatter is None:
        raise ValueError("Standalone entrypoint requires YAML frontmatter")
    resources = (
        f"\n## Standalone runtime resources ({tag})\n\n"
        "This file embeds the core instructions and selected references. Download the matching "
        "runtime package for scripts, schemas, examples and assets.\n\n"
        f"- [Runtime ZIP]({REPOSITORY}/releases/download/{tag}/spring-gala-visual-design.zip)\n"
        f"- [Versioned source]({REPOSITORY}/tree/{tag})\n"
        f"- [Design request schema]({RAW_REPOSITORY}/{tag}/schemas/design-request.schema.json)\n\n"
    )
    standalone = entrypoint[:frontmatter.end()] + resources + entrypoint[frontmatter.end():]
    standalone += "\n\n## Single-file use\nThe text references below are embedded; use the versioned links for other resources. Without an execution environment, follow the skill's specification-only path.\n"
    for name in STANDALONE_REFERENCES:
        source_path = f"references/{name}.md"
        standalone += "\n\n---\n\n" + versioned_links(data[source_path].decode("utf-8"), source_path, version, data)
    return standalone


def build(root=ROOT, out=OUT):
    if not hasattr(os,"O_NOFOLLOW") or not hasattr(os,"O_DIRECTORY"):
        raise ValueError("Secure packaging requires POSIX no-follow support")
    root=Path(root)
    if root.is_symlink():raise ValueError("Symlinked repository root")
    root, out = root.resolve(), Path(out).absolute()
    if out.is_symlink() or any(p.is_symlink() for p in out.parents):raise ValueError("Symlinked output directory")
    out.mkdir(parents=True, exist_ok=True)
    def read(path):
        parts=Path(path).parts
        if not parts or Path(path).is_absolute() or ".." in parts:
            raise ValueError("Unsafe allowlist path")
        # Reject every symlink component; open relative to pinned directory descriptors on POSIX.
        fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:
            for part in parts[:-1]:
                nxt=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
                os.close(fd);fd=nxt
            f=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW,dir_fd=fd)
            with os.fdopen(f,"rb") as stream:
                st=os.fstat(stream.fileno())
                if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:
                    raise ValueError("Unsafe nonregular or hard-linked package entry")
                return stream.read()
        finally:os.close(fd)
    data={p:read(p) for p in FILES}
    standalone = standalone_document(data)
    if any((out/n).is_symlink() for n in ("SKILL.standalone.md","spring-gala-visual-design.zip")):raise ValueError("Symlinked output file")
    (out/"SKILL.standalone.md").write_text(standalone, encoding="utf-8")
    target = out/"spring-gala-visual-design.zip"
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for path in sorted(FILES):
            info = zipfile.ZipInfo("spring-gala-visual-design/" + path, date_time=(2020,1,1,0,0,0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data[path])
    return target


if __name__ == "__main__":
    print(build())
