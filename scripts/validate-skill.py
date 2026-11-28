#!/usr/bin/env python3
"""Optional structural checks, not image quality certification."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import contracts as ct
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
    if version != ct.VERSION:
        errors.append("Engine and skill version mismatch")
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
    def check_svg(tree,name):
        ids=[n.get("id") for n in tree.iter() if n.get("id")]
        if len(ids)!=len(set(ids)):errors.append(name+": duplicate SVG ID")
        for n in tree.iter():
            for value in n.attrib.values():
                for ref in re.findall(r"url\(#([^)]*)\)",value):
                    if ref not in ids:errors.append(name+": missing SVG reference "+ref)
    for path in sorted((root/"schemas").glob("*.json")):
        Draft202012Validator.check_schema(json.loads(path.read_text(encoding="utf-8")))
    templates = sorted((root/"assets/templates").glob("*.svg"))
    if len(templates) != 8:
        errors.append("Expected eight SVG candidates")
    for path in templates:
        tree = ET.parse(path)
        check_svg(tree,path.name)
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
    layered=root/"assets/layered"
    config=json.loads((layered/"layouts.json").read_text(encoding="utf-8"))
    if config.get("version") != version:
        errors.append("Layered layout version mismatch")
    canvas=config["canvas"]
    if set(config["templates"])!={"prize-announcement","game-rules"}:
        errors.append("Unexpected layered candidate templates")
    for name,spec in config["templates"].items():
        path=layered/spec["art"]
        if not path.resolve().is_relative_to(layered.resolve()):
            errors.append(f"{name}: unsafe artwork path")
            continue
        tree=ET.parse(path)
        check_svg(tree,path.name)
        if tree.getroot().get("viewBox") != f"0 0 {canvas['width']} {canvas['height']}":
            errors.append(f"{name}: artwork canvas mismatch")
        for node in tree.iter():
            tag=node.tag.split("}")[-1]
            if tag in {"script","foreignObject","image","use","text"} or any(
                a.split("}")[-1].lower().startswith("on") or a.split("}")[-1]=="href"
                for a in node.attrib
            ):
                errors.append(f"{name}: unsafe or preprinted artwork")
            for value in node.attrib.values():
                if "url(" in value and not re.fullmatch(r"url\(#[A-Za-z0-9_-]+\)",value):
                    errors.append(f"{name}: external artwork reference")
        boxes={}
        for key,s in spec["slots"].items():
            if s["style"] not in {"ink","navy","white","gold"} or s["align"] not in {"left","center"}:
                errors.append(f"{name}.{key}: invalid style or alignment")
            if s["max_size"]>min(512,canvas["height"]) or s["max_lines"]>20:
                errors.append(f"{name}.{key}: excessive font size or lines")
            box=(s["x"],s["y"],s["x"]+s["width"],s["y"]+s["height"])
            for other,b in boxes.items():
                if ct.rect_overlap(box,b):errors.append(f"{name}.{key}: overlaps {other}")
            boxes[key]=box
            if not (s["x"]>=0 and s["y"]>=0 and s["width"]>0 and s["height"]>0
                    and s["x"]+s["width"]<=canvas["width"] and s["y"]+s["height"]<=canvas["height"]
                    and 0<s["min_size"]<=s["max_size"] and s["max_lines"]>=1):
                errors.append(f"{name}.{key}: invalid safe box")
    premium=sorted((root/"assets/premium").glob("*.svg"))
    if len(premium)!=6:
        errors.append("Expected six original dimensional assets")
    for path in premium:
        tree=ET.parse(path)
        check_svg(tree,path.name)
        if tree.getroot().get("viewBox")!="0 0 240 240":
            errors.append(f"{path.name}: unexpected asset size")
        for n in tree.iter():
            if n.tag.split("}")[-1] in {"script","foreignObject","image","use","text"} or any(
                a.split("}")[-1].lower().startswith("on") or a.split("}")[-1]=="href" for a in n.attrib):
                errors.append(f"{path.name}: unsafe or preprinted asset")
            for value in n.attrib.values():
                if "url(" in value and not re.fullmatch(r"url\(#[A-Za-z0-9_-]+\)",value):
                    errors.append(f"{path.name}: external reference")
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
