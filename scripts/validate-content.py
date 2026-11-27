#!/usr/bin/env python3
"""Optional validation of structured design data, not of rendered artwork."""
import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_json(path):
    def reject_constant(value):
        raise ValueError(f"Non-finite number: {value}")
    with Path(path).open(encoding="utf-8") as file:
        return json.load(file, parse_constant=reject_constant)


def validate(data):
    try:
        from jsonschema import Draft202012Validator
    except ImportError as exc:
        raise ValueError("Optional script requires jsonschema. Install it only if desired.") from exc
    schema = load_json(ROOT / "schemas" / "design-request.schema.json")
    Draft202012Validator.check_schema(schema)
    errors = [
        f"{'/'.join(map(str, e.absolute_path))}: {e.message}"
        for e in Draft202012Validator(schema).iter_errors(data)
    ]
    if errors:
        return errors
    content = data["content"]
    if "advancing_count" in content:
        if "participant_count" not in content:
            errors.append("participant_count required to verify advancing_count")
        elif content["advancing_count"] > content["participant_count"]:
            errors.append("advancing_count exceeds participant_count")
    for index, award in enumerate(content.get("awards", [])):
        if "breakdown" in award and sum(part["amount"] for part in award["breakdown"]) != award["amount"]:
            errors.append(f"awards[{index}]: breakdown sum differs from amount")
    canvas = data["canvas"]
    if ("width" in canvas) != ("height" in canvas):
        errors.append("Canvas width and height must be supplied together")
    elif "width" in canvas:
        a, b = map(int, canvas["aspect_ratio"].split(":"))
        w, h = int(canvas["width"]), int(canvas["height"])
        # Accept at most one pixel of rounding on either axis.
        if abs(Fraction(w) - Fraction(h * a, b)) > 1 and abs(Fraction(h) - Fraction(w * b, a)) > 1:
            errors.append("Canvas dimensions do not match aspect_ratio")
    edit = data.get("edit", {})
    groups = {k: set(edit.get(k, [])) for k in ("locked", "editable", "dependent")}
    for left, right in (("locked", "editable"), ("locked", "dependent"), ("editable", "dependent")):
        overlap = groups[left] & groups[right]
        if overlap:
            errors.append(f"{left}/{right} overlap: {', '.join(sorted(overlap))}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", help="Design request in JSON")
    args = parser.parse_args()
    try:
        errors = validate(load_json(args.request))
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps({"status": "fail" if errors else "pass", "errors": errors,
                      "note": "Structured data only; source accuracy and rendered image require separate review."},
                     ensure_ascii=False, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
