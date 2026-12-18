"""Bounded public Actions observations for the existing portfolio audit."""
from datetime import datetime, timezone
from schedule_health import evaluate
from operations import dimensions
import json
import re
from pathlib import Path
import sys
from urllib.parse import quote
from http.client import HTTPSConnection

from special_sources import observe
from audit_portfolio import gh_json, public_repository, is_error


def classify(w, runs, head, source, now, inactive=False):
    history = sorted((r for r in runs if r["workflow_id"] == w["id"]),
                     key=lambda r: r["created_at"], reverse=True)
    last = history[0] if history else {}
    result = last.get("conclusion") or last.get("status")
    def latest(key, value):
        return next((r["created_at"] for r in history if r.get(key) == value), None)

    scheduled = latest("event", "schedule")
    issues = []
    if w["state"] != "active":
        issues.append(w["state"])
    next_due = None
    identity = (w["name"] + " " + w["path"]).lower()
    required = bool(source.get("push") or source.get("uses_codeql") or w["path"].startswith("dynamic/github-code-scanning"))
    if inactive:
        expectation = source.get("inactive", "ARCHIVED")
    elif source.get("intentional") and w["state"] != "active":
        expectation = "INTENTIONALLY_DISABLED"
    elif source.get("scheduled"):
        expectation = "SCHEDULED_SYNC" if "sync" in identity else "SCHEDULED_GOVERNANCE"
        try:
            warnings, next_due = evaluate(source.get("schedule", []), history, now)
            issues.extend(warnings)
        except (KeyError, ValueError, TypeError, AttributeError, OverflowError):
            issues.append("UNKNOWN_SCHEDULE")
    elif required:
        expectation = "REQUIRED_SECURITY" if any(k in identity for k in ("codeql","security","scan")) else "REQUIRED_CI"
    elif "release" in identity:
        expectation = "ON_DEMAND_RELEASE"
    elif "deploy" in identity:
        expectation = "ON_DEMAND_DEPLOYMENT"
    else:
        expectation = "OPTIONAL"
    if required:
        matching = [r for r in history if r["head_sha"] == head and r["event"] in
                    ("push", "workflow_dispatch", "dynamic", "schedule")]
        if not head or not matching:
            issues.append("head_push_not_observed")
        elif matching[0].get("conclusion") != "success":
            issues.append("head_not_successful")
    if source.get("status") == "ABSENT":
        issues.append("definition_absent")
    if source.get("_error"):
        issues.append("definition_unavailable")
    if source.get("schedule") and not scheduled:
        issues.append("schedule_not_observed")
    failures = []
    if w["path"] == "dynamic/dependabot/dependabot-updates":
        seen = set()
        for run in history:
            # Update IDs and dependency lists vary across runs of the same directory.
            key = re.split(r" for | - Update", run["name"], maxsplit=1)[0].replace("/.", "/")
            if key not in seen and run["conclusion"] == "failure":
                failures.append(run["html_url"])
            seen.add(key)
        if failures:
            issues.append("dependabot_directory_failure")
    status = "NO_EVIDENCE"
    if inactive or expectation == "INTENTIONALLY_DISABLED":
        status = "NOT_APPLICABLE"
    elif result in ("failure", "timed_out", "startup_failure"):
        status = "FAILED"
    elif result in ("action_required", "waiting"):
        status = "BLOCKED_MANUAL"
    elif issues:
        status = "DEGRADED"
    elif result == "success":
        status = "HEALTHY"
    kind = next((k for k in ("dependabot", "deploy", "release", "security", "codeql", "sync", "audit", "merge")
                 if k in (w["name"] + w["path"]).lower()), "other")
    return dict(expectation=expectation, next_due=next_due, kind=kind, id=w["id"], name=w["name"], path=w["path"], state=w["state"],
                status=status, failed_updates=failures, outcome=result, signals=issues, sha=last.get("head_sha"),
                event=last.get("event"), observed=last.get("created_at"),
                success=latest("conclusion", "success"), failure=latest("conclusion", "failure"),
                schedule=scheduled, url=last.get("html_url") or w.get("html_url"),
                run_id=last.get("id"), owner="styayur",
                candidate=status in ("DEGRADED", "FAILED"))


def pages_version(name, authorized):
    # No tokens, no external hosts and no redirect following.
    conn = HTTPSConnection("styayur.github.io", timeout=8)
    try:
        path = "/" if name == "styayur.github.io" else "/" + quote(name, safe="") + "/"
        conn.request("GET", path)
        response = conn.getresponse()
        if response.status != 200:
            return "unreachable"
        html = response.read(1_000_000).decode("utf-8", errors="replace")
        matches = re.findall(r'<meta name="git-commit" content="([a-f0-9]{40})"', html)
        if len(matches) != 1 or not authorized:
            return "unverified"
        return "match" if matches[0] == authorized else "mismatch"
    except OSError:
        return "unreachable"
    finally:
        conn.close()


def problem(row):
    if row["status"] == "NO_EVIDENCE":
        return row["expectation"] not in ("OPTIONAL", "ON_DEMAND_RELEASE", "ON_DEMAND_DEPLOYMENT")
    return row["status"] not in ("HEALTHY", "NOT_APPLICABLE")


