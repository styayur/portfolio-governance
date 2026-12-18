"""Bounded public Actions observations for the existing portfolio audit."""
from datetime import datetime, timezone, timedelta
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
    if source.get("scheduled"):
        if not scheduled:
            issues.append("schedule_not_observed")
        elif now - datetime.fromisoformat(scheduled.replace("Z", "+00:00")) > timedelta(days=9):
            issues.append("schedule_overdue")
    if source.get("push") and not any(r["event"] == "push" and r["head_sha"] == head for r in history):
        issues.append("head_push_not_observed")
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
    if inactive:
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
    return dict(kind=kind, id=w["id"], name=w["name"], path=w["path"], state=w["state"],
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


def collect(folder):
    inventory = json.loads((folder / "portfolio-inventory.json").read_text())
    raw = json.loads((folder / "raw-github.json").read_text())
    now = datetime.now(timezone.utc)
    rows = []
    sources = {}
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
        data = {} if inactive else gh_json([f"{base}/runs?branch={branch}&per_page=100"])
        history = data.get("workflow_runs", [])
        for w in repo["workflows"]:
            source = raw[name]["workflow_sources"].get(w["path"], {})
            row = classify(w, history, repo["default_branch_sha"], source, now, inactive)
            row.update(repository=name, category="archived" if repo["archived"] else
                       "fork" if repo["fork"] else "governance" if name.endswith("/portfolio-governance") else "owned")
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
    problems = [r for r in rows if r["status"] not in ("HEALTHY", "NOT_APPLICABLE", "NO_EVIDENCE")]
    with (folder / "audit-summary.md").open("a", encoding="utf-8") as out:
        print(f"\n## Actions health\n\n{len(rows)} workflows, {len(problems)} need investigation. "
              "Window: last 100 default branch runs per repository. See automation-health.json.", file=out)
    return int(bool(problems) or not rows or len(sources) != 3
               or any(v != "match" for v in pages.values())
               or any(s["status"] != "verified" for s in sources.values()))


if __name__ == "__main__":
    sys.exit(collect(Path(sys.argv[1])))
