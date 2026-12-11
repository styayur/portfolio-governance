import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import audit_assets as assets  # noqa: E402

SHA = "a" * 40
SHA2 = "b" * 40


def repo(full="styayur/demo", private=False, archived=False, default="main"):
    return {"full_name": full, "name": full.split("/")[1], "private": private,
            "archived": archived, "default_branch": default}


def branch(name, sha=SHA, protected=False):
    return {"name": name, "commit": {"sha": sha}, "protected": protected}


def tree_entry(path, sha, size, kind="blob"):
    return {"path": path, "mode": "100644", "type": kind, "sha": sha, "size": size}


def test_enumerate_filters_private_by_default(monkeypatch):
    monkeypatch.setattr(assets, "gh_json", lambda args, paginate=False: [
        repo("styayur/pub"), repo("styayur/sec", private=True)])
    listing = assets.enumerate_repositories("styayur", include_private=False)
    assert [r["full_name"] for r in listing] == ["styayur/pub"]
    listing = assets.enumerate_repositories("styayur", include_private=True)
    assert len(listing) == 2


def test_enumerate_propagates_error(monkeypatch):
    err = assets.api_error("nope", "AUTHENTICATION")
    monkeypatch.setattr(assets, "gh_json", lambda args, paginate=False: err)
    assert assets.is_error(assets.enumerate_repositories("styayur", False))


def test_list_branches_rejects_bad_sha(monkeypatch):
    monkeypatch.setattr(assets, "gh_json", lambda args, paginate=False: [
        {"name": "main", "commit": {"sha": "short"}, "protected": False}])
    result = assets.list_branches("styayur/demo")
    assert assets.is_error(result)
    assert result["_category"] == "INVALID_RESPONSE"


def test_analyze_tree_detects_duplicates_and_large_files():
    entries = [
        tree_entry("a.txt", SHA, 10),
        tree_entry("copy/a.txt", SHA, 10),
        tree_entry("big.bin", SHA2, assets.LARGE_FILE_BYTES + 1),
        tree_entry("docs/readme.md", SHA, 0),
        {"path": "src", "mode": "040000", "type": "tree", "sha": "c" * 40, "size": 0},
    ]
    result = assets.analyze_tree(entries)
    assert result["file_count"] == 4
    assert result["total_bytes"] == 20 + assets.LARGE_FILE_BYTES + 1
    assert result["duplicate_groups"] == [{"sha": SHA, "size": None, "paths": ["a.txt", "copy/a.txt"]}]
    assert result["large_files"][0]["path"] == "big.bin"


def test_default_tree_flags_truncated(monkeypatch):
    monkeypatch.setattr(assets, "gh_json", lambda args, paginate=False: {
        "truncated": True, "tree": [tree_entry("a", SHA, 1)]})
    result = assets.default_tree("styayur/demo", SHA)
    assert assets.is_error(result)
    assert result["_category"] == "INCOMPLETE_RESPONSE"


@pytest.mark.parametrize("compare,has_pr,expected", [
    ({"status": "behind"}, False, ("MERGED_ANCESTOR", "DELETE_CANDIDATE")),
    ({"status": "identical"}, False, ("SUPERSEDED", "DELETE_CANDIDATE")),
    ({"status": "ahead"}, False, ("UNIQUE_FEATURE", "KEEP")),
    ({"status": "diverged"}, True, ("ACTIVE_PR", "KEEP")),
    ({"_error": "x"}, False, ("BLOCKED", "BLOCKED")),
])
def test_classify_from_compare(compare, has_pr, expected):
    assert assets.classify_from_compare(compare, has_pr) == expected


def test_recoverability_states(tmp_path):
    assert assets.check_recoverability("demo", "", "")["status"] == "NOT_VERIFIED"
    missing = assets.check_recoverability("demo", str(tmp_path), str(tmp_path))
    assert missing["status"] == "MISSING"
    (tmp_path / "demo.git").mkdir()
    (tmp_path / "demo.bundle").write_bytes(b"bundle")
    ok = assets.check_recoverability("demo", str(tmp_path), str(tmp_path))
    assert ok["status"] == "VERIFIED"


