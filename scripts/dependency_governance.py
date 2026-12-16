"""Observe native dependency merge eligibility without executing PR content."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from urllib.parse import quote

from audit_portfolio import is_error
from dependency_change import SHA, classify, dependabot, dependency_proof, read
from governance_evidence import run_health

ROOT = Path(__file__).resolve().parents[1]
BAD_RESPONSE = (KeyError, TypeError, ValueError, IndexError, AttributeError, RecursionError)
HEALTHY = {"PASS", "PASS_AFTER_RETRY"}


def required_checks(rules, pilot):
    """Any change to enforced names, integration IDs or strictness needs review."""
    checks = {}
    for rule in rules:
        if rule.get("type") != "required_status_checks":
            continue
        params = rule.get("parameters") or {}
        if params.get("strict_required_status_checks_policy") is not True:
            return {}
        for item in params.get("required_status_checks", []):
            name, app = item.get("context"), item.get("integration_id")
            if not name or name in checks or app != pilot["requiredChecksAppId"]:
                return {}
            checks[name] = app
    return checks if set(checks) == set(pilot["requiredChecks"]) else {}


def ruleset_visibility(detail, pilot):
    """Match the owner-reviewed public revision even for negative observations.

    A revision match cannot prove that hidden bypass actors are absent.
    Only an explicit live response can satisfy positive admission.
    """
    pin = pilot["reviewedRuleset"]
    updated = datetime.fromisoformat(detail["updated_at"].replace("Z", "+00:00"))
    fields = ("id", "source", "target", "enforcement", "conditions", "rules")
    encoded = json.dumps({k: detail[k] for k in fields}, sort_keys=True, separators=(",", ":"))
    if (updated.tzinfo is None or updated != datetime.fromisoformat(pin["updatedAt"])
            or hashlib.sha256(encoded.encode()).hexdigest() != pin["sha256"]):
        raise ValueError("reviewed ruleset revision changed")
    if ("bypass_actors" in detail and detail["bypass_actors"] != []
            or "current_user_can_bypass" in detail and detail["current_user_can_bypass"] != "never"):
        raise ValueError("bypass actors or unknown bypass mode")
    return {"reviewed_version": pin["version"], "configuration_sha256": pin["sha256"],
            "no_bypass": True if "bypass_actors" in detail and "current_user_can_bypass" in detail else None,
            "actors_visible": "bypass_actors" in detail, "caller_visible": "current_user_can_bypass" in detail}


def protection(root, name, pilot):
    branch = quote(pilot["defaultBranch"], safe="")
    rules = read(f"{root}/rules/branches/{branch}?per_page=100", paginate=True)
    rid = pilot["rulesetId"]
    detail = read(f"{root}/rulesets/{rid}")
    types = {"deletion", "non_fast_forward", "pull_request", "required_status_checks"}
    if (not isinstance(rules, list) or len(rules) != len(types)
            or {r["type"] for r in rules} != types
            or any(r.get("ruleset_id") != rid or r.get("ruleset_source") != name for r in rules)
            or detail.get("id") != rid or detail.get("source") != name
            or detail.get("enforcement") != "active" or detail.get("target") != "branch"):
        raise ValueError("effective policy unavailable")
    expected = [{k: r[k] for k in ("type", "parameters") if k in r} for r in rules]
    if detail["rules"] != expected or not required_checks(rules, pilot):
        raise ValueError("required check drift")
    return {"id": rid, "updated_at": detail["updated_at"], "rules": expected,
            "checks": required_checks(rules, pilot),
            **ruleset_visibility(detail, pilot)}


def collection(path, key):
    result = read(path, paginate=True, collection=key)
    if is_error(result) or not result.get(key) or result["total_count"] != len(result[key]):
        raise ValueError("empty or incomplete check evidence")
    return result[key]


def native_ci(root, pilot, rev, branch, *, pull=False):
    """Use the latest actual workflow attempt and all required jobs on this SHA."""
    events = {"pull_request"} if pull else {"push", "workflow_dispatch"}
    path = f"{root}/actions/runs?head_sha={rev}&branch={quote(branch, safe='')}&per_page=100"
    keys = ("id", "html_url", "head_sha", "head_branch", "path", "conclusion", "status",
            "event", "run_attempt", "created_at")
    runs = [{k: r[k] for k in keys} for r in collection(path, "workflow_runs")
            if r["path"] == pilot["postMergeWorkflowPath"] and r["head_sha"] == rev
            and r["head_branch"] == branch and r["event"] in events]
    health = run_health(runs, rev)
    if health["status"] not in HEALTHY:
        return health
    last = health["latest"]
    attempt = f'{root}/actions/runs/{last["id"]}/attempts/{last["run_attempt"]}'
    jobs = collection(f"{attempt}/jobs?per_page=100", "jobs")
    verified = {}
    for name in pilot["requiredChecks"]:
        matches = [j for j in jobs if j["name"] == name]
        if len(matches) != 1:
            return {**health, "status": "BLOCKED"}
        job, = matches
        if (job["run_id"] != last["id"] or job["head_sha"] != rev or job["status"] != "completed"
                or job["conclusion"] != "success" or not job["html_url"]):
            return {**health, "status": "BLOCKED"}
        verified[name] = job["id"]
    return {**health, "jobs": verified}


def healthy(ci, rev, pilot, branch, events):
    last = ci.get("latest") or {}
    return (ci.get("status") in HEALTHY and last.get("head_sha") == rev
            and last.get("head_branch") == branch and last.get("event") in events
            and last.get("path") == pilot["postMergeWorkflowPath"]
            and last.get("status") == "completed" and last.get("conclusion") == "success"
            and bool(last.get("id")) and set(ci.get("jobs", {})) == set(pilot["requiredChecks"]))


def assess(pr, files, guard, runs, pilot, repository, base_sha, *, main_ci, pr_ci, proof, stable):
    head, base = pr["head"], pr["base"]
    sha = head["sha"]
    kind = classify(pr, files, pilot)
    result = {"pr": pr["number"], "url": pr.get("html_url"), "head_sha": sha,
              "base_sha": base.get("sha"), "category": kind, "changed_files": len(files),
              "action": "HOLD", "reason": f"policy_{kind}"}
    if pr.get("draft") is not False or pr.get("state") != "open":
        return {**result, "reason": "draft_or_closed"}
    if ((head.get("repo") or {}).get("full_name") != repository
            or (base.get("repo") or {}).get("full_name") != repository
            or base.get("ref") != pilot["defaultBranch"]):
        return {**result, "reason": "unexpected_repository_or_base"}
    if kind != "patch":
        return result
    if (not SHA.fullmatch(sha) or not SHA.fullmatch(base_sha) or sha == base_sha
            or not head.get("ref", "").startswith("dependabot/") or pr.get("commits") != 1
            or "auto_merge" not in pr or pr["auto_merge"] is not None
            or pr.get("changed_files") != len(files) or pr.get("mergeable") is not True
            or pr.get("mergeable_state") != "clean" or base.get("sha") != base_sha):
        return {**result, "reason": "mergeability_or_base_unconfirmed"}
    if not healthy(main_ci, base_sha, pilot, pilot["defaultBranch"], {"push", "workflow_dispatch"}):
        return {**result, "reason": "main_ci_unconfirmed"}
    checks = guard.get("checks") or {}
    if (guard.get("id") != pilot["rulesetId"] or guard.get("no_bypass") is not True
            or not checks or checks != {c: pilot["requiredChecksAppId"] for c in pilot["requiredChecks"]}
            or pilot.get("productionDeployment") is not False):
        return {**result, "reason": "unverified_rules_bypass_or_deployment"}
    if (not proof or proof.get("base") != base_sha or proof.get("head") != sha
            or proof.get("verified_bot_commit") is not True
            or proof.get("workflow_tree") != pilot["reviewedWorkflowTree"]
            or proof.get("new_blob") != files[0].get("sha")):
        return {**result, "reason": "unverified_change"}
    if stable is not True or not healthy(pr_ci, sha, pilot, head["ref"], {"pull_request"}):
        return {**result, "reason": "stale_observation_or_pr_ci"}
    current = {}
    for name, app in checks.items():
        matches = [item for item in runs if item.get("name") == name]
        if len(matches) != 1:
            return {**result, "reason": "missing_or_ambiguous_check"}
        check, = matches
        if (check.get("head_sha") != sha or (check.get("app") or {}).get("id") != app
                or check.get("id") != pr_ci["jobs"][name] or check.get("status") != "completed"
                or check.get("conclusion") != "success" or not check.get("html_url")):
            return {**result, "reason": "current_head_checks_pending_or_failed"}
        current[name] = {"id": check["id"], "url": check["html_url"], "app": app}
    return {**result, "action": "WOULD_ALLOW", "reason": "native_checks_passed",
            "proof": proof, "checks": current, "pr_ci": pr_ci["latest"],
            "main_run": main_ci["latest"]["id"], "ruleset_id": guard["id"]}

def baseline(name, pilot):
    root = f"repos/{name}"
    repo = read(root)
    branch = pilot["defaultBranch"]
    if (repo.get("full_name") != name or repo.get("private") is not False
            or repo.get("archived") is not False or repo.get("disabled") is not False
            or repo.get("default_branch") != branch or repo.get("has_pages") is not False
            or pilot["productionDeployment"] is not False):
        raise ValueError("repository or deployment boundary unknown")
    tip = read(f"{root}/branches/{quote(branch, safe='')}")
    rev = tip["commit"]["sha"]
    if tip["name"] != branch or tip.get("protected") is not True or not SHA.fullmatch(rev):
        raise ValueError("unconfirmed branch")
    guard = protection(root, name, pilot)
    ci = native_ci(root, pilot, rev, branch)
    return rev, guard, ci


def pr_evidence(root, pilot, pr):
    head = pr["head"]
    ci = native_ci(root, pilot, head["sha"], head["ref"], pull=True)
    checks = collection(f'{root}/commits/{head["sha"]}/check-runs?filter=latest&per_page=100',
                        "check_runs")
    keys = ("id", "name", "head_sha", "status", "conclusion", "html_url")
    return ci, sorted([{**{k: c[k] for k in keys}, "app": {"id": c["app"]["id"]}}
                       for c in checks if c["name"] in pilot["requiredChecks"]],
                      key=lambda c: c["id"])


def proposal(name, pilot, listing, initial):
    base, guard, main_ci = initial
    root = f"repos/{name}"
    path = f'{root}/pulls/{listing["number"]}'
    pr = read(path)
    files = read(f"{path}/files?per_page=100", paginate=True)
    if (not isinstance(files, list) or not files or len(files) != pr["changed_files"]
            or pr["number"] != listing["number"] or not dependabot(pr["user"])
            or listing["head"]["sha"] != pr["head"]["sha"]
            or listing["base"]["sha"] != pr["base"]["sha"]):
        raise ValueError("incomplete proposal")
    ci, runs, proof, stable = {}, [], None, False
    if (classify(pr, files, pilot) == "patch" and pr.get("draft") is False
            and pr["base"]["sha"] == base and SHA.fullmatch(pr["head"]["sha"])):
        proof = dependency_proof(root, pr, files, pilot, base)
        ci, runs = pr_evidence(root, pilot, pr)
        # Even a green snapshot expires. Repeat all mutable inputs, including job identities.
        stable = baseline(name, pilot) == initial and pr_evidence(root, pilot, pr) == (ci, runs)
    current = read(path)
    keys = ("number", "state", "draft", "title", "body", "commits", "changed_files", "auto_merge",
            "mergeable", "mergeable_state", "updated_at")
    if (any(pr.get(k) != current.get(k) for k in keys) or pr["user"] != current["user"]
            or any(pr[side][k] != current[side][k] for side in ("head", "base") for k in ("sha", "ref"))
            or any(pr[side]["repo"]["full_name"] != current[side]["repo"]["full_name"]
                   for side in ("head", "base"))):
        raise ValueError("proposal changed during read")
    return assess(current, files, guard, runs, pilot, name, base,
                  main_ci=main_ci, pr_ci=ci, proof=proof, stable=stable)


def observe_repository(name, pilot):
    queued = {"repository": name, "status": "BLOCKED", "pull_requests": []}
    try:
        initial = baseline(name, pilot)
        rev, guard, ci = initial
        queued.update(head_sha=rev, native_rules_confirmed=guard["no_bypass"] is True, protection=guard, main_ci=ci)
        pulls = read(f"repos/{name}/pulls?state=open&per_page=100", paginate=True)
        if not isinstance(pulls, list) or len({p["number"] for p in pulls}) != len(pulls):
            raise ValueError("invalid PR list")
        candidates = []
        for p in pulls:
            actor = p["user"]
            if not actor["id"] or not actor["login"] or p["state"] != "open":
                raise ValueError("invalid author or state")
            if actor["id"] == 49699333 or actor["login"] == "dependabot[bot]":
                candidates.append(p)
    except BAD_RESPONSE:
        return {**queued, "reason": "repository_rules_or_ci_unconfirmed"}
    queued["status"] = "PASS" if ci["status"] in HEALTHY and guard["no_bypass"] else "PARTIAL"
    for item in candidates:
        try:
            decision = proposal(name, pilot, item, initial)
        except BAD_RESPONSE:
            decision = {"pr": item["number"], "action": "HOLD", "reason": "incomplete_or_changed_evidence"}
            queued["status"] = "PARTIAL"
        if decision.get("category") == "patch" and decision["action"] != "WOULD_ALLOW":
            queued["status"] = "PARTIAL"
        queued["pull_requests"].append(decision)
    if queued["status"] != "PASS":
        for item in queued["pull_requests"]:
            if item["action"] == "WOULD_ALLOW":
                item.update(action="HOLD", reason="incomplete_repository_observation")
    # A redacted field is never a positive authority. A pinned, complete
    # observation can still conclusively reject an explicitly high-risk PR.
    if guard["no_bypass"] is None:
        queued["admission_status"] = "BLOCKED"
        queued["reason"] = "live_bypass_visibility_incomplete"
        denied = {"grouped", "workflow", "privileged", "security", "major", "minor", "toolchain"}
        if (ci["status"] in HEALTHY and queued["pull_requests"]
                and all(item.get("category") in denied and item["action"] == "HOLD"
                        for item in queued["pull_requests"])):
            queued["status"] = "HOLD_ONLY"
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
    return int(any(repo["status"] not in {"PASS", "HOLD_ONLY"} for repo in result["repositories"]))


if __name__ == "__main__":
    raise SystemExit(main())
