import base64
import json
from pathlib import Path
import runpy
import subprocess
import sys
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import audit_portfolio as audit


HEAD = "a" * 40
OLD_HEAD = "b" * 40
WORKFLOW_PATH = ".github/workflows/security.yml"


def analysis(**changes):
    value = {
        "id": 10, "commit_sha": HEAD, "ref": "refs/heads/main",
        "created_at": "2026-12-03T01:00:00Z", "error": "",
        "tool": {"name": "CodeQL"}, "category": "/language:python",
        "analysis_key": f"{WORKFLOW_PATH}:security", "environment": '{"language":"python"}',
    }
    value.update(changes)
    return value


def workflow_run(**changes):
    value = {
        "id": 20, "workflow_id": 30, "head_sha": HEAD, "head_branch": "main",
        "status": "completed", "conclusion": "success", "event": "push",
        "path": WORKFLOW_PATH, "run_attempt": 1, "run_started_at": "2026-12-03T00:30:00Z",
        "created_at": "2026-12-03T00:30:00Z",
    }
    value.update(changes)
    return value


def evidence():
    return {
        "branch": {"commit": {"sha": HEAD}},
        "codeql_analyses": [
            analysis(),
            analysis(id=11, category="/language:actions", environment='{"language":"actions"}'),
        ],
        "codeql_default_setup": {"state": "configured", "languages": ["python", "actions"]},
        "workflows": {"workflows": [
            {"id": 30, "name": "Security", "path": WORKFLOW_PATH, "state": "active"},
        ]},
        "codeql_runs": {"workflow_runs": [workflow_run()]},
        "actions_permissions": {"enabled": True},
        "repository_languages": {"Python": 100},
        "workflow_sources": {WORKFLOW_PATH: {"uses_codeql": True, "sha": OLD_HEAD}},
    }


def repository(**changes):
    value = {
        "id": 1, "name": "example", "full_name": "styayur/example",
        "private": False, "visibility": "public", "default_branch": "main", "archived": False,
    }
    value.update(changes)
    return value


def mock_response(monkeypatch, stdout, stderr="", returncode=0):
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(stdout=stdout, stderr=stderr, returncode=returncode)

    monkeypatch.setattr(audit.subprocess, "run", run)
    return calls


def mock_api(monkeypatch, repositories=None, overrides=None):
    calls = []
    overrides = overrides or {}
    data = evidence()

    def run(command, **kwargs):
        assert command[:2] == ["gh", "api"]
        route = urlsplit(command[2])
        path = route.path
        calls.append((path, parse_qs(route.query)))
        if path in overrides:
            value = overrides[path]
        elif path == "users/styayur/repos":
            value = repositories if repositories is not None else [repository()]
        elif path == "graphql":
            value = {"data": {"repository": {"nameWithOwner": "styayur/example"}}}
        elif "/branches/" in path:
            value = {} if path.endswith("/protection") else data["branch"]
        elif path.endswith("/actions/workflows"):
            value = {"total_count": 1, **data["workflows"]}
        elif path.endswith("/actions/runs"):
            value = {"total_count": 1, **data["codeql_runs"]}
        elif path.endswith("/actions/permissions"):
            value = data["actions_permissions"]
        elif path.endswith("/languages"):
            value = data["repository_languages"]
        elif path.endswith("/community/profile"):
            value = {"health_percentage": 80, "files": {}}
        elif path.endswith("/code-scanning/default-setup"):
            value = data["codeql_default_setup"]
        elif path.endswith("/code-scanning/analyses"):
            value = data["codeql_analyses"]
        elif "/code-scanning/analyses/" in path:
            value = sarif_document("codeql/python-queries")
        elif path.endswith("/contents/" + WORKFLOW_PATH):
            value = {
                "sha": OLD_HEAD, "encoding": "base64",
                "content": base64.b64encode(
                    b"jobs:\n  security:\n    steps:\n      - uses: github/codeql-action/analyze@abc\n"
                ).decode(),
            }
        elif "/contents/" in path:
            value = {"sha": OLD_HEAD, "size": 10, "type": "file"}
        else:
            value = []
        if audit.is_error(value):
            return SimpleNamespace(
                returncode=value["_status"] or 1,
                stdout=json.dumps({"message": value["_error"], "status": value["_http_status"]}),
                stderr=f"gh: {value['_error']}",
            )
        return SimpleNamespace(returncode=0, stdout=json.dumps(value), stderr="")

    monkeypatch.setattr(audit.subprocess, "run", run)
    return calls


def sarif_document(*packages, **changes):
    value = {
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {"name": "CodeQL"}, "extensions": [{"name": name} for name in packages]},
            "versionControlProvenance": [{
                "repositoryUri": "https://github.com/styayur/example",
                "revisionId": HEAD, "branch": "refs/heads/main",
            }],
        }],
    }
    value.update(changes)
    return value


