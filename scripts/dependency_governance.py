"""Observe native dependency merge eligibility without executing PR content."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from urllib.parse import quote

from audit_portfolio import gh_json, is_error
from governance_evidence import run_health

ROOT = Path(__file__).resolve().parents[1]
DEPENDABOT = (49699333, "dependabot[bot]")
BUMP = re.compile(
    r"(?:bump|update) ([\w@/.-]+) from (\d+\.\d+\.\d+) to (\d+\.\d+\.\d+)",
    re.IGNORECASE,
)
TOOLCHAIN = {"cargo", "node", "npm", "pnpm", "python", "rust", "rustup", "uv", "vite"}


def classify(pr, files, pilot):
    actor = pr.get("user") or {}
    if (actor.get("id"), actor.get("login")) != DEPENDABOT:
        return "unknown"
    paths = {path for change in files for path in
             (change.get("filename"), change.get("previous_filename")) if path}
    if any(
        path.startswith((".github/environments/", "packaging/android/", "release/", "deploy/"))
        or re.search(r"(?i)(signing|keystore|credential)", path)
        for path in paths
    ):
        return "privileged"
    if any(path.startswith(".github/") or path in {"CODEOWNERS", ".npmrc"} for path in paths):
        return "workflow"
    body = pr.get("body") or ""
    title = pr.get("title") or ""
    if re.search(r"(?i)\b(?:GHSA-[\w-]+|CVE-\d{4}-\d+|security (?:update|advisory))\b", title + "\n" + body):
        return "security"
    if re.search(r"(?i)\b(?:group|grouped)\b|\bwith (?:[2-9]|[1-9]\d+) updates\b", title):
        return "grouped"

    bump = BUMP.search(title)
    if not bump:
        return "unknown"
    name, old, new = bump.groups()
    if name.casefold() in TOOLCHAIN or any(
        path.endswith(("toolchain.toml", ".nvmrc", ".node-version", "pyproject.toml"))
        for path in paths
    ):
        return "toolchain"
    before, after = (tuple(map(int, v.split("."))) for v in (old, new))
    if after <= before:
        return "unknown"
    if before[0] != after[0]:
        return "major"
    if before[1] != after[1]:
        return "minor"
    # A patch is eligible only if GitHub supplies the exact one-pin diff.
    # Cargo lockfile-only changes stay in maintainer review until their graph is checked.
    if len(files) != 1 or not paths or not paths <= set(pilot["safeManifestPaths"]):
        return "unknown"
    change = files[0]
    patch = change.get("patch") or ""
    old_line, new_line = f"-{name}=={old}", f"+{name}=={new}"
    edits = [line for line in patch.splitlines()
             if line.startswith(("+", "-")) and not line.startswith(("+++", "---"))]
    if change.get("status") == "modified" and edits == [old_line, new_line] and before[0] > 0:
        return "patch"
    return "unknown"


def required_checks(rules, pilot):
    """Return enforced contexts only when the native Ruleset proves freshness."""
    checks = {}
    for rule in rules:
        if rule.get("type") != "required_status_checks":
            continue
        params = rule.get("parameters") or {}
        if params.get("strict_required_status_checks_policy") is not True:
            return {}
        for item in params.get("required_status_checks", []):
            name, app = item.get("context"), item.get("integration_id")
            if app != pilot["requiredChecksAppId"]:
                return {}
            checks[name] = app
    return checks if set(checks) >= set(pilot["requiredChecks"]) else {}


def assess(pr, files, checks, runs, pilot, repository, base_sha):
    sha = (pr.get("head") or {}).get("sha")
    kind = classify(pr, files, pilot)
    result = {"pr": pr["number"], "url": pr.get("html_url"), "head_sha": sha,
              "category": kind, "changed_files": len(files), "action": "HOLD",
              "reason": f"policy_{kind}"}
    if pr.get("draft") or pr.get("state") != "open":
        return {**result, "reason": "draft_or_closed"}
    head, base = pr["head"], pr["base"]
    if (head.get("repo") or {}).get("full_name") != repository or base.get("ref") != pilot["defaultBranch"]:
        return {**result, "reason": "unexpected_repository_or_base"}
    if kind != "patch":
        return result
    if not base_sha or base.get("sha") != base_sha or pr.get("mergeable_state") != "clean":
        return {**result, "reason": "mergeability_or_base_unconfirmed"}
    if not checks or pilot["productionDeployment"]:
        return {**result, "reason": "required_checks_or_deployment_authorization"}
    latest = {}
    for item in sorted(runs, key=lambda run: run["id"], reverse=True):
        name = item.get("name")
        if name in checks and item.get("head_sha") == sha and (item.get("app") or {}).get("id") == checks[name]:
            latest.setdefault(name, item)
    if any(latest.get(name, {}).get("conclusion") != "success" for name in checks):
        return {**result, "reason": "current_head_checks_pending_or_failed"}
    return {**result, "action": "WOULD_ALLOW", "reason": "native_checks_passed",
            "checks": {name: latest[name].get("html_url") for name in checks}}


def observe_repository(name, pilot):
    root = f"repos/{name}"
    repo = gh_json([root])
    if is_error(repo) or repo.get("private") is not False or repo.get("archived"):
        return {"repository": name, "status": "BLOCKED", "reason": "public repository not confirmed"}
    branch = quote(pilot["defaultBranch"], safe="")
    head = gh_json([f"{root}/branches/{branch}"])
    base_sha = (head.get("commit") or {}).get("sha")
    pulls = gh_json([f"{root}/pulls?state=open&per_page=100"], paginate=True)
    rules = gh_json([f"{root}/rules/branches/{branch}?per_page=100"], paginate=True)
    queued = {"repository": name, "head_sha": base_sha, "status": "PASS", "pull_requests": []}
    if not base_sha or is_error(pulls) or is_error(rules):
        return {**queued, "status": "BLOCKED", "reason": "branch, pull requests or rules unreadable"}
    checks = required_checks(rules, pilot)
    queued["native_rules_confirmed"] = bool(checks)
    ci = gh_json([f"{root}/actions/runs?head_sha={base_sha}&branch={branch}&per_page=100"])
    ci_runs = [
        {key: run[key] for key in ("id", "html_url", "head_sha", "conclusion", "status",
                                   "event", "run_attempt", "created_at")}
        for run in ci.get("workflow_runs", [])
        if run.get("path") == pilot["postMergeWorkflowPath"] and run.get("head_sha") == base_sha
        and run.get("event") in {"push", "workflow_dispatch"}
    ]
    queued["main_ci"] = run_health(ci_runs, base_sha)
    if is_error(ci):
        queued["main_ci"]["status"] = "BLOCKED"
    if not checks or queued["main_ci"]["status"] not in {"PASS", "PASS_AFTER_RETRY"}:
        queued["status"] = "PARTIAL"
    for pr in pulls:
        if (pr.get("user") or {}).get("id") != DEPENDABOT[0]:
            continue
        path = f"{root}/pulls/{pr['number']}"
        detail = gh_json([path])
        files = gh_json([f"{path}/files?per_page=100"], paginate=True)
        if is_error(detail) or is_error(files) or len(files) != detail.get("changed_files"):
            queued["pull_requests"].append({"pr": pr["number"], "url": pr["html_url"],
                "action": "HOLD", "reason": "incomplete_pull_request"})
            continue
        runs = []
        if classify(detail, files, pilot) == "patch":
            sha = detail["head"]["sha"]
            evidence = gh_json([f"{root}/commits/{sha}/check-runs?per_page=100"],
                               paginate=True, collection="check_runs")
            runs = evidence.get("check_runs", [])
        current = gh_json([path])
        if (current.get("head") or {}).get("sha") != detail["head"]["sha"]:
            queued["pull_requests"].append({"pr": pr["number"], "url": pr["html_url"],
                "action": "HOLD", "reason": "pull_request_changed_during_read"})
            continue
        queued["pull_requests"].append(assess(current, files, checks, runs, pilot, name, base_sha))
    return queued


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", required=True, type=Path)
    args = cli.parse_args()
    policy = json.loads((ROOT / "policy/dependency-governance.json").read_text(encoding="utf-8-sig"))
    if policy.get("mode") != "observe":
        cli.error("only read-only observation is available in this pilot")
    result = {"observed_at": datetime.now(timezone.utc).isoformat(), "mode": policy["mode"],
              "repositories": [observe_repository(name, spec) for name, spec in policy["pilots"].items()]}
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for repo in result["repositories"]:
        print(f'{repo["repository"]} {repo["status"]} ({len(repo.get("pull_requests", []))} proposals)')
    return int(any(repo["status"] != "PASS" for repo in result["repositories"]))


if __name__ == "__main__":
    raise SystemExit(main())
