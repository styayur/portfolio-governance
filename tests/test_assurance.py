import copy
import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import operations as ops


def test_budget():
    for key in ops.POLICY:
        changed = copy.deepcopy(ops.POLICY)
        del changed[key]
        with pytest.raises(ValueError):
            ops.validate(changed)
    for extra in (dict(extra=True), dict(ci_reruns=False), dict(global_daily=1),
                  dict(write_repositories=["example"]), dict(merge_requirements=[])):
        with pytest.raises(ValueError):
            ops.validate(dict(ops.POLICY, **extra))


def test_verified_rerun():
    head = "a" * 40
    proof = dict(run_id=4, repository_id=1, workflow_id=2, job="test", branch="main",
                 sha=head, workflow_revision=head, policy_revision=ops.REVISION,
                 fault="TRANSIENT_NETWORK", app_id=15368, event="push", attempt=1,
                 conclusion="failure", completed="2026-01-01T00:00:00Z")
    row = dict(status="FAILED", runtime_health="FAILED", governance_evidence="VERIFIED",
               run_id=4, repository_id=1, workflow_id=2, sha=head, proof=proof)
    prior = ops.observe(None, row, 1, head)
    success = dict(proof, conclusion="success", attempt=2, latest=True, job_verified=True,
                   definition_verified=True, permissions_clear=True, security_clear=True,
                   started="2026-01-01T00:01:00Z", completed="2026-01-01T00:02:00Z")
    row.update(status="HEALTHY", outcome="success", runtime_health="HEALTHY", proof=success)
    assert ops.observe(prior, row, 2, head)["state"] == "RECOVERED"
    for key in success:
        broken = dict(success)
        del broken[key]
        assert ops.observe(prior, dict(row, proof=broken), 2, head)["state"] == "OPEN"
    for patch in (dict(attempt=1), dict(started=proof["completed"]), dict(job="other"),
                  dict(branch="other"), dict(app_id=1), dict(latest=False)):
        assert not ops.recovered(prior, dict(row, proof=dict(success, **patch)), head)
    assert not ops.recovered(prior, row, "b" * 40)


def test_installation_scope(monkeypatch):
    import audit_portfolio as audit
    rows = [dict(id=1, private=False, visibility="public")]
    def pages(args):
        assert args == ["installation/repositories?per_page=100", "--paginate"]
        return [dict(total_count=len(rows), repositories=[r]) for r in rows]
    monkeypatch.setattr(audit, "run_gh", pages)
    assert audit.installation_scope([dict(id=1)]) == "MATCH"
    assert audit.installation_scope([dict(id=2)]) == "MISMATCH"
    rows.append(dict(id=2, private=True, name="sensitive"))
    assert audit.installation_scope([dict(id=1)]) == "MISMATCH"
    monkeypatch.setattr(audit, "run_gh", lambda args: {"_error": "sensitive"})
    assert audit.installation_scope([dict(id=1)]) == "UNKNOWN"

def test_reviewed_installation_set():
    from observation_scope import verify
    row = dict(owner=dict(id=324560549, login="styayur"), name="example", id=1, visibility="public", private=False)
    assert verify({"example": 1}, [row]) == "example"
    for rows in ([], [dict(row, private=True)], [dict(row, id=2)], [row, row]):
        with pytest.raises(ValueError):
            verify({"example": 1}, rows)


def test_live_bypass_evidence_required(monkeypatch):
    import sentinel
    rules = [dict(ruleset_id=2)]
    detail = dict(id=2, target="branch", source="styayur/ogleans", enforcement="active")
    monkeypatch.setattr(sentinel, "read", lambda *args: detail)
    assert sentinel.ruleset_visibility("ogleans", rules) == "HIDDEN"
    detail.update(current_user_can_bypass="never", bypass_actors=[])
    assert sentinel.ruleset_visibility("ogleans", rules) == "VISIBLE_EMPTY"
    detail["bypass_actors"] = [dict(actor_id=1)]
    assert sentinel.ruleset_visibility("ogleans", rules) == "BLOCKED"
    assert sentinel.ruleset_visibility("whinset", rules) == "UNKNOWN"
    assert sentinel.ruleset_visibility("ogleans", []) == "UNKNOWN"


def test_preflight_fails_closed_on_unreviewed_public_inventory():
    from observation_scope import verify
    row = dict(owner=dict(id=324560549, login="styayur"), name="example", id=1, visibility="public", private=False)
    assert verify({"example": 1}, [row]) == "example"
    for extra in (row, dict(row, name="new", id=2), dict(row, private=True), dict(row, owner=dict(id=9, login="other"))):
        with pytest.raises(ValueError):
            verify({"example": 1}, [row, extra])