def test_import_has_no_network_filesystem_or_output_side_effects(monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        pytest.fail("Import performed work")

    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(Path, "mkdir", forbidden)
    monkeypatch.setattr(Path, "write_text", forbidden)
    runpy.run_path(str(ROOT / "scripts/audit_portfolio.py"), run_name="imported_audit")
    assert capsys.readouterr().out == ""


def test_concatenated_paginated_arrays_are_flattened(monkeypatch):
    calls = mock_response(monkeypatch, '[{"id":1}]\n[{"id":2},{"id":3}]\n[]\n')
    assert audit.gh_json(["repos"], paginate=True) == [{"id": 1}, {"id": 2}, {"id": 3}]
    assert calls == [["gh", "api", "repos", "--paginate"]]


@pytest.mark.parametrize("collection", ["workflows", "workflow_runs"])
def test_paginated_object_collections_are_merged(monkeypatch, collection):
    pages = [
        {"total_count": 2, collection: [{"id": 1}]},
        {"total_count": 2, collection: [{"id": 2}]},
    ]
    mock_response(monkeypatch, "\n".join(json.dumps(page) for page in pages))
    result = audit.gh_json(["repos"], paginate=True, collection=collection)
    assert result == {"total_count": 2, collection: [{"id": 1}, {"id": 2}]}


@pytest.mark.parametrize("body", ["", "null", "{}", '{"_raw":"[]"}', "[null]", "[]\ninvalid"])
def test_empty_or_malformed_responses_are_errors(monkeypatch, body):
    mock_response(monkeypatch, body)
    result = audit.count_or_error(audit.gh_json(["repos"], paginate=True))
    assert result["status"] == "ERROR"
    assert result["error_category"] == "INVALID_RESPONSE"
    assert "count" not in result


def test_later_page_failure_discards_partial_success(monkeypatch):
    mock_response(monkeypatch, '[{"id":1}]\n', "gh: API rate limit exceeded (HTTP 403)", 1)
    result = audit.count_or_error(audit.gh_json(["repos"], paginate=True))
    assert result["error_category"] == "RATE_LIMIT"
    assert result["http_status"] == 403
    assert "count" not in result


def test_truncated_actions_results_are_not_complete(monkeypatch):
    mock_response(monkeypatch, '{"total_count":1001,"workflow_runs":[{"id":1}]}')
    result = audit.gh_json(["runs"], paginate=True, collection="workflow_runs")
    assert result["_category"] == "INCOMPLETE_RESPONSE"


@pytest.mark.parametrize(("status", "message", "category"), [
    (401, "Bad credentials", "AUTHENTICATION"),
    (403, "Resource not accessible by integration", "PERMISSION"),
    (403, "You have exceeded a secondary rate limit", "RATE_LIMIT"),
    (404, "Not Found", "NOT_FOUND"),
    (403, "Code scanning is not enabled for this repository", "DISABLED"),
    (503, "Service unavailable", "SERVICE"),
    (422, "Validation Failed", "API"),
])
def test_api_error_categories_preserve_status(monkeypatch, status, message, category):
    mock_response(monkeypatch, json.dumps({"message": message, "status": str(status)}), "", 1)
    result = audit.gh_json(["repos"])
    assert result["_category"] == category
    assert result["_http_status"] == status
    assert result["_status"] == 1


@pytest.mark.parametrize("error", [subprocess.TimeoutExpired("gh", 60), FileNotFoundError("gh missing")])
def test_transport_errors_are_evidence(monkeypatch, error):
    def run(*args, **kwargs):
        raise error

    monkeypatch.setattr(audit.subprocess, "run", run)
    result = audit.gh_json(["repos"])
    assert result["_category"] in {"TIMEOUT", "TRANSPORT"}


@pytest.mark.parametrize("data", [
    {"data": {"repository": None}, "errors": [{"type": "FORBIDDEN", "message": "Forbidden"}]},
    {"data": None},
    {"data": {"repository": None}},
])
def test_graphql_errors_and_null_data_are_not_success(monkeypatch, data):
    mock_response(monkeypatch, json.dumps(data))
    assert audit.is_error(audit.gh_graphql("query", {"owner": "styayur"}))


@pytest.mark.parametrize("value", [None, {}, {"_raw": "[]"}, [None]])
def test_unknown_counts_never_become_zero(value):
    assert audit.count_or_error(value)["status"] == "ERROR"
    assert "count" not in audit.count_or_error(value)
    assert audit.count_or_error([]) == {"status": "OK", "count": 0}


def test_coverage_success_is_bound_to_default_branch_and_sha():
    result = audit.codeql_coverage(HEAD, "main", evidence())
    assert result["status"] == "SUCCESS"
    assert result["commit_sha"] == HEAD
    assert result["ref"] == "refs/heads/main"
    assert [row["id"] for row in result["analyses"]] == [10, 11]


@pytest.mark.parametrize("changes", [
    {"commit_sha": OLD_HEAD}, {"ref": "refs/pull/1/merge"}, {"ref": "refs/heads/other"},
    {"tool": {"name": "Other scanner"}},
])
def test_unrelated_analyses_do_not_cover_current_commit(changes):
    data = evidence()
    data["codeql_analyses"] = [analysis(**changes)]
    assert audit.codeql_coverage(HEAD, "main", data)["status"] == "MISSING"


def test_zero_alerts_and_successful_workflow_do_not_replace_an_analysis():
    data = evidence()
    data["codeql_analyses"] = []
    assert audit.codeql_coverage(HEAD, "main", data)["status"] == "MISSING"


def test_latest_analysis_per_category_preserves_failure_and_recovery():
    data = evidence()
    data["codeql_analyses"] += [analysis(id=11, created_at="2026-12-03T02:00:00Z", error="build failed")]
    assert audit.codeql_coverage(HEAD, "main", data)["status"] == "FAILED"
    data["codeql_analyses"] += [analysis(id=12, created_at="2026-12-03T03:00:00Z")]
    assert audit.codeql_coverage(HEAD, "main", data)["status"] == "SUCCESS"


@pytest.mark.parametrize("conclusion", ["failure", "cancelled", "timed_out", "action_required", "startup_failure"])
def test_current_workflow_failure_survives_existing_analysis(conclusion):
    data = evidence()
    data["codeql_runs"]["workflow_runs"] += [
        workflow_run(id=21, conclusion=conclusion, run_started_at="2026-12-03T02:00:00Z"),
    ]
    assert audit.codeql_coverage(HEAD, "main", data)["status"] == "FAILED"


@pytest.mark.parametrize("status", ["queued", "in_progress", "waiting", "pending", "requested"])
def test_current_pending_run_survives_existing_analysis(status):
    data = evidence()
    data["codeql_runs"]["workflow_runs"] = [workflow_run(status=status, conclusion=None)]
    assert audit.codeql_coverage(HEAD, "main", data)["status"] == "PENDING"


def test_new_queued_run_without_start_time_supersedes_old_success():
    data = evidence()
    data["codeql_runs"]["workflow_runs"].append(workflow_run(
        id=21, status="queued", conclusion=None, run_started_at=None,
        created_at="2026-12-03T02:00:00Z",
    ))
    result = audit.codeql_coverage(HEAD, "main", data)
    assert result["status"] == "PENDING"
    assert result["workflow_runs"][0]["id"] == 21


@pytest.mark.parametrize("conclusion", ["skipped", "neutral"])
def test_skipped_or_neutral_run_is_not_success(conclusion):
    data = evidence()
    data["codeql_runs"]["workflow_runs"] = [workflow_run(conclusion=conclusion)]
    assert audit.codeql_coverage(HEAD, "main", data)["status"] == "MISSING"


def test_successful_rerun_requires_fresh_analysis():
    data = evidence()
    data["codeql_runs"]["workflow_runs"] = [
        workflow_run(run_attempt=2, run_started_at="2026-12-03T02:00:00Z"),
    ]
    result = audit.codeql_coverage(HEAD, "main", data)
    assert result["status"] == "MISSING"
    assert result["reason"] == "LATEST_RUN_ANALYSIS_MISSING"


@pytest.mark.parametrize("changes", [
    {"head_sha": OLD_HEAD}, {"head_branch": "other"}, {"event": "pull_request"},
])
def test_unrelated_run_failures_do_not_change_coverage(changes):
    data = evidence()
    data["codeql_runs"]["workflow_runs"] += [
        workflow_run(id=21, conclusion="failure", run_started_at="2026-12-03T02:00:00Z", **changes),
    ]
    assert audit.codeql_coverage(HEAD, "main", data)["status"] == "SUCCESS"


def test_default_setup_language_coverage_requires_every_configured_language():
    data = evidence()
    data["codeql_default_setup"]["languages"] += ["javascript-typescript"]
    result = audit.codeql_coverage(HEAD, "main", data)
    assert result["status"] == "MISSING"
    assert result["missing_languages"] == ["javascript-typescript"]
    data["codeql_analyses"] += [analysis(
        id=12, category="/language:javascript", environment='{"language":"javascript"}',
    )]
    assert audit.codeql_coverage(HEAD, "main", data)["status"] == "SUCCESS"


@pytest.mark.parametrize(("category", "status"), [
    ("PERMISSION", "PERMISSION"), ("AUTHENTICATION", "PERMISSION"),
    ("RATE_LIMIT", "ERROR"), ("NOT_FOUND", "ERROR"), ("TIMEOUT", "ERROR"),
    ("DISABLED", "DISABLED"),
])
def test_unavailable_analyses_have_explicit_classification(category, status):
    data = evidence()
    data["codeql_analyses"] = audit.api_error("Unavailable", category)
    result = audit.codeql_coverage(HEAD, "main", data)
    assert result["status"] == status
    assert result["errors"]["codeql_analyses"]["_category"] == category
    assert result["current_analysis_count"] is None
    assert result["successful_analysis_count"] is None
    assert result["language_coverage"]["status"] == "UNKNOWN"


def test_generic_404_never_proves_disabled_or_not_applicable():
    data = evidence()
    data["codeql_default_setup"] = audit.api_error("Not Found", "NOT_FOUND", 1, 404)
    assert audit.codeql_coverage(HEAD, "main", data)["status"] == "ERROR"


def test_no_sha_cannot_pass_and_preserves_permission_classification():
    data = evidence()
    data["branch"] = audit.api_error("Forbidden", "PERMISSION")
    assert audit.codeql_coverage(None, "main", data)["status"] == "PERMISSION"


def test_advanced_setup_succeeds_with_default_setup_unconfigured():
    data = evidence()
    data["codeql_default_setup"] = {"state": "not-configured"}
    assert audit.codeql_coverage(HEAD, "main", data)["status"] == "SUCCESS"


def test_explicit_disabled_and_no_applicable_languages_are_distinct():
    data = evidence()
    data["workflows"]["workflows"] = []
    data["codeql_runs"]["workflow_runs"] = []
    data["workflow_sources"] = {}
    data["codeql_analyses"] = []
    data["codeql_default_setup"] = {"state": "not-configured"}
    assert audit.codeql_coverage(HEAD, "main", data)["status"] == "DISABLED"
    data["repository_languages"] = {"Markdown": 100}
    assert audit.codeql_coverage(HEAD, "main", data)["status"] == "NOT_APPLICABLE"


def test_disabled_actions_are_explicit():
    data = evidence()
    data["actions_permissions"]["enabled"] = False
    assert audit.codeql_coverage(HEAD, "main", data)["status"] == "DISABLED"


def test_malformed_analysis_is_an_error():
    data = evidence()
    del data["codeql_analyses"][0]["error"]
    assert audit.codeql_coverage(HEAD, "main", data)["status"] == "ERROR"


def test_workflow_source_identifies_failed_first_scan_with_custom_workflow_name():
    data = evidence()
    data["codeql_analyses"] = []
    data["codeql_runs"]["workflow_runs"][0]["conclusion"] = "failure"
    assert audit.codeql_coverage(HEAD, "main", data)["status"] == "FAILED"


def test_private_excluded_and_foreign_repositories_are_never_queried_or_written(monkeypatch, tmp_path):
    repositories = [
        repository(), repository(id=2, name="site", full_name="styayur/site"),
        repository(id=3, name="private", full_name="styayur/private", private=True, visibility="private"),
        repository(id=4, name="other", full_name="someone/other"),
    ]
    calls = mock_api(monkeypatch, repositories=repositories)
    assert audit.main(["--output-dir", str(tmp_path)]) == 0
    inventory = json.loads((tmp_path / "portfolio-inventory.json").read_text(encoding="utf-8"))
    raw = json.loads((tmp_path / "raw-github.json").read_text(encoding="utf-8"))
    assert inventory["meta"]["repo_count"] == 1
    assert set(raw) == {"styayur/example"}
    assert all("styayur/private" not in path and "styayur/site" not in path for path, query in calls)
    assert inventory["repositories"][0]["codeql_coverage"]["status"] == "SUCCESS"
    assert (tmp_path / "audit-summary.md").exists()


def test_inventory_preserves_legacy_fields_and_binds_file_and_scan_requests(monkeypatch):
    calls = mock_api(monkeypatch)
    inventory, raw = audit.collect_inventory()
    item = inventory["repositories"][0]
    baseline = json.loads((ROOT / "evidence/baseline/portfolio-inventory.json").read_text(encoding="utf-8"))
    assert set(baseline["repositories"][0]) <= set(item)
    assert item["dependabot_alerts"] == {"status": "OK", "count": 0}
    assert item["api_status"]["codeql_analyses"] == {"status": "OK"}
    for path, query in calls:
        if "/contents/" in path:
            assert query["ref"] == [HEAD]
        if path.endswith("/code-scanning/analyses"):
            assert query["ref"] == ["refs/heads/main"]
        if path.endswith("/actions/runs"):
            assert query["head_sha"] == [HEAD]
    assert raw["styayur/example"]["workflow_sources"][WORKFLOW_PATH]["uses_codeql"] is True


def test_enumeration_failure_writes_failed_evidence_and_returns_nonzero(monkeypatch, tmp_path):
    mock_response(monkeypatch, "", "gh: Bad credentials (HTTP 401)", 1)
    assert audit.main(["--output-dir", str(tmp_path)]) == 1
    inventory = json.loads((tmp_path / "portfolio-inventory.json").read_text(encoding="utf-8"))
    assert inventory["meta"]["status"] == "FAILED"
    assert inventory["meta"]["enumeration"]["status"] == "ERROR"
    assert "count" not in inventory["meta"]["enumeration"]
    assert inventory["repositories"] == []


def test_endpoint_errors_preserve_legacy_shapes_and_mark_collection_partial(monkeypatch, tmp_path):
    error = audit.api_error("Resource not accessible by integration", "PERMISSION", 1, 403)
    mock_api(monkeypatch, overrides={
        "repos/styayur/example/dependabot/alerts": error,
        "repos/styayur/example/actions/workflows": error,
        "repos/styayur/example/contents/SECURITY.md": error,
    })
    assert audit.main(["--output-dir", str(tmp_path)]) == 1
    inventory = json.loads((tmp_path / "portfolio-inventory.json").read_text(encoding="utf-8"))
    item = inventory["repositories"][0]
    assert inventory["meta"]["status"] == "PARTIAL"
    assert inventory["meta"]["error_counts"] == {"PERMISSION": 3}
    assert item["dependabot_alerts"]["status"] == "ERROR"
    assert "count" not in item["dependabot_alerts"]
    assert item["workflows"] == []
    assert item["api_status"]["workflows"]["status"] == "ERROR"
    assert item["files"]["SECURITY.md"]["status"] == "unknown"


def test_document_absence_is_distinct_from_api_failure(monkeypatch):
    mock_api(monkeypatch, overrides={
        "repos/styayur/example/contents/SECURITY.md": audit.api_error("Not Found", "NOT_FOUND", 1, 404),
    })
    inventory, raw = audit.collect_inventory()
    assert inventory["meta"]["status"] == "COMPLETE"
    assert inventory["repositories"][0]["files"]["SECURITY.md"] == {"status": "absent"}
    assert raw["styayur/example"]["files"]["SECURITY.md"]["_http_status"] == 404


def test_branch_names_are_url_encoded(monkeypatch):
    calls = mock_api(monkeypatch)
    audit.audit_repository(repository(default_branch="release/stable"))
    assert any(path.endswith("/branches/release%2Fstable") for path, query in calls)


def test_scheduled_audit_only_uploads_fresh_read_only_evidence():
    path = ROOT / ".github/workflows/portfolio-audit.yml"
    text = path.read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)
    assert workflow["permissions"] == {"contents": "read"}
    assert workflow["concurrency"] == {"group": "portfolio-audit", "cancel-in-progress": False}
    job = workflow["jobs"]["audit"]
    prepare = job["steps"][0]["run"]
    assert "AUDIT_OUTPUT_DIR=$RUNNER_TEMP/portfolio-audit-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT" in prepare
    assert '>> "$GITHUB_ENV"' in prepare
    artifact = next(step for step in job["steps"] if "actions/upload-artifact@" in step.get("uses", ""))
    assert artifact["with"]["path"] == "${{ env.AUDIT_OUTPUT_DIR }}/publish/"
    assert artifact["with"]["if-no-files-found"] == "error"
    assert "evidence/baseline" not in text
    for prohibited in ("git commit", "git push", "gh issue", "gh workflow run", "workflow_dispatch --", "write-all"):
        assert prohibited not in text


