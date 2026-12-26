from datetime import datetime, timezone
from pathlib import Path
import json
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import automation_health as health
import project_sync as sync
import special_sources


def test_outcomes_and_stale_schedule():
    workflow = dict(id=1, name="CI", path="ci.yml", state="active")
    run = dict(workflow_id=1, event="schedule", created_at="2026-01-01T00:00:00Z",
               head_sha="old", conclusion="success")
    now = datetime(2026, 1, 20, tzinfo=timezone.utc)
    row = health.classify(workflow, [run], "new", dict(push=True, scheduled=True, schedule=[dict(cron="0 0 * * *")]), now)
    assert row["signals"] == ["schedule_overdue", "head_push_not_observed"]
    for outcome in ("cancelled", "skipped", "queued"):
        row = health.classify(workflow, [dict(run, conclusion=outcome)], "old", {}, now)
        assert row["status"] == "NO_EVIDENCE"
    assert health.classify(workflow, [], None, {}, now, True)["status"] == "NOT_APPLICABLE"


def test_project_cursor(monkeypatch):
    def page(query, variables):
        cursor = variables["cursor"]
        info = dict(hasNextPage=not cursor, endCursor="next")
        return dict(node=dict(id=sync.PROJECT_ID, fields=dict(pageInfo=dict(hasNextPage=False)),
                              items=dict(totalCount=2, nodes=[{"id": cursor or "first"}], pageInfo=info)))
    monkeypatch.setattr(sync, "gql", page)
    assert sync.project_snapshot()["items"]["nodes"] == [{"id": "first"}, {"id": "next"}]


def test_project_write_identity(monkeypatch):
    monkeypatch.setattr(sync, "gql", lambda *a: dict(
        updateProjectV2ItemFieldValue=dict(projectV2Item=dict(id="other"))))
    with pytest.raises(RuntimeError):
        sync.update_field("item", {"id": "field"}, text="test")


def test_no_false_sync_success(monkeypatch, tmp_path):
    monkeypatch.setattr(sync, "OUT", tmp_path / "result.json")
    monkeypatch.setattr(sync, "gh_json", lambda *a, **kw: [
        dict(full_name="styayur/example", visibility="public", private=False, archived=False)])
    monkeypatch.setattr(sync, "project_snapshot", lambda: {
        "items": {"nodes": []}, "fields": {"nodes": []}})
    monkeypatch.setattr(sync, "search_open", lambda: [
        dict(html_url="subject", repository_url="https://api.github.com/repos/styayur/example")])
    with pytest.raises(RuntimeError):
        sync.main()
    assert json.loads(sync.OUT.read_text())["missing_count"] == 1


def test_legacy_tarball_without_import_map_is_rejected():
    path = "file:vendor/example.tgz"
    files = {"package.json": json.dumps(dict(dependencies={"jielliuq": path})),
             "package-lock.json": json.dumps(dict(packages={
                 "node_modules/jielliuq": dict(resolved=path, integrity="wrong")})),
             "vendor/example.tgz": b"changed"}
    with pytest.raises(ValueError, match="Missing vendor import map"):
        special_sources.check("Skimmer-Scraper", files.__getitem__)


def test_deployment_marker(monkeypatch):
    class Connection:
        status = 200
        def request(self, method, path):
            assert method == "GET" and path == "/example/"

        def getresponse(self):
            return self

        def read(self, limit):
            return b'<meta name="git-commit" content="' + b'a' * 40 + b'">'

        def close(self):
            pass

    monkeypatch.setattr(health, "HTTPSConnection", lambda *a, **kw: Connection())
    assert health.pages_version("example", None) == "unverified"
    assert health.pages_version("example", "a" * 40) == "match"
    assert health.pages_version("example", "b" * 40) == "mismatch"


def test_directory_failure_not_hidden():
    w = dict(id=2, path="dynamic/dependabot/dependabot-updates", name="Dependabot", state="active")
    run = dict(workflow_id=2, event="dynamic", created_at="2026-01-01T00:00:00Z",
               name="cargo in /. - Update #1", conclusion="failure", html_url="failed")
    recent = dict(run, created_at="2026-01-02T00:00:00Z", name="npm in /. - Update #2", conclusion="success")
    row = health.classify(w, [recent, run], "sha", {}, datetime.now(timezone.utc))
    assert row["failed_updates"] == ["failed"]
    assert row["status"] == "DEGRADED"


