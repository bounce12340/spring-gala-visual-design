#!/usr/bin/env python3
"""Optional structural checks, not image quality certification."""
import json
import re
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent


def validate(root=ROOT):
    import yaml
    from jsonschema import Draft202012Validator
    errors = []
    text = (root / "SKILL.md").read_text(encoding="utf-8")
    parts = text.split("---", 2)
    if len(parts) != 3 or parts[0].strip():
        return ["Missing YAML frontmatter"]
    front = yaml.safe_load(parts[1])
    if front.get("name") != "spring-gala-visual-design":
        errors.append("Unexpected skill name")
    if not 1 <= len(front.get("description", "")) <= 1024:
        errors.append("Invalid description length")
    version = front.get("metadata", {}).get("version")
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(version)):
        errors.append("Invalid version")
    if f"v{version}" not in (root / "README.md").read_text(encoding="utf-8"):
        errors.append("README version mismatch")
    if f"## {version}" not in (root / "CHANGELOG.md").read_text(encoding="utf-8"):
        errors.append("CHANGELOG version mismatch")
    for path in [root/"SKILL.md", root/"README.md", *sorted((root/"references").glob("*.md"))]:
        for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", link) or link.startswith("#"):
                continue
            dest = (path.parent / link.split("#")[0]).resolve()
            if not dest.is_relative_to(root.resolve()) or not dest.exists():
                errors.append(f"{path.name}: broken or unsafe link {link}")
    for path in sorted((root/"schemas").glob("*.json")):
        Draft202012Validator.check_schema(json.loads(path.read_text(encoding="utf-8")))
    templates = sorted((root/"assets/templates").glob("*.svg"))
    if len(templates) != 8:
        errors.append("Expected eight SVG candidates")
    for path in templates:
        tree = ET.parse(path)
        nodes = list(tree.iter())
        fields = [n.get("data-field") for n in nodes if n.get("data-field")]
        if not fields or len(set(fields)) != len(fields):
            errors.append(f"{path.name}: missing or duplicate fields")
        for node in nodes:
            tag = node.tag.split("}")[-1]
            if tag in {"script", "foreignObject", "image", "use"} or any(
                a.split("}")[-1].lower().startswith("on") or a.split("}")[-1] == "href"
                for a in node.attrib
            ):
                errors.append(f"{path.name}: unsupported active or external SVG element")
            if node.get("data-field") and len(node.text or "") > int(node.get("data-max-chars","0")):
                errors.append(f"{path.name}: sample text exceeds declared limit")
    return errors


if __name__ == "__main__":
    try:
        errors = validate()
    except Exception as exc:
        print(f"Validation error: {exc}", file=sys.stderr)
        sys.exit(2)
    print(json.dumps({"status":"fail" if errors else "pass","errors":errors,
                      "scope":"repository structure only"}, ensure_ascii=False, indent=2))
    sys.exit(1 if errors else 0)
