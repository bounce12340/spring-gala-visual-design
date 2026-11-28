#!/usr/bin/env python3
"""Optional QA report evaluator. Computes policy outcome; does not inspect images."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import contracts as ct
import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

WEIGHTS = {
    "information_accuracy": 30, "readability": 20,
    "style_compliance": 15, "layout_clarity": 15,
    "series_consistency": 10, "editing_precision": 10,
}
ROOT = Path(__file__).resolve().parent.parent


def load_json(path):
    return ct.load(path)

def validate_schema(data, name):
    try:
        from jsonschema import Draft202012Validator
    except ImportError as exc:
        raise ValueError("Optional script requires jsonschema. Install it only if desired.") from exc
    schema = load_json(ROOT / "schemas" / name)
    Draft202012Validator.check_schema(schema)
    errors = list(Draft202012Validator(schema).iter_errors(data))
    if errors:
        raise ValueError("; ".join(f"{'/'.join(map(str, e.absolute_path))}: {e.message}" for e in errors))


MINIMUM={"information_accuracy":100,"readability":90,"style_compliance":85,"layout_clarity":85,"series_consistency":90,"editing_precision":100}
def evaluate(report):
    validate_schema(report, "qa-report.schema.json")
    if report["skill_version"]!=ct.VERSION or not ct.nonblank(report["artifact_id"]):
        raise ValueError("Wrong skill version or blank artifact ID")
    failed = []
    unknown = []
    total = Fraction(0)
    weight = 0
    applicability = {
        "series_consistency": report["series_task"],
        "editing_precision": report["edit_task"],
    }
    for key, w in WEIGHTS.items():
        entry = report["scores"][key]
        if not entry["evidence"].strip():
            raise ValueError(f"Missing score evidence: {key}")
        applies = applicability.get(key, True)
        if not applies:
            if entry["status"] != "not_applicable":
                raise ValueError(f"Expected not_applicable: {key}")
            continue
        if entry["status"] == "not_applicable":
            raise ValueError(f"Applicable score cannot be excluded: {key}")
        weight += w
        if entry["status"] == "not_verified":
            unknown.append(f"score:{key}")
        else:
            total += Fraction(str(entry["score"])) * w
            if entry["score"]<MINIMUM[key]:failed.append("dimension_below_minimum:"+key)

    for section in ("gates", "verification"):
        for key, entry in report[section].items():
            if not entry["evidence"].strip():
                raise ValueError(f"Missing evidence: {section}.{key}")
            applies = not (section == "verification" and (
                (key == "locked_elements" and not report["edit_task"]) or
                (key == "series_consistency" and not report["series_task"])
            ))
            if not applies:
                if entry["status"] != "not_applicable":
                    raise ValueError(f"Expected not_applicable: {section}.{key}")
                continue
            if entry["status"] == "not_applicable":
                raise ValueError(f"Required check cannot be excluded: {section}.{key}")
            if entry["status"] == "fail":
                failed.append(f"{section}:{key}")
            elif entry["status"] == "not_verified":
                unknown.append(f"{section}:{key}")

    if not report["visual_inspected"]:
        unknown.append("visual_inspection")
    ids = [d["id"] for d in report["defects"]]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate defect IDs")
    open_defects = {severity: 0 for severity in ("critical", "major", "minor")}
    for defect in report["defects"]:
        if not all(ct.nonblank(defect[k]) for k in ("id","location","expected","actual","evidence","fix")):
            raise ValueError("Blank defect evidence or details")
        if defect["status"]=="resolved" and defect["severity"] in ("critical","major"):
            if not ct.nonblank(defect.get("resolution_evidence")):
                failed.append("unverified_resolution:"+defect["id"])
        if defect["status"] == "open":
            open_defects[defect["severity"]] += 1
            if defect["severity"] in ("critical", "major"):
                failed.append(f"defect:{defect['id']}")

    score_unknown = any(item.startswith("score:") for item in unknown)
    score = None if score_unknown else total / weight
    if score is not None and score < 90:
        failed.append("score_below_90")
    grade = None
    if score is not None:
        grade = next((g for threshold, g in [(95, "S"), (90, "A"), (80, "B"), (70, "C")] if score >= threshold), "D")
    status = "fail" if failed else "not_verified" if unknown else "pass"
    return {
        "artifact_id": report["artifact_id"],
        "weighted_score": None if score is None else round(float(score), 2),
        "grade": grade,
        "open_defects": open_defects,
        "policy_status": status,
        "delivery_status": "fail" if status=="fail" or report["user_approval"]=="rejected" else "not_verified",
        "evidence_status": "not_verified",
        "failed": failed,
        "not_verified": unknown,
        "user_approval": report["user_approval"],
        "note": "Policy computation from supplied report only; not independent visual verification.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", help="QA report in JSON")
    args = parser.parse_args()
    try:
        result = evaluate(load_json(args.report))
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["policy_status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
