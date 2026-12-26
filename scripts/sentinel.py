"""Independent, GET-only monitor. Never forward upstream text or credentials."""
import json
import subprocess
from datetime import datetime, timezone

CENTRAL = "portfolio-governance"


def read(repo, path):
    if repo not in (CENTRAL, "ogleans", "whinset"):
        raise ValueError("Outside observation scope")
    return json.loads(subprocess.check_output(
        ["gh", "api", "--method", "GET", f"repos/styayur/{repo}/{path}"],
        timeout=30, stderr=subprocess.DEVNULL))


def ruleset_visibility(repo, rules):
    # A matching ruleset revision alone cannot attest the effective bypass list.
    if not rules or len(rules) >= 100:
        return "UNKNOWN"
    ids = {r.get("ruleset_id") for r in rules}
    if not all(type(i) is int and i > 0 for i in ids):
        return "UNKNOWN"
    for key in sorted(ids):
        try:
            detail = read(repo, f"rulesets/{key}")
        except (OSError, subprocess.SubprocessError, ValueError):
            return "UNKNOWN"
        if (detail.get("id") != key or detail.get("source") != f"styayur/{repo}"
                or detail.get("target") != "branch" or detail.get("enforcement") != "active"):
            return "UNKNOWN"
        if "bypass_actors" not in detail or "current_user_can_bypass" not in detail:
            return "HIDDEN"
        if detail["bypass_actors"] != [] or detail["current_user_can_bypass"] != "never":
            return "BLOCKED"
    return "VISIBLE_EMPTY"


def monitor(now):
    result = {}
    for name, hours in (("project-sync", 48), ("portfolio-audit", 192), ("native-automerge", 120)):
        path = f"actions/workflows/{name}.yml/runs?event=schedule&branch=main&per_page=1"
        rows = read(CENTRAL, path)["workflow_runs"]
        status = "MISSING"
        if rows:
            age = now - datetime.fromisoformat(rows[0]["created_at"].replace("Z", "+00:00"))
            status = ("OVERDUE" if not 0 <= age.total_seconds() <= hours * 3600 else
                      "OK" if rows[0]["conclusion"] == "success" else "DEGRADED")
            if not any(not a["expired"] for a in read(CENTRAL, f"actions/runs/{rows[0]['id']}/artifacts")["artifacts"]):
                status = "MISSING_EVIDENCE"
        result[name] = status
    return result


if __name__ == "__main__":
    try:
        status = monitor(datetime.now(timezone.utc))
        print(json.dumps(status))
        if any(v != "OK" for v in status.values()):
            print("::warning::Scheduled governance evidence incomplete. Writes remain disabled.")
    except Exception:
        raise SystemExit("Monitor evidence unavailable. Writes remain disabled.")