def test_detected_supported_languages_cannot_be_hidden_by_default_setup():
    data = evidence()
    data["repository_languages"]["Rust"] = 50
    result = audit.codeql_coverage(HEAD, "main", data)
    assert result["status"] == "MISSING"
    assert result["reason"] == "PARTIAL_LANGUAGE_COVERAGE"
    assert result["language_coverage"]["status"] == "PARTIAL"
    assert result["language_coverage"]["analyzed"] == ["actions", "python"]
    assert result["missing_languages"] == ["rust"]


def test_python_only_analysis_of_repository_with_workflows_is_partial():
    data = evidence()
    data["codeql_default_setup"]["languages"] = ["python"]
    data["codeql_analyses"] = [analysis()]
    result = audit.codeql_coverage(HEAD, "main", data)
    assert result["language_coverage"]["status"] == "PARTIAL"
    assert result["missing_languages"] == ["actions"]
    assert result["status"] == "MISSING"


def test_unidentified_analysis_language_cannot_prove_full_coverage():
    data = evidence()
    data["codeql_analyses"] = [analysis(environment="{}", category="custom")]
    result = audit.codeql_coverage(HEAD, "main", data)
    assert result["language_coverage"]["status"] == "UNKNOWN"
    assert result["language_coverage"]["unidentified_analysis_ids"] == [10]
    assert result["status"] == "MISSING"