def test_public_artifact_omits_alert_details():
    from audit_portfolio import public_artifact
    raw = {"example": {k: [{"description": "sensitive"}] for k in
                       ("secret_scanning", "dependabot", "code_scanning")}}
    result = public_artifact(raw)
    assert "sensitive" not in json.dumps(result)
    assert all(v["count"] == 1 for v in result["example"].values())
    assert raw["example"]["dependabot"][0]["description"] == "sensitive"


def snapshot(status=None):
    complete = {"hasNextPage": False}
    field = dict(name="Status", id="status", dataType="SINGLE_SELECT",
                 options=[dict(name="Backlog", id="backlog")])
    item = dict(id="item", content=dict(id="subject", __typename="Issue", state="OPEN",
                repository=dict(nameWithOwner="styayur/example", isPrivate=False, isArchived=False),
                labels=dict(pageInfo=complete, nodes=[])),
                fieldValues=dict(pageInfo=complete, nodes=[
                    dict(field=dict(name="Priority"), name="P1")]))
    if status:
        item["fieldValues"]["nodes"].append(dict(field=dict(name="Status"), name=status))
    return dict(fields=dict(nodes=[field]), items=dict(nodes=[item]))


def test_project_isolated_apply(monkeypatch, tmp_path):
    monkeypatch.setattr(sync.time, "sleep", lambda _: None)
    monkeypatch.delenv("GITHUB_EVENT_NAME", raising=False)
    public = {"styayur/example"}
    monkeypatch.setattr(sync, "OUT", tmp_path / "result.json")
    monkeypatch.setattr(sync, "authorized", lambda: False)
    with pytest.raises(RuntimeError):
        sync.execute(public, [], True)
    state = [None]
    monkeypatch.setattr(sync, "project_snapshot", lambda: snapshot(state[0]))
    def write(item, field, option):
        assert (item, field["name"], option) == ("item", "Status", "backlog")
        state[0] = "Backlog"
    monkeypatch.setattr(sync, "update_field", write)
    assert sync.execute(public, [])["fields"] == 1 and state == [None]
    monkeypatch.setattr(sync, "authorized", lambda: True)
    assert sync.execute(public, [], True)["read_back"] == 1
    assert sync.execute(public, [], True)["attempted"] == 0
    state[0] = "Manual review"
    assert sync.execute(public, [])["fields"] == 0
    state[0] = None
    monkeypatch.setattr(sync, "update_field", lambda *a, **kw: None)
    with pytest.raises(RuntimeError, match="Read-back"):
        sync.execute(public, [], True)
    result = json.loads(sync.OUT.read_text())
    assert result["confirmed"] == 1 and result["read_back"] == 0
    assert result["blocked"] == 1 and "subject" not in sync.OUT.read_text()
    monkeypatch.setattr(sync, "MAX_FIELDS", 0)
    with pytest.raises(RuntimeError, match="budget"):
        sync.execute(public, [], True)


def test_project_duplicate_and_truncation():
    sample = snapshot()
    sample["items"]["nodes"] *= 2
    with pytest.raises(RuntimeError):
        sync.view(sample, {"styayur/example"})
    sample = snapshot()
    sample["items"]["nodes"][0]["fieldValues"]["pageInfo"]["hasNextPage"] = True
    with pytest.raises(RuntimeError):
        sync.view(sample, {"styayur/example"})


def test_calendar_windows():
    from schedule_health import evaluate, slots
    now = datetime(2026, 12, 18, 12, 12, tzinfo=timezone.utc)
    for spec, expected in [
        ("0 4 * * *", "2026-12-19T04:00"), ("0 0 * * 1", "2026-12-21T00:00"),
        ("0 0 1 * *", "2027-01-01T00:00"), ("*/15 * * * *", "2026-12-18T12:15")
    ]:
        assert slots({"cron": spec}, now)[2].isoformat().startswith(expected)
    assert slots(dict(cron="0 9 * * *", timezone="Asia/Shanghai"), now)[2].hour == 1
    daily = dict(cron="0 4 * * *")
    run = dict(event="schedule", created_at="2026-12-18T05:00:00Z", conclusion="success")
    assert not evaluate([daily], [run], now)[0]
    assert evaluate([daily], [dict(run, event="workflow_dispatch")], now)[0]
    assert evaluate([daily, dict(cron="0 5 * * *")], [run], now)[0]
    assert evaluate([daily], [dict(run, conclusion=None)], now)[0]
    with pytest.raises(ValueError):
        slots(dict(cron="invalid"), now)