def control_status(repo, rules):
    if not isinstance(rules, list) or repo.get("branch_protection") == "unknown":
        return "BLOCKED_PERMISSION"
    if not rules or not repo.get("default_branch_sha"):
        return "NO_EVIDENCE"
    tasks = [c for rule in rules if rule.get("type") == "required_status_checks"
             for c in rule.get("parameters", {}).get("required_status_checks", [])]
    if not tasks:
        return "NO_EVIDENCE"
    head = repo["default_branch_sha"]
    checks = gh_json([f"repos/{repo['full_name']}/commits/{head}/check-runs?per_page=100"],
                     paginate=True, collection="check_runs")
    if is_error(checks):
        return "BLOCKED_PERMISSION"
    for task in tasks:
        candidates = [c for c in checks["check_runs"] if c.get("name") == task["context"]
                      and c.get("head_sha") == head and c.get("app", {}).get("id") == (task.get("integration_id") or 15368)]
        if not candidates or any(c.get("conclusion") != "success" for c in candidates):
            return "NO_EVIDENCE"
    return "VERIFIED"


def collect(folder):
    inventory = json.loads((folder / "portfolio-inventory.json").read_text())
    raw = json.loads((folder / "raw-github.json").read_text())
    now = datetime.now(timezone.utc)
    rows = []
    sources = {}
    controls = {}
    exceptions = json.loads((Path(__file__).resolve().parents[1] / "policy/disabled-workflows.json").read_text())
    pages = {}
    approvals = json.loads((Path(__file__).resolve().parents[1] / "policy/pages-revisions.json").read_text())
    for repo in inventory["repositories"]:
        if not public_repository(repo):
            raise ValueError("Non-public inventory")
        name = repo["full_name"]
        inactive = repo["archived"] or repo["fork"]
        if not inactive and repo["name"] in ("Skimmer-Scraper", "rhizomaybor", "local-context-engine"):
            sources[name] = dict(sha=repo["default_branch_sha"], **observe(repo))
        if not inactive and repo.get("has_pages"):
            pages[name] = pages_version(repo["name"], approvals.get(name))
        branch = quote(repo["default_branch"], safe="")
        base = f"repos/{name}/actions"
        if not inactive:
            rules = gh_json([f"repos/{name}/rules/branches/{branch}?per_page=100"], paginate=True)
            controls[name] = control_status(repo, rules)
        data = {} if inactive else gh_json([f"{base}/runs?branch={branch}&per_page=100"])
        history = data.get("workflow_runs", [])
        for w in repo["workflows"]:
            source = raw[name]["workflow_sources"].get(w["path"], {})
            source = dict(source, inactive="ARCHIVED" if repo["archived"] else "UPSTREAM_FORK",
                          intentional=w["path"] in exceptions.get(name, []))
            row = classify(w, history, repo["default_branch_sha"], source, now, inactive)
            row.update(repository=name, category="archived" if repo["archived"] else
                       "fork" if repo["fork"] else "governance" if name.endswith("/portfolio-governance") else "owned")
            row["controls"] = controls.get(name, "NOT_APPLICABLE")
            row.update(dimensions(row, data["_category"] if is_error(data) else None))
            if row["controls"] == "BLOCKED_PERMISSION" and row["status"] not in ("FAILED", "NOT_APPLICABLE"):
                row["status"] = "BLOCKED_PERMISSION"
            elif row["controls"] == "NO_EVIDENCE" and row["expectation"].startswith("REQUIRED_") and row["status"] == "HEALTHY":
                row["status"] = "DEGRADED"
                row["signals"].append("required_checks_unconfirmed")
            if is_error(data):
                row["signals"].append(data["_category"])
                row["status"] = "BLOCKED_PERMISSION" if data["_category"] == "PERMISSION" else "DEGRADED"
            if row["outcome"] == "success" and w["path"].endswith(("/project-sync.yml", "/portfolio-audit.yml", "/native-automerge.yml")) and name == "styayur/portfolio-governance":
                artifacts = gh_json([f"{base}/runs/{row['run_id']}/artifacts"])
                if not any(not a["expired"] for a in artifacts.get("artifacts", [])):
                    row["signals"].append("missing_run_artifact")
                    row["status"] = "DEGRADED"
            row["candidate"] = row["status"] in ("FAILED", "DEGRADED")
            rows.append(row)
    (folder / "pages-versions.json").write_text(json.dumps(pages, indent=2) + "\n")
    (folder / "special-sources.json").write_text(json.dumps(sources, indent=2) + "\n")
    (folder / "automation-health.json").write_text(json.dumps(rows, indent=2) + "\n")
    problems = [r for r in rows if problem(r)]
    with (folder / "audit-summary.md").open("a", encoding="utf-8") as out:
        print(f"\n## Actions health\n\n{len(rows)} workflows, {len(problems)} need investigation. "
              "Window: last 100 default branch runs per repository. See automation-health.json.", file=out)
    return int(any(v != "VERIFIED" for v in controls.values()) or bool(problems) or not rows or len(sources) != 3
               or any(v != "match" for v in pages.values())
               or any(s["status"] != "verified" for s in sources.values()))


if __name__ == "__main__":
    sys.exit(collect(Path(sys.argv[1])))