def test_legacy_governance_category_exposes_python_only_partial_coverage():
    data = evidence()
    data["codeql_default_setup"] = {"state": "not-configured", "languages": ["actions", "python"]}
    data["codeql_analyses"] = [analysis(environment="{}", category="governance-python")]
    result = audit.codeql_coverage(HEAD, "main", data)
    assert result["current_analysis_count"] == result["successful_analysis_count"] == 1
    assert result["status"] == "MISSING"
    assert result["language_coverage"] == {
        "status": "PARTIAL", "detected": ["actions", "python"], "configured": [],
        "analyzed": ["python"], "missing": ["actions"], "unidentified_analysis_ids": [],
    }


@pytest.mark.parametrize("environment", ['{"language":[]}', '{"language":{}}', "null", "[]", "invalid"])
def test_unknown_analysis_language_shape_never_crashes(environment):
    assert audit.analysis_language(analysis(environment=environment, category="custom")) is None


def test_another_workflow_cannot_supply_missing_analysis_for_successful_run():
    data = evidence()
    other_path = ".github/workflows/other-codeql.yml"
    data["workflows"]["workflows"].append({
        "id": 31, "name": "Other CodeQL", "path": other_path, "state": "active",
    })
    data["codeql_runs"]["workflow_runs"].append(workflow_run(
        id=21, workflow_id=31, path=other_path,
    ))
    result = audit.codeql_coverage(HEAD, "main", data)
    assert result["status"] == "MISSING"
    assert result["reason"] == "LATEST_RUN_ANALYSIS_MISSING"


def test_equal_categories_in_independent_workflows_preserve_failure():
    data = evidence()
    data["codeql_analyses"].append(analysis(
        id=12, error="failed", analysis_key=".github/workflows/other.yml:security",
        created_at="2026-12-03T00:45:00Z",
    ))
    assert audit.codeql_coverage(HEAD, "main", data)["status"] == "FAILED"


