"""Read-only policy evaluation. No credentials, workflow dispatch or merge client."""
import json
from pathlib import Path

import hashlib
import re
from datetime import datetime

REVISION = "b0d35a7781022567b6f5b3fdf71d56c6a7fac1dabb06f34e766ef12ed970382b"


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate budget field")
    return dict(pairs)


def validate(policy):
    # Exact singleton schema. A change to any key, type or value requires code review.
    if hashlib.sha256(json.dumps(policy, sort_keys=True).encode()).hexdigest() != REVISION:
        raise ValueError("Unreviewed budget")
    for key in ("global_daily", "repository_daily", "per_incident", "concurrent",
                "repair_pr_daily", "merge_daily", "ci_reruns", "api_extra_writes",
                "parallel_changes_per_repo", "template_batch"):
        if policy[key] != 0:
            raise ValueError("Write ceiling")
    if policy["write_repositories"] or policy["network"] != dict(
            retry_per_incident=1, extra_reads_per_process=1, cooldown_seconds=5):
        raise ValueError("Scope or network ceiling")
    return policy


POLICY = validate(json.loads((Path(__file__).resolve().parents[1] /
    "docs/assurance-ii/AUTOMATION_RISK_BUDGET.json").read_text(), object_pairs_hook=unique))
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
    validate(POLICY)
    trips = set(latched) | {k for k in POLICY["breakers"] if signals.get(k) is not False}
    missing = [k for k in POLICY["merge_requirements"] if facts.get(k) is not True]
    return dict(eligible=not trips and not missing, missing=missing, paused=sorted(trips), execute=False)


def recovered(prior, row, head):
    # Support only an exact-head rerun of the same failed Actions job.
    if not re.fullmatch("[0-9a-f]{40}", head or "") or head != prior.get("head"):
        return False
    proof = row.get("proof", {})
    failed = prior.get("failure", {})
    if not failed or not all(proof.get(k) == failed.get(k) and failed.get(k) for k in
            ("run_id", "workflow_id", "repository_id", "branch", "job", "fault",
             "workflow_revision", "policy_revision", "app_id", "sha", "event")):
        return False
    try:
        times = [datetime.fromisoformat(t.replace("Z", "+00:00")) for t in
                 (failed["completed"], proof["started"], proof["completed"])]
        return (all(t.tzinfo for t in times) and times[0] < times[1] <= times[2]
                and proof["sha"] == row["sha"] == head
                and proof["workflow_revision"] == head and proof["policy_revision"] == REVISION
                and proof["branch"] == "main" and proof["event"] == "push"
                and proof["app_id"] == 15368 and proof["run_id"] == row["run_id"]
                and proof["workflow_id"] == row["workflow_id"]
                and proof["repository_id"] == row["repository_id"]
                and failed["conclusion"] == "failure" and proof["conclusion"] == "success"
                and proof["fault"] in ("TRANSIENT_NETWORK", "PLATFORM_TEMPORARY")
                and proof["attempt"] > failed["attempt"] >= 1
                and all(proof[k] is True for k in ("latest", "security_clear", "permissions_clear",
                                                   "definition_verified", "job_verified")))
    except (KeyError, ValueError, AttributeError, TypeError):
        return False


def observe(previous, row, timestamp, head):
    key = f"{row['repository_id']}/{row['workflow_id']}"
    if previous and previous["id"] != key:
        raise ValueError("Incident identity mismatch")
    healthy = (row["runtime_health"] == "HEALTHY" and row["governance_evidence"] == "VERIFIED"
               and row["status"] == "HEALTHY" and bool(row["run_id"]) and bool(head))
    if not previous and (healthy or row["runtime_health"] == "NOT_APPLICABLE"):
        return None
    prior = previous or {}
    if previous and timestamp <= previous["last_seen"]:
        return previous
    if previous and previous["state"] == "RECOVERED":
        if healthy:
            return previous
        prior = {}
    closed = healthy and row.get("outcome") == "success" and recovered(prior, row, head)
    failure = prior.get("failure")
    if not healthy:
        failure = row.get("proof") if row["status"] == "FAILED" else None
    blocked = row["governance_evidence"] == "BLOCKED_PERMISSION"
    return dict(id=key, repository_id=row["repository_id"], workflow_id=row["workflow_id"],
                first_seen=prior.get("first_seen", timestamp), last_seen=timestamp, head=prior.get("head", head) if healthy else head, failure=failure,
                runtime=row["runtime_health"], evidence=row["governance_evidence"],
                cause="permission" if blocked else "unknown", level="L0", attempts=prior.get("attempts", []),
                retries_left=0, prs=prior.get("prs", []), state="RECOVERED" if closed else "OPEN",
                approval=blocked, recovery_run=row["run_id"] if closed else None,
                notice="RECOVERED" if closed else "ACTION_REQUIRED" if blocked else "DEGRADED")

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
