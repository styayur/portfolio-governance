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
    row = health.classify(workflow, [run], "new", dict(push=True, scheduled=True), now)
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


def test_vendor_digest_fails_closed():
    path = "file:vendor/example.tgz"
    files = {"package.json": json.dumps(dict(dependencies={"jielliuq": path})),
             "package-lock.json": json.dumps(dict(packages={
                 "node_modules/jielliuq": dict(resolved=path, integrity="wrong")})),
             "vendor/example.tgz": b"changed"}
    with pytest.raises(ValueError, match="digest"):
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