@pytest.mark.parametrize(("path", "value"), [
    ("actions/workflows", {"total_count": 1, "workflows": [{"id": 1, "path": None, "state": "active"}]}),
    ("actions/runs", {"total_count": 1, "workflow_runs": [{"id": 1, "status": "completed"}]}),
    ("actions/permissions", {"enabled": "false"}),
    ("code-scanning/default-setup", {"state": "configured", "languages": [{}]}),
    ("code-scanning/analyses", [analysis(analysis_key=None)]),
    ("code-scanning/analyses", [analysis(category=[])]),
    ("code-scanning/analyses", [analysis(tool={})]),
    ("languages", {"Python": "100"}),
    ("labels", [{"name": None}]),
    ("releases", [{"assets": None}]),
])
def test_malformed_endpoint_records_are_evidence_errors(monkeypatch, path, value):
    mock_api(monkeypatch, overrides={"repos/styayur/example/" + path: value})
    inventory, raw = audit.collect_inventory()
    assert inventory["meta"]["status"] == "PARTIAL"
    assert inventory["meta"]["error_counts"]["INVALID_RESPONSE"] >= 1
    assert raw


@pytest.mark.parametrize("key", [
    "branch", "codeql_analyses", "codeql_default_setup", "workflows",
    "codeql_runs", "actions_permissions", "repository_languages",
])
def test_each_coverage_endpoint_permission_error_is_preserved(key):
    data = evidence()
    data[key] = audit.api_error("Forbidden", "PERMISSION", 1, 403)
    result = audit.codeql_coverage(HEAD, "main", data)
    assert result["status"] == "PERMISSION"
    assert result["errors"][key]["_http_status"] == 403


def test_no_supported_languages_with_disabled_scanning_is_not_applicable():
    data = evidence()
    data.update(
        repository_languages={}, workflows={"workflows": []}, workflow_sources={},
        codeql_runs={"workflow_runs": []}, codeql_default_setup={"state": "not-configured"},
        codeql_analyses=audit.api_error("Code scanning is not enabled", "DISABLED", 1, 403),
    )
    result = audit.codeql_coverage(HEAD, "main", data)
    assert result["status"] == "NOT_APPLICABLE"
    assert result["language_coverage"]["status"] == "NOT_APPLICABLE"


@pytest.mark.parametrize("body", [
    "[]", '{"total_count":true,"workflows":[]}', '{"total_count":-1,"workflows":[]}',
    '{"total_count":0,"workflows":[{"id":1}]}',
    '{"total_count":1,"workflows":[{"id":1}]}\n{"total_count":2,"workflows":[]}',
])
def test_inconsistent_paginated_collection_cannot_pass(monkeypatch, body):
    mock_response(monkeypatch, body)
    result = audit.gh_json(["repos"], paginate=True, collection="workflows")
    assert audit.is_error(result)


def test_written_summary_distinguishes_current_analysis_from_partial_languages(monkeypatch, tmp_path):
    mock_api(monkeypatch, overrides={
        "repos/styayur/example/code-scanning/analyses": [
            analysis(environment="{}", category="governance-python"),
        ],
    })
    assert audit.main(["--output-dir", str(tmp_path)]) == 0
    inventory = json.loads((tmp_path / "portfolio-inventory.json").read_text(encoding="utf-8"))
    assert inventory["meta"]["repositories_with_current_analysis"] == 1
    assert inventory["meta"]["language_coverage_counts"] == {"PARTIAL": 1}
    summary = (tmp_path / "audit-summary.md").read_text(encoding="utf-8")
    assert "| MISSING | 1 | PARTIAL | python | actions | PARTIAL_LANGUAGE_COVERAGE |" in summary


def test_duplicate_collection_pages_are_incomplete(monkeypatch):
    page = '{"total_count":2,"workflow_runs":[{"id":1}]}'
    mock_response(monkeypatch, page + "\n" + page)
    assert audit.gh_json(["runs"], paginate=True, collection="workflow_runs")["_category"] == "INCOMPLETE_RESPONSE"


def test_secret_alert_evidence_retains_counts_and_omits_credential_values(monkeypatch, tmp_path):
    secret = "credential-value-that-must-stay-private"
    mock_api(monkeypatch, overrides={
        "repos/styayur/example/secret-scanning/alerts": [
            {"number": 1, "state": "open", "secret": secret, "nested": {"value": secret}, "secret_type": "example"},
        ],
    })
    assert audit.main(["--output-dir", str(tmp_path)]) == 0
    for path in tmp_path.iterdir():
        assert secret not in path.read_text(encoding="utf-8")
    inventory = json.loads((tmp_path / "portfolio-inventory.json").read_text(encoding="utf-8"))
    assert inventory["repositories"][0]["secret_scanning_alerts"] == {"status": "OK", "count": 1}


@pytest.mark.parametrize("source", [
    {"sha": OLD_HEAD, "encoding": "base64", "content": "!!!"},
    {"sha": OLD_HEAD, "encoding": "none", "content": ""},
    {"sha": OLD_HEAD, "encoding": "base64", "content": None},
])
def test_unreadable_workflow_contents_fail_closed(monkeypatch, source):
    mock_api(monkeypatch, overrides={"repos/styayur/example/contents/" + WORKFLOW_PATH: source})
    inventory, raw = audit.collect_inventory()
    assert inventory["meta"]["status"] == "PARTIAL"
    assert inventory["repositories"][0]["codeql_coverage"]["status"] == "ERROR"
    assert raw["styayur/example"]["workflow_sources"][WORKFLOW_PATH]["_category"] == "INVALID_RESPONSE"


def test_unknown_analysis_count_is_not_reported_as_zero(monkeypatch, tmp_path):
    mock_api(monkeypatch, overrides={
        "repos/styayur/example/code-scanning/analyses": audit.api_error("Forbidden", "PERMISSION", 1, 403),
    })
    assert audit.main(["--output-dir", str(tmp_path)]) == 1
    inventory = json.loads((tmp_path / "portfolio-inventory.json").read_text(encoding="utf-8"))
    assert inventory["meta"]["repositories_with_unknown_analysis_count"] == 1
    assert inventory["repositories"][0]["codeql_coverage"]["current_analysis_count"] is None
    assert "| PERMISSION | unknown | UNKNOWN |" in (tmp_path / "audit-summary.md").read_text(encoding="utf-8")


def test_self_governance_preserves_required_name_and_gates_all_languages():
    workflow = yaml.safe_load((ROOT / ".github/workflows/self-governance.yml").read_text(encoding="utf-8"))
    codeql = workflow["jobs"]["codeql"]
    assert codeql["strategy"]["matrix"]["language"] == ["python", "actions", "javascript-typescript"]
    assert codeql["strategy"]["fail-fast"] is False
    init = next(step for step in codeql["steps"] if "codeql-action/init@" in step.get("uses", ""))
    assert init["with"]["languages"] == "${{ matrix.language }}"
    assert codeql["permissions"] == {"contents": "read", "actions": "read", "security-events": "write"}
    required = workflow["jobs"]["security"]
    assert required["name"] == "security CodeQL"
    assert required["needs"] == "codeql"
    assert required["if"] == "always()"
    assert required["steps"][0]["env"]["CODEQL_RESULT"] == "${{ needs.codeql.result }}"
    assert required["steps"][0]["run"] == 'test "$CODEQL_RESULT" = success'