def fake_gh(responses):
    def _gh(args, paginate=False):
        for key, value in responses.items():
            if key in args[0]:
                return value
        raise AssertionError(f"unexpected gh call: {args}")
    return _gh


def test_audit_repository_end_to_end(monkeypatch, tmp_path):
    monkeypatch.setattr(assets, "gh_json", fake_gh({
        "branches": [branch("main"), branch("feature", SHA2)],
        "pulls?state=open": [],
        "compare": {"status": "ahead", "ahead_by": 2, "behind_by": 0, "total_commits": 2,
                    "merge_base_commit": {"sha": SHA}},
        "git/trees": {"truncated": False, "tree": [
            tree_entry("a.txt", SHA, 5), tree_entry("a-copy.txt", SHA, 5)]},
    }))
    record = assets.audit_repository(repo(), False, "", "", [10])
    assert record["default_branch_sha"] == SHA
    assert record["branch_count"] == 2
    assert record["classification_counts"] == {"UNIQUE_FEATURE": 1}
    assert record["tree"]["duplicate_groups"]
    assert record["recoverability"]["status"] == "NOT_VERIFIED"
    assert record["integrity"]["read_failures"] == []


def test_audit_repository_records_read_failures(monkeypatch):
    err = assets.api_error("boom", "PERMISSION", http_status=403)
    calls = {}

    def _gh(args, paginate=False):
        if "branches" in args[0]:
            return [branch("main"), branch("feature", SHA2)]
        if "pulls" in args[0]:
            calls["pulls"] = err
            return err
        if "compare" in args[0]:
            return {"status": "ahead", "ahead_by": 1, "behind_by": 0, "total_commits": 1}
        if "git/trees" in args[0]:
            return err
        raise AssertionError(args)
    monkeypatch.setattr(assets, "gh_json", _gh)
    record = assets.audit_repository(repo(), False, "", "", [10])
    assert "open_pulls" in record["errors"]
    assert "tree" in record["errors"]
    assert record["integrity"]["tree_available"] is False


def test_compare_budget_marks_not_verified(monkeypatch):
    monkeypatch.setattr(assets, "gh_json", fake_gh({
        "branches": [branch("main"), branch("f1", SHA2), branch("f2", "c" * 40)],
        "pulls?state=open": [],
        "compare": {"status": "ahead", "ahead_by": 1, "behind_by": 0, "total_commits": 1},
        "git/trees": {"truncated": False, "tree": []},
    }))
    record = assets.audit_repository(repo(), False, "", "", [1])
    kinds = {b["branch"]: b["classification"] for b in record["branches"]}
    assert kinds["f1"] in ("UNIQUE_FEATURE", "ACTIVE_PR", "SUPERSEDED", "MERGED_ANCESTOR", "BLOCKED")
    assert kinds["f2"] == "NOT_CHECKED"
    assert record["integrity"]["compare_budget_exhausted"] is True


def test_write_reports_isolates_private(tmp_path):
    public = {"repository": "styayur/pub", "private": False, "branch_count": 1,
              "non_default_branch_count": 0, "tree": {"file_count": 1, "total_bytes": 1,
              "duplicate_groups": []}, "recoverability": {"status": "VERIFIED"}, "errors": {}}
    private = {"repository": "styayur/secret", "private": True, "branch_count": 1,
               "non_default_branch_count": 0, "tree": {"file_count": 1, "total_bytes": 1,
               "duplicate_groups": []}, "recoverability": {"status": "VERIFIED"}, "errors": {}}
    paths = assets.write_reports(tmp_path, [public, private], {"generated_at": "t", "scope": "PUBLIC_AND_PRIVATE"})
    public_text = Path(paths["public"]).read_text(encoding="utf-8")
    assert "styayur/pub" in public_text
    assert "styayur/secret" not in public_text
    assert paths["private"] is not None
    private_payload = json.loads(Path(paths["private"]).read_text(encoding="utf-8"))
    assert private_payload["meta"]["scope"] == "PRIVATE_DO_NOT_PUBLISH"
    assert private_payload["repositories"][0]["repository"] == "styayur/secret"
