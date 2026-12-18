"""Bounded fault classification and control-plane observation with no mutation client."""
from incident_store import FAULTS, reserve

GUARDS = ("head_matches", "definition_matches", "validation_only", "source_verified",
          "security_clear", "permission_clear", "scope_verified", "rollback_ready",
          "history_complete", "cooldown_elapsed", "control_healthy")
MONITORS = ("schedule", "store", "revision", "executor", "permissions", "frequency",
            "budget", "breaker", "repair_queue", "effects", "audit", "privacy")


def classify(observation):
    # Structured trusted signals only. No interpretation of attacker-controlled logs.
    if observation.get("head_matches") is False:
        return "STALE_HEAD"
    if observation.get("permission_clear") is False:
        return "PERMISSION_DENIED"
    if observation.get("security_clear") is False:
        return "SECURITY_FAILURE"
    if observation.get("source_verified") is not True:
        return "UNKNOWN"
    if observation.get("rate_limited") is True:
        return "RATE_LIMIT"
    sources = {"runner_network": "TRANSIENT_NETWORK", "platform_outage": "PLATFORM_TEMPORARY",
               "test": "TEST_REGRESSION", "build": "BUILD_REGRESSION", "security": "SECURITY_FAILURE",
               "license": "LICENSE_FAILURE", "policy": "POLICY_FAILURE", "dependency": "DEPENDENCY_FAILURE"}
    flags = [fault for flag, fault in sources.items() if observation.get(flag) is True]
    return flags[0] if len(flags) == 1 and flags[0] in FAULTS else "UNKNOWN"


def watchdog(summary):
    missing = [k for k in MONITORS if summary.get(k) is not True]
    return {"stop": bool(missing), "reasons": missing}


def exercise(db, key, sample, rerun_failed_jobs, day):
    seq, state = db.read()
    item = state["incidents"][key]
    for _ in range(2):
        facts = sample()
        if (classify(facts) != item["fault"] or any(facts.get(k) is not True for k in GUARDS)
                or any(facts.get(k) != item[k] for k in ("repository_id", "workflow_id", "run_id",
                                                        "affected_head", "workflow_revision"))):
            raise ValueError("Unconfirmed retry evidence")
    db.commit(seq, key + "/rerun", lambda s: reserve(s, key, "rerun", day))
    rerun_failed_jobs(item["run_id"])  # never retry a write or assume this proves recovery
