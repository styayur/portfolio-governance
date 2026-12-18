"""Read-only policy evaluation. No credentials, workflow dispatch or merge client."""
import json
from pathlib import Path

POLICY = json.loads((Path(__file__).resolve().parents[1] /
                     "docs/assurance-i/AUTOMATION_RISK_BUDGET.json").read_text())
RUNTIME = {"HEALTHY", "DEGRADED", "FAILED", "PENDING", "NO_EVIDENCE", "NOT_APPLICABLE"}
EVIDENCE = {"VERIFIED", "PARTIAL", "BLOCKED_PERMISSION", "UNKNOWN", "NOT_REQUIRED"}
REMEDIATION = set("NONE DIAGNOSED CANDIDATE_READY FIX_IN_PROGRESS PR_PENDING MERGED RUNTIME_PENDING RECOVERED".split())
AUTONOMY = set("OBSERVE_ONLY AUTO_DIAGNOSE AUTO_RETRY AUTO_PREPARE_FIX AUTO_MERGE_ELIGIBLE MANUAL_GATE".split())


def dimensions(row, unavailable):
    runtime = row["status"]
    if unavailable:
        runtime = "NO_EVIDENCE"
    elif runtime != "NOT_APPLICABLE" and row["outcome"] in ("queued", "pending", "in_progress", "waiting"):
        runtime = "PENDING"
    elif runtime not in RUNTIME:
        runtime = "DEGRADED"
    evidence = {"NOT_APPLICABLE": "NOT_REQUIRED", "NO_EVIDENCE": "PARTIAL"}.get(
        row["controls"], row["controls"])
    if unavailable == "PERMISSION":
        evidence = "BLOCKED_PERMISSION"
    elif unavailable:
        evidence = "UNKNOWN"
    manual = evidence in ("BLOCKED_PERMISSION", "UNKNOWN") or row["status"] == "BLOCKED_MANUAL"
    return dict(runtime_health=runtime, governance_evidence=evidence if evidence in EVIDENCE else "UNKNOWN",
                remediation_state="RUNTIME_PENDING" if runtime == "PENDING" else "NONE",
                autonomy_state="MANUAL_GATE" if manual else "OBSERVE_ONLY")


def shadow(facts, signals, latched):
    # Only an explicit false clears a current signal. Prior trips require external review.
    trips = set(latched) | {k for k in POLICY["breakers"] if signals.get(k) is not False}
    missing = [k for k in POLICY["merge_requirements"] if facts.get(k) is not True]
    return dict(eligible=not trips and not missing, missing=missing, paused=sorted(trips), execute=False)


def observe(previous, row, timestamp, head):
    key = f"{row['repository_id']}/{row['workflow_id']}"
    if previous and previous["id"] != key:
        raise ValueError("Incident identity mismatch")
    healthy = (row["runtime_health"] == "HEALTHY" and row["governance_evidence"] == "VERIFIED"
               and row["status"] == "HEALTHY" and bool(row["run_id"]) and bool(head))
    if not previous and (healthy or row["runtime_health"] == "NOT_APPLICABLE"):
        return None
    prior = previous or {}
    blocked = row["governance_evidence"] == "BLOCKED_PERMISSION"
    return dict(id=key, repository_id=row["repository_id"], workflow_id=row["workflow_id"],
                first_seen=prior.get("first_seen", timestamp), last_seen=timestamp, head=head,
                runtime=row["runtime_health"], evidence=row["governance_evidence"],
                cause="permission" if blocked else "unknown", level="L0", attempts=prior.get("attempts", []),
                retries_left=0, prs=prior.get("prs", []), state="RECOVERED" if healthy else "OPEN",
                approval=blocked, recovery_run=row["run_id"] if healthy else None,
                notice="RECOVERED" if healthy else "ACTION_REQUIRED" if blocked else "DEGRADED")

def ledger(rows, heads, timestamp, previous):
    """Reconcile a private runner snapshot without resolving absent observations."""
    result = dict(previous)
    for row in rows:
        rid, wid = row["repository_id"], row["workflow_id"]
        if not rid or not wid:
            raise ValueError("Missing incident identity")
        key = f"{rid}/{wid}"
        event = observe(previous.get(key), row, timestamp, heads.get(rid))
        if event:
            result[key] = event
    return result
