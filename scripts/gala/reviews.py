"""Actual observations bound to an artifact; no caller-controlled trust upgrade."""

import copy

from .model import canonical, digest, expected_observations, required_review_checks


def review_template(task, artifact):
    return {"schema_version": 1, "task_sha256": task["task_sha256"],
            "artifact_sha256": artifact["sha256"],
            "reviewer": {"name": "", "kind": "self"}, "decision": "pending",
            "observed_fields": {key: None for key in expected_observations(task)},
            "checks": {key: {"status": "not_checked", "evidence": ""}
                       for key in required_review_checks(task)}, "notes": ""}


def validate_review(task, artifact, report):
    expected_keys = {"schema_version", "task_sha256", "artifact_sha256", "reviewer", "decision",
                     "observed_fields", "checks", "notes"}
    if not isinstance(report, dict) or set(report) != expected_keys or type(report["schema_version"]) is not int or report["schema_version"] != 1:
        raise ValueError("Invalid review report; trusted digests are not review credentials")
    if report["task_sha256"] != task["task_sha256"] or report["artifact_sha256"] != artifact["sha256"]:
        raise ValueError("Stale review: task or artifact does not match")
    reviewer = report["reviewer"]
    if (not isinstance(reviewer, dict) or set(reviewer) != {"name", "kind"}
            or not isinstance(reviewer["name"], str) or not reviewer["name"].strip()
            or reviewer["kind"] not in {"self", "human", "agent"}):
        raise ValueError("Record a named self, human or agent reviewer")
    if not isinstance(report["notes"], str):
        raise ValueError("Review notes must be text")
    if report["decision"] not in {"accept", "reject"}:
        raise ValueError("A completed review decision is required")
    expected = expected_observations(task)
    if not isinstance(report["observed_fields"], dict) or set(report["observed_fields"]) != set(expected):
        raise ValueError("Review must cover every required content field")
    checks = report["checks"]
    if not isinstance(checks, dict) or set(checks) != set(required_review_checks(task)):
        raise ValueError("Missing or unexpected review checks")
    for name, check in checks.items():
        if (not isinstance(check, dict) or set(check) != {"status", "evidence"}
                or check["status"] not in {"pass", "fail", "not_checked"}
                or not isinstance(check["evidence"], str)):
            raise ValueError("Invalid review check: " + name)
        if check["status"] != "not_checked" and not check["evidence"].strip():
            raise ValueError("Record an observation for review check: " + name)
    if report["decision"] == "accept":
        mismatches = [key for key, value in expected.items()
                      if canonical(report["observed_fields"][key]) != canonical(value)]
        if mismatches:
            raise ValueError("Observed content differs from the target: " + ", ".join(mismatches))
        if any(check["status"] != "pass" for check in checks.values()):
            raise ValueError("Acceptance requires every applicable observation to pass")
    elif not report["notes"].strip() and not any(c["status"] == "fail" for c in checks.values()):
        raise ValueError("Record a reason for rejecting the candidate")
    return {"report": copy.deepcopy(report), "review_sha256": digest(report),
            "provenance": "operator_recorded", "reviewer_identity": "not_authenticated",
            "independence": "not_verified", "user_approval": "not_recorded",
            "limitation": "Correspondence is checked; the truth of observations is not authenticated."}