def test_expected_evidence():
    now = datetime.now(timezone.utc)
    w = dict(id=1, state="active", name="CI", path="ci.yml")
    assert health.problem(health.classify(w, [], "head", {"push": True}, now))
    assert not health.problem(health.classify(dict(w, name="Release"), [], "h", {}, now))
    assert health.classify(dict(w, state="disabled_manually"), [], "h",
                           {"intentional": True}, now)["expectation"] == "INTENTIONALLY_DISABLED"
    assert "UNKNOWN_SCHEDULE" in health.classify(w, [], "head", {"scheduled": True}, now)["signals"]
    assert health.control_status({}, {"_error": "denied"}) == "BLOCKED_PERMISSION"


def test_export_rejects_untrusted_nested_fields(tmp_path):
    from public_export import export
    secret = "synthetic-sensitive-marker"
    repo = dict(full_name="styayur/public", id=1, visibility="PUBLIC", private=False,
                default_branch=secret, secret_scanning_alerts=dict(status="ERROR", error=secret),
                nested={"credential": secret})
    data = dict(meta=dict(repo_count=1, status="PARTIAL", errors=[dict(error=secret)]), repositories=[repo])
    (tmp_path/"portfolio-inventory.json").write_text(json.dumps(data))
    for file in ("audit-summary.md", "raw-github.json", "collector.stderr", "pr-follow-up.json"):
        (tmp_path/file).write_text(secret)
    (tmp_path/"automation-health.json").write_text(json.dumps([
        dict(repository="styayur/public", id=2, status="DEGRADED", url=secret,
             controls="BLOCKED_PERMISSION", expectation=secret)]))
    assert export(tmp_path) == 0
    assert all(secret not in f.read_text() for f in (tmp_path/"publish").iterdir())
    assert not (tmp_path/"publish"/"raw-github.json").exists()
    repo["private"] = True
    (tmp_path/"portfolio-inventory.json").write_text(json.dumps(data))
    with pytest.raises(ValueError):
        export(tmp_path)


def test_project_delayed_add_readback(monkeypatch, tmp_path):
    public = {"styayur/example"}
    monkeypatch.setattr(sync, "OUT", tmp_path / "checkpoint.json")
    monkeypatch.setattr(sync, "authorized", lambda: True)
    monkeypatch.delenv("GITHUB_EVENT_NAME", raising=False)
    missing = snapshot()
    missing["items"]["nodes"] = []
    reads = iter([missing, missing, missing, snapshot("Backlog"), snapshot("Backlog")])
    monkeypatch.setattr(sync, "project_snapshot", lambda: next(reads))
    mutations, delays = [], []
    monkeypatch.setattr(sync.time, "sleep", delays.append)

    def service(query, variables):
        if query.startswith("mutation"):
            mutations.append(variables)
            return {"addProjectV2ItemById": {"item": {"id": "item"}}}
        return {"node": {"id": "subject", "state": "OPEN", "repository": {
            "nameWithOwner": "styayur/example", "isPrivate": False, "isArchived": False}}}
    monkeypatch.setattr(sync, "gql", service)
    issues = [dict(node_id="subject", repository_url="https://api.github.com/repos/styayur/example")]
    assert sync.execute(public, issues, True)["read_back"] == 1
    assert sync.execute(public, issues)["items"] == 0
    assert len(mutations) == 1 and delays == [2]


def test_project_readback_limits(monkeypatch):
    delays = []
    monkeypatch.setattr(sync.time, "sleep", delays.append)
    monkeypatch.setattr(sync, "project_snapshot", lambda: snapshot("Manual"))
    with pytest.raises(RuntimeError, match="identity changed"):
        sync.confirm_write({"styayur/example"}, "subject", "other", None)
    with pytest.raises(RuntimeError, match="conflict"):
        sync.confirm_write({"styayur/example"}, "subject", "item", "Backlog")
    assert not delays
    with pytest.raises(RuntimeError, match="Read-back failed"):
        sync.confirm_write({"styayur/example"}, "absent", "item", None)
    assert delays == [2, 5]

