import pytest

from scripts.governance_evidence import release_integrity, run_health, verify_manifest, write_manifest


def run(run_id, sha, conclusion):
    return {"id": run_id, "head_sha": sha, "conclusion": conclusion, "status": "completed",
            "url": f"https://github.com/example/{run_id}"}


def test_retry_requires_same_commit_and_keeps_failure():
    initial = run(1, "main", "cancelled")
    retry = run(2, "main", "success")
    record = run_health([retry, initial], sha="main")
    assert record["status"] == "PASS_AFTER_RETRY"
    assert record["previous_failures_at_same_sha"] == [initial]
    assert run_health([initial, run(2, "next", "success")], sha="next")["status"] == "PASS"
    assert run_health([initial], sha="unknown")["status"] == "NOT_TESTED"


def test_release_receipt_cannot_substitute_other_commit():
    digest = "a" * 64
    row = {
        "after_sha": "release",
        "main_runs": [{**run(1, "release", "success"), "name": "CI", "event": "push"}],
        "release": {
            "tag_commit": {"sha": "release"}, "draft": False, "published_at": "tomorrow",
            "html_url": "https://github.com/example/release", "native_workflow_runs": [run(2, "release", "success")],
            "assets": [{"name": "main.zip", "size": 3, "download_size": 3,
                        "download_sha256": digest, "digest": "sha256:" + digest}],
            "release_checksum_manifest_matches": {"main.zip": True},
        },
    }
    assert release_integrity(row)["status"] == "PASS"
    assert release_integrity(row)["digital_signature"] == "NOT_TESTED"
    row["release"]["native_workflow_runs"][0]["head_sha"] = "old"
    assert release_integrity(row)["status"] == "PARTIAL"


def test_manifest_detects_tampering_and_path_escape(tmp_path):
    (tmp_path / "RECEIPT.json").write_text("{}")
    write_manifest(tmp_path, ["RECEIPT.json"])
    assert "RECEIPT.json" in verify_manifest(tmp_path)
    (tmp_path / "RECEIPT.json").write_text("tampered")
    with pytest.raises(ValueError, match="mismatch"):
        verify_manifest(tmp_path)
    with pytest.raises(ValueError, match="filenames"):
        write_manifest(tmp_path, ["../RECEIPT.json"])


def test_archived_and_documentation_admission_do_not_require_build_jobs():
    from scripts.governance_evidence import admission_status

    archive = admission_status({"identity": {"archived": True}}, {"profile": "archived"}, {"active": False}, {})
    assert archive["status"] == "PASS"
    assert "native_ci" not in archive["checks"]
    docs = admission_status(
        {"identity": {"archived": False}, "head": {"data": {"sha": "a"}},
         "settings": {"data": {"default_branch": "main"}},
         "workflow_permissions": {"data": {"default_workflow_permissions": "read"}}},
        {"profile": "documentation", "defaultBranch": "main"},
        {"active": True, "native_ci": False}, {"security_policy": True},
    )
    assert docs["status"] == "PASS"
    assert "native_ci" not in docs["checks"]
