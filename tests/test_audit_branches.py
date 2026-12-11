import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import audit_branches as audit  # noqa: E402

SHA = "a" * 40


def repo(full="styayur/demo", private=False, archived=False, default="main", autodelete=True):
    return {"full_name": full, "name": full.split("/")[1], "private": private,
            "archived": archived, "default_branch": default,
            "delete_branch_on_merge": autodelete}


def err(msg="nope", category="API"):
    return audit.api_error(msg, category)


def test_stale_flag_thresholds():
    th = audit.DEFAULT_THRESHOLDS
    assert audit.stale_flag(0.5, th) == "OK"
    assert audit.stale_flag(3, th) == "LINK_NOTICE"
    assert audit.stale_flag(9, th) == "OBSERVE"
    assert audit.stale_flag(20, th) == "JUSTIFY"
    assert audit.stale_flag(45, th) == "MANDATORY_REVIEW"
    assert audit.stale_flag(None, th) == "UNKNOWN"


@pytest.mark.parametrize("kwargs,expected", [
    ({"archived": True}, ("HISTORICAL_ARCHIVED", "KEEP_FROZEN")),
    ({"open_pr": {"number": 1}}, ("OPEN_PR", "KEEP_TEMPORARY")),
    ({"pages_source": True}, ("DEPLOYMENT", "KEEP_DEPLOYMENT")),
    ({"env_match": ["staging:release/*"]}, ("DEPLOYMENT", "KEEP_DEPLOYMENT")),
    ({"workflow_hits": [".github/workflows/ci.yml"]}, ("WORKFLOW_REFERENCED", "REVIEW")),
    ({"compare": {"status": "behind"}}, ("MERGED_RESIDUAL", "DELETE_CANDIDATE_AFTER_APPROVAL")),
    ({"compare": {"status": "identical"}}, ("MERGED_RESIDUAL", "DELETE_CANDIDATE_AFTER_APPROVAL")),
    ({"compare": {"status": "ahead"}}, ("UNLINKED", "REVIEW")),
    ({"compare": {"status": "diverged"}}, ("UNLINKED", "REVIEW")),
    ({"compare": err()}, ("BLOCKED", "NOT_VERIFIED")),
])
def test_classify_branch(kwargs, expected):
    base = {"branch": "x", "compare": {"status": "ahead"}, "open_pr": None,
            "pages_source": False, "env_match": [], "workflow_hits": [],
            "exception": None, "archived": False}
    base.update(kwargs)
    klass, decision, _ = audit.classify_branch(**base)
    assert (klass, decision) == expected


def test_exception_overrides_classification():
    exception = {"reason": "Draft PR #28", "end_condition": "merged or closed"}
    klass, decision, reason = audit.classify_branch(
        "x", {"status": "ahead"}, None, False, [], [], exception, False)
    assert (klass, decision) == ("KEEP_EXCEPTION", "KEEP_EXCEPTION")
    assert reason == "Draft PR #28"


def test_fn_match_supports_github_patterns():
    assert audit.fn_match("release/*", "release/v1", "main")
    assert audit.fn_match("~ALL", "anything", "main")
    assert audit.fn_match("~DEFAULT_BRANCH", "main", "main")
    assert not audit.fn_match("release/*", "main", "main")


def test_find_exception_exact_match_only():
    policy = {"exceptions": [{"repository": "styayur/demo", "branch": "keep",
                              "reason": "r", "end_condition": "e"}]}
    assert audit.find_exception(policy, "styayur/demo", "keep")["reason"] == "r"
    assert audit.find_exception(policy, "styayur/demo", "other") is None
    assert audit.find_exception(policy, "styayur/other", "keep") is None


def test_load_policy_defaults_and_validation(tmp_path):
    policy = audit.load_policy(tmp_path / "missing.json")
    assert policy["thresholds_days"] == audit.DEFAULT_THRESHOLDS
    path = tmp_path / "p.json"
    path.write_text(json.dumps({"thresholds_days": {"observe": 3, "bogus": 1, "justify": -2},
                                "exceptions": [{"repository": "a/b", "branch": "x"},
                                               {"repository": "a/c"}]}), encoding="utf-8")
    policy = audit.load_policy(path)
    assert policy["thresholds_days"]["observe"] == 3
    assert policy["thresholds_days"]["justify"] == audit.DEFAULT_THRESHOLDS["justify"]
    assert "bogus" not in policy["thresholds_days"]
    assert policy["exceptions"] == [{"repository": "a/b", "branch": "x"}]


def test_list_branches_rejects_bad_sha(monkeypatch):
    monkeypatch.setattr(audit, "gh_json", lambda args, paginate=False: [
        {"name": "main", "commit": {"sha": "short"}, "protected": False}])
    result = audit.list_branches("styayur/demo")
    assert audit.is_error(result)


def test_workflow_references_maps_branches(monkeypatch):
    import base64
    content = base64.b64encode(b"on:\n  push:\n    branches: [main, old/branch]\n").decode()
    monkeypatch.setattr(audit, "gh_json", lambda args, paginate=False: (
        {"truncated": False, "tree": [
            {"path": ".github/workflows/ci.yml", "type": "blob"},
            {"path": "src/main.ts", "type": "blob"}]}
        if args[0].startswith("repos/styayur/demo/git/trees")
        else {"content": content}))
    hits, errors = audit.workflow_references("styayur/demo", "main", SHA, ["old/branch", "new"])
    assert hits == {"old/branch": [".github/workflows/ci.yml"]}
    assert errors == []


def test_workflow_references_flags_truncated(monkeypatch):
    monkeypatch.setattr(audit, "gh_json", lambda args, paginate=False: {"truncated": True, "tree": []})
    hits, errors = audit.workflow_references("styayur/demo", "main", SHA, ["x"])
    assert hits == {}
    assert errors and errors[0]["_category"] == "INCOMPLETE_RESPONSE"


def test_write_reports_separates_private(tmp_path):
    public = {"repository": "styayur/pub", "private": False, "archived": False,
              "delete_branch_on_merge": False, "branches": [
                  {"branch": "old", "classification": "MERGED_RESIDUAL",
                   "last_commit_age_days": 40, "review_flag": "MANDATORY_REVIEW",
                   "reason": "content already in main"}],
              "classification_counts": {"MERGED_RESIDUAL": 1}, "errors": {}}
    private = {"repository": "styayur/sec", "private": True, "archived": False,
               "delete_branch_on_merge": True, "branches": [],
               "classification_counts": {}, "errors": {}}
    meta = {"generated_at": audit._now(), "scope": "PUBLIC_AND_PRIVATE"}
    paths = audit.write_reports(tmp_path, [public, private], meta)
    payload = json.loads(paths["public"].read_text())
    assert [row["repository"] for row in payload["repositories"]] == ["styayur/pub"]
    private_payload = json.loads(paths["private"].read_text())
    assert private_payload["meta"]["scope"] == "PRIVATE_DO_NOT_PUBLISH"
    summary = paths["summary"].read_text()
    assert "styayur/pub" in summary and "styayur/sec" not in summary
    assert "delete_branch_on_merge disabled: 1" in summary