def test_project_incomplete_readback_only(monkeypatch):
    delays = []
    monkeypatch.setattr(sync.time, "sleep", delays.append)
    pages = iter([sync.SnapshotLag("changing"), snapshot(), snapshot("Backlog"),
                  RuntimeError("permission denied")])

    def read():
        page = next(pages)
        if isinstance(page, Exception):
            raise page
        return page

    monkeypatch.setattr(sync, "project_snapshot", read)
    sync.confirm_write({"styayur/example"}, "subject", "item", "Backlog")
    with pytest.raises(RuntimeError, match="permission denied"):
        sync.confirm_write({"styayur/example"}, "subject", "item", "Backlog")
    assert delays == [2, 5]


def test_freeze_requires_positive_app_evidence():
    from public_export import denial_counts
    errors = [dict(endpoint=k, error_category="PERMISSION") for k in ("secret_scanning", "dependabot")]
    proof = dict(authentication="GITHUB_APP_INSTALLATION", registration_permissions=dict(metadata="read"),
                 granted_permissions=dict(metadata="read"), requested_permissions=dict(metadata="read"))
    assert denial_counts(errors, proof) == dict(denied=2, policy_frozen=1, unexpected_denials=1)
    assert denial_counts(errors, {})["unexpected_denials"] == 2
    proof["registration_permissions"]["secret_scanning_alerts"] = "read"
    assert denial_counts(errors, proof)["unexpected_denials"] == 2


def test_reviewed_project_batch_preserves_limits_and_detects_drift(monkeypatch, tmp_path):
    monkeypatch.setattr(sync, "OUT", tmp_path / "checkpoint.json")
    changes = {f"key{i:02}": ("add", None, None) for i in range(sync.MAX_ITEMS + 1)}
    monkeypatch.setattr(sync, "plan", lambda *_: ({}, changes, 0))
    monkeypatch.setattr(sync, "authorized", lambda: True)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    with pytest.raises(RuntimeError, match="budget"):
        sync.execute(set(), [], True)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    first = sync.execute(set(), [])
    assert first["status"] == "BATCH_COMPLETE" and first["deferred"] == 1
    assert first["items"] == len(first["plan"]) == sync.MAX_ITEMS and first["attempted"] == 0
    changes = dict(reversed(list(changes.items())))
    assert sync.execute(set(), [])["digest"] == first["digest"]
    monkeypatch.setenv("APPROVED_PLAN", first["digest"])
    del changes["key00"]
    with pytest.raises(RuntimeError, match="Reviewed plan changed"):
        sync.execute(set(), [], True)
    assert json.loads(sync.OUT.read_text())["attempted"] == 0

def test_pinned_archive_imports_and_digest():
    import base64
    import hashlib
    pins, imports, files = {}, {}, {}
    for i, alias in enumerate(("jielliuq", "jielliuq-aperture", "jielliuq-continuity", "v2w-stream")):
        pkg = "v2w-stream" if alias == "v2w-stream" else "jielliuq"
        version = f"1.0.{i}"
        path = f"vendor/{pkg}-{version}.tgz"
        files[path] = alias.encode()
        pins[alias] = dict(archive=path, version=version, name=pkg,
                           repository="github:styayur/" + ("V2Wpro" if i == 3 else "Jielliuq"),
                           license="MIT" if i == 3 else "AGPL-3.0-only",
                           integrity="sha512-" + base64.b64encode(hashlib.sha512(files[path]).digest()).decode())
        imports["#" + alias] = {"types": f"./vendor/{alias}/runtime/index.d.ts",
                                 "import": f"./vendor/{alias}/runtime/index.js"}
    files["package-lock.json"] = json.dumps({"packages": {}})
    files["package.json"] = json.dumps({"imports": imports})
    files["vendor/pins.json"] = json.dumps(pins)
    assert special_sources.check("Skimmer-Scraper", files.__getitem__) == {k: v["version"] for k, v in pins.items()}
    files[path] = b"changed"
    with pytest.raises(ValueError, match="vendor digest"):
        special_sources.check("Skimmer-Scraper", files.__getitem__)
    pins[alias]["archive"] = "../outside.tgz"
    files["vendor/pins.json"] = json.dumps(pins)
    with pytest.raises(ValueError, match="provenance"):
        special_sources.check("Skimmer-Scraper", files.__getitem__)
    del imports["#jielliuq"]
    files["package.json"] = json.dumps({"imports": imports})
    with pytest.raises(ValueError, match="Unmatched"):
        special_sources.check("Skimmer-Scraper", files.__getitem__)
