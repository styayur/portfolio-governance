"""Independent, GET-only monitor. Never forward upstream text or credentials."""
import hashlib
from pathlib import Path
import base64
import json
import subprocess
from datetime import datetime, timezone
from operations import POLICY, shadow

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


def evaluate(repo, number):
    policy = json.loads((Path(__file__).resolve().parents[1] /
                         "docs/assurance-ii/AUTONOMOUS_OPERATIONS_POLICY.json").read_text())
    if hashlib.sha256(json.dumps(policy, sort_keys=True).encode()).hexdigest() != "158e848d1c2f4c2aefa6d52b186bef49d21e24794987e976535688ed4192b97d":
        raise ValueError("Unreviewed authorization")
    if repo not in policy["observation"]:
        raise ValueError("Not admitted")
    endpoint = f"pulls/{int(number)}"
    pr = read(repo, endpoint)
    sha = pr["head"]["sha"]
    base = pr["base"]["sha"]
    rules = read(repo, "rules/branches/main?per_page=100")
    visibility = ruleset_visibility(repo, rules)
    files = read(repo, endpoint + "/files?per_page=100")
    checks = read(repo, f"commits/{sha}/check-runs?per_page=100")
    history = read(repo, "actions/runs?branch=main&per_page=30")
    workflows = read(repo, f"contents/.github/workflows?ref={base}")
    triggers = []
    for wf in workflows:
        if wf["name"].endswith((".yaml", ".yml")):
            data = read(repo, f"git/blobs/{wf['sha']}")
            body = base64.b64decode(data["content"])
            if any(x in body for x in (b"push", b"workflow_run", b"workflow_call", b"deployment")):
                triggers.append(wf["sha"])
    required = [x for r in rules if r["type"] == "required_status_checks"
                for x in r["parameters"]["required_status_checks"]]
    runs = checks["check_runs"]
    contexts = [[x for x in runs if x["name"] == r["context"]] for r in required]
    complete = bool(required) and len(rules) < 100 and len(runs) == checks["total_count"]
    sources = complete and all(len(group) == 1 and group[0]["app"]["id"] ==
                               rule.get("integration_id") == 15368
                               for rule, group in zip(required, contexts))
    passing = sources and all(x["head_sha"] == sha and x["status"] == "completed"
                              and x["conclusion"] == "success" for x in runs)
    latest = read(repo, endpoint)
    failures = [x["id"] for x in history["workflow_runs"] if x["conclusion"] == "failure"]
    facts = dict(authorization=repo in policy["authorized"] and repo not in policy["revoked"],
                 scope=repo in POLICY["write_repositories"], budget=POLICY["merge_daily"] > 0,
                 open=latest["state"] == "open" and latest["draft"] is False,
                 head=latest["head"]["sha"] == sha and latest["base"]["sha"] == base
                 and latest["base"]["ref"] == "main" and latest["head"]["repo"]["id"] == pr["base"]["repo"]["id"],
                 size=len(files) == pr["changed_files"] == 1 and pr["additions"] + pr["deletions"] <= 2,
                 paths=len(files) == 1 and files[0]["status"] == "modified"
                 and files[0]["filename"] in ("docs/verification.md", "VALIDATION.md"),
                 current_checks=passing, check_sources=sources)
    # No durable permission, breaker record or audited deployment graph. Keep unknowns missing.
    signals = {"repeated_failure": len(failures) >= 2} if len(failures) >= 2 else {}
    paused = ["unknown_visibility"] if visibility != "VISIBLE_EMPTY" or not policy["storage"] else []
    return dict(shadow(facts, signals, paused), bypass=visibility, repository_id=pr["base"]["repo"]["id"],
                number=number, head=sha, base=base, checks=[r["id"] for r in runs],
                rules=sorted({r["ruleset_id"] for r in rules}), triggers=triggers, failures=failures)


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
        for repo in (CENTRAL, "ogleans", "whinset"):
            for item in read(repo, "pulls?state=open&per_page=2"):
                if item["head"]["repo"] and item["head"]["repo"]["id"] == item["base"]["repo"]["id"]:
                    decision = evaluate(repo, item["number"])
                    print(json.dumps({k: decision[k] for k in ("eligible", "missing", "paused", "execute", "bypass")}))
        if any(v != "OK" for v in status.values()):
            print("::warning::Scheduled governance evidence incomplete. Writes remain disabled.")
    except Exception:
        raise SystemExit("Monitor evidence unavailable. Writes remain disabled.")
