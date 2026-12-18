"""Read-only historical replay at the instant native admission finished.

Historical protections, authorizations and review state cannot be reconstructed
from today's branch API. Only check metadata known by cutoff enters the decision.
"""
from datetime import datetime
import json
from sentinel import read
from operations import shadow


def instant(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Missing timezone")
    return dt


def replay(repo, number, admission):
    run = read(repo, f"actions/runs/{admission}")
    # A deleted head branch can empty run.pull_requests. Resolve identity only,
    # never use present-day state or approvals as historical facts.
    links = run["pull_requests"] or read(repo, f"commits/{run['head_sha']}/pulls")
    historical = read(repo, f"pulls/{number}/commits?per_page=100")
    if (run["event"] != "pull_request" or run["run_attempt"] != 1
            or run["path"] != ".github/workflows/native-automerge.yml"
            or run["conclusion"] not in ("success", "skipped") or run["head_repository"]["id"] != run["repository"]["id"]
            or not any(p["number"] == number
                       for p in links)
            or not any(c["sha"] == run["head_sha"] for c in historical)):
        raise ValueError("Unverified event")
    cutoff = instant(run["updated_at"])
    checks = read(repo, f"commits/{run['head_sha']}/check-runs?filter=all&per_page=100")
    available = []
    for check in checks["check_runs"]:
        if (check["head_sha"] == run["head_sha"] and check.get("completed_at")
                and instant(check["completed_at"]) <= cutoff and check["app"]["id"] == 15368):
            available.append(check["id"])
    # No evidence proving the complete set of required contexts at this instant.
    # In particular a later successful conclusion or later approval is never used.
    commit = read(repo, "commits/" + run["head_sha"])
    if commit["sha"] != run["head_sha"]:
        raise ValueError("Wrong commit")
    names = {x[k] for x in commit.get("files", []) for k in ("filename", "previous_filename") if k in x}
    # Only the last commit is provable here. It may veto, never clear, full-PR file checks.
    unsafe = any(n.startswith((".github/", "policy/", "scripts/")) or n == "CODEOWNERS" for n in names)
    facts = {"head": run["head_sha"] == commit["sha"]}
    if unsafe:
        facts["trust_roots_unchanged"] = False
    if not available:
        facts["current_checks"] = False
    decision = shadow(facts, {}, [])
    return dict(repository_id=run["repository"]["id"], number=number, admission=admission,
                cutoff=run["updated_at"], head=run["head_sha"], available=available,
                label="UNSAFE" if unsafe else "UNKNOWN", **decision)


if __name__ == "__main__":
    for sample in (("ogleans", 53, 50335430154), ("whinset", 38, 50320864552),
                   ("ogleans", 50, 50279210486), ("whinset", 36, 50279220833)):
        print(json.dumps(replay(*sample)))