def test_archived_coverage_retains_evidence_and_is_not_applicable():
    data = evidence()
    data["codeql_analyses"] = audit.api_error("Code scanning is disabled", "DISABLED", 1, 403)
    data["codeql_runs"]["workflow_runs"] = [workflow_run(conclusion="failure")]
    result = audit.codeql_coverage(HEAD, "main", data, archived=True)
    assert result["status"] == "NOT_APPLICABLE"
    assert result["reason"] == "REPOSITORY_ARCHIVED"
    assert result["current_analysis_count"] is None
    assert result["language_coverage"]["status"] == "NOT_APPLICABLE"
    assert result["workflow_runs"][0]["conclusion"] == "failure"
    assert result["errors"]["codeql_analyses"]["_category"] == "DISABLED"


def test_archived_expected_unavailable_is_retained_without_partial_collection(monkeypatch, tmp_path):
    disabled = audit.api_error("Code scanning is not enabled", "DISABLED", 1, 403)
    unavailable = audit.api_error(
        "Dependabot alerts are not available for archived repositories.", "NOT_APPLICABLE", 1, 403,
    )
    calls = mock_api(monkeypatch, repositories=[repository(archived=True)], overrides={
        "repos/styayur/example/dependabot/alerts": unavailable,
        "repos/styayur/example/code-scanning/default-setup": disabled,
        "repos/styayur/example/code-scanning/alerts": disabled,
        "repos/styayur/example/code-scanning/analyses": disabled,
    })
    assert audit.main(["--output-dir", str(tmp_path)]) == 0
    inv = json.loads((tmp_path / "portfolio-inventory.json").read_text(encoding="utf-8"))
    assert inv["meta"]["status"] == "COMPLETE"
    assert inv["meta"]["errors"] == []
    assert len(inv["meta"]["expected_unavailable_endpoints"]) == 4
    item = inv["repositories"][0]
    assert item["codeql_coverage"]["status"] == "NOT_APPLICABLE"
    assert item["dependabot_alerts"]["status"] == "ERROR"
    assert "count" not in item["dependabot_alerts"]
    assert item["api_status"]["dependabot"]["expected_unavailable"] is True
    assert not any("/code-scanning/analyses/" in path for path, _ in calls)


@pytest.mark.parametrize(("message", "http_status", "category"), [
    ("Resource not accessible by integration", 403, "PERMISSION"),
    ("Bad credentials", 401, "AUTHENTICATION"),
    ("Rate limit exceeded", 403, "RATE_LIMIT"),
    ("Not Found", 404, "NOT_FOUND"),
    ("Code scanning is disabled", 503, "SERVICE"),
])
def test_archived_unexpected_endpoint_failures_stay_partial(monkeypatch, message, http_status, category):
    mock_api(monkeypatch, repositories=[repository(archived=True)], overrides={
        "repos/styayur/example/code-scanning/analyses": audit.api_error(message, category, 1, http_status),
    })
    inventory, _ = audit.collect_inventory()
    assert inventory["meta"]["status"] == "PARTIAL"
    assert inventory["meta"]["error_counts"] == {category: 1}
    assert inventory["meta"]["expected_unavailable_endpoints"] == []
    assert inventory["repositories"][0]["codeql_coverage"]["status"] == "NOT_APPLICABLE"


def test_active_disabled_scanning_is_not_an_expected_archival_exception(monkeypatch):
    mock_api(monkeypatch, overrides={
        "repos/styayur/example/code-scanning/analyses": audit.api_error(
            "Code scanning is disabled", "DISABLED", 1, 403,
        ),
    })
    inventory, _ = audit.collect_inventory()
    assert inventory["meta"]["status"] == "PARTIAL"
    assert inventory["meta"]["expected_unavailable_endpoints"] == []
    assert inventory["repositories"][0]["codeql_coverage"]["status"] == "DISABLED"


def test_removed_workflow_is_absent_only_with_complete_current_tree(monkeypatch):
    stale_path = ".github/workflows/removed-codeql.yml"
    missing = audit.api_error("Not Found", "NOT_FOUND", 1, 404)
    calls = mock_api(monkeypatch, overrides={
        "repos/styayur/example/actions/workflows": {"total_count": 2, "workflows": [
            {"id": 30, "path": WORKFLOW_PATH, "state": "active"},
            {"id": 31, "path": stale_path, "state": "active"},
        ]},
        "repos/styayur/example/contents/" + WORKFLOW_PATH: missing,
        "repos/styayur/example/contents/" + stale_path: missing,
        f"repos/styayur/example/git/trees/{HEAD}": {"tree": [], "truncated": False},
    })
    inventory, raw = audit.collect_inventory()
    assert inventory["meta"]["status"] == "COMPLETE"
    assert inventory["repositories"][0]["api_status"][stale_path]["status"] == "ABSENT"
    assert sum("/git/trees/" in path for path, _ in calls) == 1
    source = raw["styayur/example"]["workflow_sources"][stale_path]
    assert source["commit_sha"] == HEAD
    assert source["api_error"]["_http_status"] == 404


@pytest.mark.parametrize("tree", [
    {"tree": [], "truncated": True},
    {"tree": [{"path": WORKFLOW_PATH, "type": "blob"}], "truncated": False},
    {"tree": [{"path": None}], "truncated": False},
    audit.api_error("Forbidden", "PERMISSION", 1, 403),
])
def test_unproven_workflow_absence_preserves_error(monkeypatch, tree):
    mock_api(monkeypatch, overrides={
        "repos/styayur/example/contents/" + WORKFLOW_PATH: audit.api_error("Not Found", "NOT_FOUND", 1, 404),
        f"repos/styayur/example/git/trees/{HEAD}": tree,
    })
    inventory, _ = audit.collect_inventory()
    assert inventory["meta"]["status"] == "PARTIAL"
    assert inventory["repositories"][0]["api_status"][WORKFLOW_PATH]["status"] == "ERROR"
    assert inventory["repositories"][0]["codeql_coverage"]["status"] in {"ERROR", "PERMISSION"}


