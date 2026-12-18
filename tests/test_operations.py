import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import operations as ops
import audit_portfolio as audit


def test_dimensions_and_incidents():
    row = dict(status="HEALTHY", controls="BLOCKED_PERMISSION", outcome="success",
               repository_id=4, workflow_id=6, run_id=8)
    row.update(ops.dimensions(row, None))
    assert row["runtime_health"] == "HEALTHY"
    incident = ops.observe(None, row, 1, "a")
    assert incident["approval"]
    row.update(governance_evidence="VERIFIED", run_id=9)
    closed = ops.observe(incident, row, 2, "a")
    assert closed["first_seen"] == 1 and closed["recovery_run"] == 9
    assert ops.dimensions(row, "PERMISSION")["runtime_health"] == "NO_EVIDENCE"


def test_shadow_only():
    facts = dict.fromkeys(ops.POLICY["merge_requirements"], True)
    signals = dict.fromkeys(ops.POLICY["breakers"], False)
    decision = ops.shadow(facts, signals, [])
    assert decision["eligible"] and not decision["execute"]
    for k in facts:
        assert not ops.shadow(dict(facts, **{k: 1}), signals, [])["eligible"]
    for k in signals:
        assert not ops.shadow(facts, signals, [k])["eligible"]
        assert not ops.shadow(facts, dict(signals, **{k: True}), [])["eligible"]


def test_read_budget(monkeypatch):
    calls = []
    monkeypatch.setattr(audit, "_remaining_reads", 1)
    monkeypatch.setattr(audit.time, "sleep", lambda delay: calls.append(delay))
    monkeypatch.setattr(audit, "run_gh", lambda cmd: audit.api_error("x", "TIMEOUT"))
    for path in ("graphql", "repos/a/b", "repos/a/b"):
        audit.gh_json([path])
    assert calls == [5]


def test_ledger_stays_open_when_evidence_disappears():
    row = dict(repository_id=1, workflow_id=2, status="FAILED", runtime_health="FAILED",
               governance_evidence="VERIFIED", run_id=3)
    previous = ops.ledger([row], {1: "a"}, 1, {})
    assert ops.ledger([], {}, 2, previous) == previous
    row.update(status="HEALTHY", runtime_health="HEALTHY", run_id=4)
    assert ops.ledger([row], {}, 2, previous)["1/2"]["state"] == "OPEN"
    assert ops.ledger([row], {1: "b"}, 2, previous)["1/2"]["state"] == "RECOVERED"
