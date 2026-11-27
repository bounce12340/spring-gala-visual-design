#!/usr/bin/env python3
"""Build standalone instructions and deterministic allowlisted package."""
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dist"
REFERENCES = (
    "design-system", "templates", "workflows", "quality-checklist",
    "preferences-and-anti-patterns", "agent-portability", "quality-gates",
    "evaluation-rubric", "defect-classification", "reviewer-protocol",
    "regression-testing", "feedback-protocol", "hybrid-rendering", "visual-examples", "system-verification", "layered-rendering", "master-registry", "fidelity-routing", "native-generation-benchmark",
)
TEMPLATES = ("event-cover","prize-announcement","prize-ranking","game-rules",
             "game-video","event-flow","queue-guidance","general-notice")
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
]


def build(root=ROOT, out=OUT):
    root, out = root.resolve(), out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    def read(path):
        source = root / path
        if source.is_symlink() or not source.resolve().is_relative_to(root):
            raise ValueError(f"Unsafe package path: {path}")
        return source.read_bytes()
    def unlink_local(text):
        return re.sub(r"\[([^\]]+)\]\(([^)]+)\)",
                      lambda m: m.group(0) if m[2].startswith("https://") else m[1], text)
    standalone = unlink_local(read("SKILL.md").decode("utf-8"))
    standalone += "\n\n## 單檔使用說明\n以下附上文字規範；SVG、JSON 與程式未內嵌，選用工具請從公開套件取得。無工具可按規則手動執行。\n"
    for name in REFERENCES:
        standalone += "\n\n---\n\n" + unlink_local(read(f"references/{name}.md").decode("utf-8"))
    (out/"SKILL.standalone.md").write_text(standalone, encoding="utf-8")
    target = out/"spring-gala-visual-design.zip"
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for path in sorted(FILES):
            info = zipfile.ZipInfo("spring-gala-visual-design/" + path, date_time=(2020,1,1,0,0,0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, read(path))
    return target


if __name__ == "__main__":
    print(build())