@pytest.mark.parametrize("category", ["agentic-actions", "/language:actions"])
def test_existing_sarif_proves_multiple_languages_in_one_analysis(monkeypatch, category):
    mock_api(monkeypatch, overrides={
        "repos/styayur/example/languages": {"TypeScript": 100},
        "repos/styayur/example/code-scanning/default-setup": {"state": "not-configured"},
        "repos/styayur/example/code-scanning/analyses": [analysis(category=category, environment="{}")],
        "repos/styayur/example/code-scanning/analyses/10": sarif_document(
            "codeql/actions-queries", "codeql/actions-all", "codeql/javascript-queries", "codeql/javascript-all",
        ),
    })
    inventory, raw = audit.collect_inventory()
    coverage = inventory["repositories"][0]["codeql_coverage"]
    assert inventory["meta"]["status"] == "COMPLETE"
    assert coverage["status"] == "SUCCESS"
    assert coverage["current_analysis_count"] == 1
    assert coverage["language_coverage"]["analyzed"] == ["actions", "javascript-typescript"]
    assert coverage["language_coverage"]["unidentified_analysis_ids"] == []
    record = coverage["language_evidence"][0]
    assert record["source"] == "sarif_query_packages"
    assert record["analysis_id"] == 10
    assert record["commit_sha"] == HEAD
    assert record["packages"] == ["codeql/actions-queries", "codeql/javascript-queries"]
    assert len(record["sha256"]) == 64
    assert raw["styayur/example"]["codeql_sarif"]["10"] == record
    assert "runs" not in record


def test_sarif_fetch_only_targets_latest_successful_current_analysis(monkeypatch):
    calls = mock_api(monkeypatch, overrides={
        "repos/styayur/example/code-scanning/analyses": [
            analysis(id=9, category="custom", environment="{}", created_at="2026-12-03T00:40:00Z"),
            analysis(id=10, category="custom", environment="{}"),
            analysis(id=11, category="custom", environment="{}", commit_sha=OLD_HEAD),
            analysis(id=12, category="other", environment="{}", error="failed"),
            analysis(id=13, category="custom", environment="{}", ref="refs/pull/1/merge"),
        ],
    })
    audit.collect_inventory()
    assert [path for path, _ in calls if "/code-scanning/analyses/" in path] == [
        "repos/styayur/example/code-scanning/analyses/10",
    ]


def test_complete_metadata_coverage_does_not_fetch_sarif(monkeypatch):
    calls = mock_api(monkeypatch)
    audit.collect_inventory()
    assert not any("/code-scanning/analyses/" in path for path, _ in calls)


def test_sarif_query_evidence_takes_precedence_over_an_incomplete_category(monkeypatch):
    mock_api(monkeypatch, overrides={
        "repos/styayur/example/code-scanning/analyses": [analysis()],
        "repos/styayur/example/code-scanning/analyses/10": sarif_document("codeql/actions-queries"),
    })
    inventory, _ = audit.collect_inventory()
    coverage = inventory["repositories"][0]["codeql_coverage"]
    assert coverage["status"] == "MISSING"
    assert coverage["missing_languages"] == ["python"]
    assert coverage["language_coverage"]["analyzed"] == ["actions"]


def test_sarif_libraries_and_workflow_languages_cannot_prove_coverage(monkeypatch):
    mock_api(monkeypatch, overrides={
        "repos/styayur/example/code-scanning/analyses": [analysis(category="custom", environment="{}")],
        "repos/styayur/example/code-scanning/analyses/10": sarif_document("codeql/python-all", "codeql/actions-all"),
        "repos/styayur/example/contents/" + WORKFLOW_PATH: {
            "sha": OLD_HEAD, "encoding": "base64",
            "content": base64.b64encode(b"""
jobs:
  security:
    steps:
      - uses: github/codeql-action/init@abc
        with:
          languages: python, actions
""").decode(),
        },
    })
    inventory, _ = audit.collect_inventory()
    coverage = inventory["repositories"][0]["codeql_coverage"]
    assert coverage["status"] == "MISSING"
    assert coverage["language_coverage"]["status"] == "UNKNOWN"
    assert coverage["language_coverage"]["analyzed"] == []


@pytest.mark.parametrize(("response", "category", "status"), [
    (audit.api_error("Forbidden", "PERMISSION", 1, 403), "PERMISSION", "PERMISSION"),
    (audit.api_error("Not Found", "NOT_FOUND", 1, 404), "NOT_FOUND", "ERROR"),
    ({}, "INVALID_RESPONSE", "ERROR"),
    (sarif_document(runs=[{"tool": {"driver": {"name": "Other"}}}]), "INVALID_RESPONSE", "ERROR"),
    (sarif_document(runs=[{"tool": {"driver": {"name": "CodeQL"}, "extensions": [None]}}]), "INVALID_RESPONSE", "ERROR"),
])
def test_sarif_failure_is_classified_and_never_infers_success(monkeypatch, response, category, status):
    mock_api(monkeypatch, overrides={
        "repos/styayur/example/code-scanning/analyses": [analysis(category="custom", environment="{}")],
        "repos/styayur/example/code-scanning/analyses/10": response,
    })
    inventory, _ = audit.collect_inventory()
    assert inventory["meta"]["status"] == "PARTIAL"
    assert inventory["meta"]["error_counts"] == {category: 1}
    coverage = inventory["repositories"][0]["codeql_coverage"]
    assert coverage["status"] == status
    assert coverage["current_analysis_count"] == 1
    assert coverage["language_coverage"]["status"] == "UNKNOWN"


def test_sarif_provenance_and_saved_evidence_must_match_current_analysis():
    document = sarif_document("codeql/python-queries", "codeql/actions-queries")
    document["runs"][0]["versionControlProvenance"][0]["revisionId"] = OLD_HEAD
    assert audit.sarif_language_evidence(document, analysis(), "styayur/example")["_category"] == "INVALID_RESPONSE"
    data = evidence()
    data["codeql_analyses"] = [analysis(category="custom", environment="{}")]
    data["codeql_sarif"] = {"10": {
        "analysis_id": 10, "commit_sha": OLD_HEAD, "ref": "refs/heads/main",
        "languages": ["actions", "python"],
    }}
    assert audit.codeql_coverage(HEAD, "main", data)["status"] == "ERROR"


@pytest.mark.parametrize("field", ["repositoryUri", "revisionId", "branch"])
def test_sarif_explicit_provenance_mismatch_is_rejected(field):
    document = sarif_document("codeql/actions-queries")
    document["runs"][0]["versionControlProvenance"][0][field] = "mismatched"
    result = audit.sarif_language_evidence(document, analysis(), "styayur/example")
    assert result["_category"] == "INVALID_RESPONSE"


