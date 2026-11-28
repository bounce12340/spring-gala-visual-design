#!/usr/bin/env python3
"""Optional deterministic SVG text renderer; does not claim visual approval."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import contracts as ct
import argparse
import json
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ("event-cover", "prize-announcement", "prize-ranking", "game-rules",
             "game-video", "event-flow", "queue-guidance", "general-notice")
NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)


def fields_of(tree):
    nodes = {}
    for node in tree.iter():
        field = node.get("data-field")
        if field:
            if field in nodes or node.tag != f"{{{NS}}}text":
                raise ValueError(f"Invalid or duplicate field: {field}")
            nodes[field] = node
    if not nodes:
        raise ValueError("No editable text fields")
    return nodes


def render(template, values):
    if template not in TEMPLATES:
        raise ValueError("Unknown template")
    if not isinstance(values, dict):
        raise ValueError("fields must be an object")
    tree = ET.parse(ROOT / "assets" / "templates" / (template + ".svg"))
    nodes = fields_of(tree)
    if set(values) != set(nodes):
        raise ValueError(f"Missing: {sorted(set(nodes)-set(values))}; extra: {sorted(set(values)-set(nodes))}")
    for field, node in nodes.items():
        value = values[field]
        if not isinstance(value, str) or not value.strip() or any(ord(ch) < 32 for ch in value):
            raise ValueError(f"Invalid single-line text: {field}")
        if len(value) > int(node.get("data-max-chars", "0")):
            raise ValueError(f"Text exceeds conservative character limit: {field}; adjust layout manually")
        if field in ("amount","amount1","amount2") and not ct.amount_string(value):raise ValueError("Invalid monetary display")
        node.text = value
    title = tree.getroot().find(f"{{{NS}}}title")
    if title is not None:
        title.text = values.get("title", template)
    return tree


def compare_text(tree, expected):
    actual = {k: n.text or "" for k, n in fields_of(tree).items()}
    return actual == expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", help="JSON: template and fields")
    parser.add_argument("output", help="Output .svg file (must not exist)")
    args = parser.parse_args()
    try:
        request = ct.load(args.request)
        tree = render(request["template"], request["fields"])
        output = Path(args.output)
        if output.suffix.lower() != ".svg":
            raise ValueError("Output must be .svg")
        with output.open("xb") as handle:
            tree.write(handle, encoding="utf-8", xml_declaration=True)
        if not compare_text(ET.parse(output), request["fields"]):
            raise ValueError("Output text mismatch")
        print(json.dumps({"status":"rendered", "text_fields":"pass", "visual_review":"not_verified",
                          "output":str(output)}, ensure_ascii=False))
        return 0
    except (ValueError, OSError, KeyError, TypeError, ET.ParseError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