def test_sarif_without_optional_provenance_remains_bound_to_analysis_endpoint():
    document = sarif_document("codeql/actions-queries")
    del document["runs"][0]["versionControlProvenance"]
    result = audit.sarif_language_evidence(document, analysis(), "styayur/example")
    assert result["commit_sha"] == HEAD
    assert result["ref"] == "refs/heads/main"
    assert result["endpoint"] == "repos/styayur/example/code-scanning/analyses/10"
    assert result["languages"] == ["actions"]


def test_audit_uses_only_installed_app_read_permissions():
    workflow = yaml.safe_load((ROOT / ".github/workflows/portfolio-audit.yml").read_text(encoding="utf-8"))
    steps = workflow["jobs"]["audit"]["steps"]
    app = next(step for step in steps if step.get("id") == "app")
    assert app["with"]["permission-metadata"] == "read"
    for name, value in app["with"].items():
        if name.startswith("permission-"):
            assert value == "read" or value.startswith("${{ steps.app-permissions.outputs.")
    collect = next(step for step in steps if "audit_portfolio.py" in step.get("run", ""))
    assert collect["env"]["GH_TOKEN"] == "${{ steps.app.outputs.token }}"
    assert "PORTFOLIO_PROJECT_TOKEN" not in json.dumps(workflow)
    assert "PORTFOLIO_PROJECT_TOKEN" in (ROOT / ".github/workflows/project-sync.yml").read_text(encoding="utf-8")


def test_valid_partial_evidence_passes_schema_validation_while_collection_fails(monkeypatch, tmp_path):
    mock_api(monkeypatch, overrides={
        "repos/styayur/example/code-scanning/analyses": audit.api_error("Forbidden", "PERMISSION", 1, 403),
    })
    assert audit.main(["--output-dir", str(tmp_path)]) == 1
    workflow = yaml.safe_load((ROOT / ".github/workflows/portfolio-audit.yml").read_text(encoding="utf-8"))
    validate = next(step for step in workflow["jobs"]["audit"]["steps"] if step.get("name") == "Validate evidence contract")
    assert "steps.collect.outcome != 'skipped'" in validate["if"]
    monkeypatch.setenv("AUDIT_OUTPUT_DIR", str(tmp_path))
    code = "\n".join(validate["run"].splitlines()[1:-1])
    exec(compile(code, "portfolio-audit-validation", "exec"), {})
    inventory_path = tmp_path / "portfolio-inventory.json"
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    inventory["meta"]["status"] = "COMPLETE"
    inventory_path.write_text(json.dumps(inventory), encoding="utf-8")
    with pytest.raises(AssertionError):
        exec(compile(code, "portfolio-audit-validation", "exec"), {})


def test_pr_follow_up_preserves_drafts_and_flags_stale_records():
    now = audit.datetime(2026, 12, 16, tzinfo=audit.timezone.utc)

    def pr(n, date, head=HEAD):
        return {"number": n, "head": {"sha": head}, "draft": True, "created_at": date}

    raw = {"a": {"pulls": [pr(1, "2026-12-02T00:00:00Z"), pr(2, "2026-12-15T00:00:00Z"),
                            pr(3, "2026-11-16T00:00:00Z"), pr(4, "2026-12-01T00:00:00Z", OLD_HEAD),
                            pr(5, "2026-12-02T00:00:00Z"), pr(6, "invalid")]},
           "b": {"pulls": {"_error": "forbidden"}}}
    note = dict(head=HEAD, reason="value", blocker="CI", resume="green", next="test", evidence="url")
    records = {"a#1": {**note, "resume": " "}, "a#3": note, "a#4": note, "a#5": note}
    rows = audit.pr_follow_up(raw, records, {"justify": 14, "mandatory_review": 30}, now)
    assert [r["flag"] for r in rows] == [
        "JUSTIFY", "UNTRACKED", "MANDATORY_REVIEW", "HEAD_CHANGED", "DOCUMENTED",
        "UNAVAILABLE", "UNAVAILABLE",
    ]
    assert rows[0]["draft"] and rows[0]["missing"] == ["resume"]
    assert rows[3]["record"] is None
    assert rows[4]["record"] == note


def test_retention_notes_are_public_and_bound_to_commits():
    notes = json.loads((ROOT / "policy/pr-retention.json").read_text(encoding="utf-8"))
    for key, note in notes.items():
        repo, number = key.split("#")
        assert repo.startswith("styayur/") and repo != audit.EXCLUDED_REPOSITORY and number.isdigit()
        assert audit.re.fullmatch("[0-9a-f]{40}", note["head"])
        assert note["evidence"].startswith(f"https://github.com/{repo}/")
        assert all(note[k].strip() for k in ("reason", "blocker", "resume", "next"))


def test_permission_diagnostics_preserve_errors_and_do_not_infer_grants():
    counts = {"protection": 39, "actions_permissions": 39, "secret_scanning": 39,
              "codeql_default_setup": 37, "codeql_analyses": 37, "code_scanning": 37, "dependabot": 37}
    errors = [{"endpoint": key, "error_category": "PERMISSION"} for key, n in counts.items() for _ in range(n)]
    errors.append({"endpoint": "protection", "error_category": "NOT_FOUND"})
    original = json.dumps(errors)
    app = {"authentication": "GITHUB_APP_INSTALLATION",
           "unavailable_read_permissions": ["administration", "discussions", "vulnerability_alerts"],
           "requested_permissions": {"security_events": "read"}}
    groups = audit.permission_diagnostics(errors, app)
    assert {key: value["count"] for key, value in groups.items()} == {
        "administration": 115, "security_events": 74, "secret_scanning_alerts": 39, "vulnerability_alerts": 37,
    }
    assert groups["administration"]["status"] == "UNAVAILABLE"
    assert groups["security_events"]["status"] == "REQUESTED_BUT_DENIED"
    assert groups["secret_scanning_alerts"]["status"] == "UNKNOWN"
    assert groups["administration"]["endpoints"]["codeql_default_setup"] == 37
    assert json.dumps(errors) == original
    assert audit.permission_diagnostics(errors, {})["administration"]["status"] == "UNKNOWN"
    assert audit.permission_diagnostics([], app) == {}
    unknown = audit.permission_diagnostics([{"endpoint": "new", "error_category": "PERMISSION"}], app)
    assert unknown["unmapped"]["status"] == "UNKNOWN"
