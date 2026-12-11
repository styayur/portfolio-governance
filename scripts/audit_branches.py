#!/usr/bin/env python3
"""Read-only branch lifecycle audit for the styayur portfolio.

Implements the "one repository, one long-lived branch: main" policy as a pure
read-only report. It never deletes, moves or creates a branch, and it never
enables automation that could: the age thresholds only produce review flags.

Public scope by default; private repositories are only included with
--include-private and their records are written to a separate file that must
never be committed or uploaded by a public workflow.

This extends, but does not replace, scripts/audit_portfolio.py (public-only
portfolio evidence) and scripts/audit_assets.py (file-tree assets), which it
reuses for repository enumeration.
"""
import argparse
import fnmatch
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

try:
    from .audit_assets import enumerate_repositories
    from .audit_portfolio import api_error, gh_json, is_error, OWNER
except ImportError:  # pragma: no cover - direct script execution
    from audit_assets import enumerate_repositories
    from audit_portfolio import api_error, gh_json, is_error, OWNER

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_POLICY = ROOT / "policy" / "branch-lifecycle.json"

# Review-only thresholds in days; nothing here authorises an automatic delete.
DEFAULT_THRESHOLDS = {
    "link_notice": 1, "observe": 7, "justify": 14, "mandatory_review": 30,
}
EXEMPT_CLASSIFICATIONS = {
    "OPEN_PR", "DEPLOYMENT", "HISTORICAL_ARCHIVED", "KEEP_EXCEPTION",
}


def _now():
    return datetime.now(timezone.utc).isoformat()


def load_policy(path):
    policy = {"thresholds_days": dict(DEFAULT_THRESHOLDS), "exceptions": []}
    path = Path(path)
    if not path.is_file():
        return policy
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data.get("thresholds_days"), dict):
        for key, value in data["thresholds_days"].items():
            if key in policy["thresholds_days"] and type(value) is int and value > 0:
                policy["thresholds_days"][key] = value
    if isinstance(data.get("exceptions"), list):
        policy["exceptions"] = [row for row in data["exceptions"]
                                if isinstance(row, dict) and row.get("repository") and row.get("branch")]
    return policy


def find_exception(policy, full_name, branch):
    for row in policy["exceptions"]:
        if row["repository"] == full_name and row["branch"] == branch:
            return {"reason": row.get("reason"), "end_condition": row.get("end_condition"),
                    "kind": row.get("kind", "EXCEPTION")}
    return None


def stale_flag(age_days, thresholds):
    if age_days is None:
        return "UNKNOWN"
    for name in ("mandatory_review", "justify", "observe", "link_notice"):
        if age_days > thresholds[name]:
            return name.upper()
    return "OK"


def fn_match(pattern, branch, default):
    ref = "refs/heads/" + branch
    if pattern == "~DEFAULT_BRANCH":
        pattern = "refs/heads/" + default
    elif pattern == "~ALL":
        pattern = "**"
    if pattern == "**":
        return True
    if fnmatch.fnmatchcase(ref, pattern):
        return True
    return not pattern.startswith("refs/") and fnmatch.fnmatchcase(branch, pattern)


def list_branches(full_name):
    data = gh_json([f"repos/{full_name}/branches?per_page=100"], paginate=True)
    if is_error(data):
        return data
    records = []
    for branch in data:
        if not isinstance(branch, dict) or not isinstance(branch.get("commit"), dict):
            return api_error("Branch record missing commit", "INVALID_RESPONSE")
        sha = branch["commit"].get("sha")
        if not isinstance(sha, str) or len(sha) != 40:
            return api_error("Branch commit sha invalid", "INVALID_RESPONSE")
        records.append({"name": branch["name"], "sha": sha,
                        "protected": bool(branch.get("protected"))})
    return records


def compare_branch(full_name, default_branch, branch):
    data = gh_json([f"repos/{full_name}/compare/{default_branch}...{branch}"])
    if is_error(data):
        return data
    total = data.get("total_commits")
    if type(total) is not int or total < 0:
        return api_error("Compare response invalid", "INVALID_RESPONSE")
    return {"status": data.get("status"), "ahead_by": data.get("ahead_by"),
            "behind_by": data.get("behind_by"), "total_commits": total}


def commit_age(full_name, sha):
    data = gh_json([f"repos/{full_name}/commits/{sha}"])
    if is_error(data):
        return None
    stamp = ((data.get("commit") or {}).get("committer") or {}).get("date")
    if not isinstance(stamp, str):
        return None
    try:
        when = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return None
    return round((datetime.now(timezone.utc) - when).total_seconds() / 86400, 1)


def closed_head_pr(full_name, branch):
    data = gh_json([f"repos/{full_name}/pulls?state=closed&head={OWNER}:{branch}&per_page=10"],
                   paginate=True)
    if is_error(data) or not isinstance(data, list) or not data:
        return None
    latest = sorted(data, key=lambda row: (row.get("closed_at") or "", row.get("number") or 0))[-1]
    return {"number": latest.get("number"), "merged": bool(latest.get("merged_at")),
            "closed_at": latest.get("closed_at")}


def deployment_patterns(full_name):
    envs = gh_json([f"repos/{full_name}/environments"])
    patterns = []
    errors = []
    if is_error(envs):
        return patterns, [envs]
    for env in envs.get("environments", []):
        policy = env.get("deployment_branch_policy") or {}
        if not policy.get("custom_branch_policies"):
            continue
        listing = gh_json([f"repos/{full_name}/environments/{env['name']}/deployment-branch-policies"])
        if is_error(listing):
            errors.append(listing)
            continue
        patterns.extend((env["name"], row.get("name")) for row in listing.get("branch_policies", []))
    return patterns, errors


def workflow_references(full_name, default_branch, default_sha, branches):
    """Map branch name -> workflow paths that mention it on the default branch."""
    tree = gh_json([f"repos/{full_name}/git/trees/{default_sha}?recursive=1"])
    if is_error(tree):
        return {}, [tree]
    if tree.get("truncated"):
        return {}, [api_error("Default tree truncated; workflow references not verified",
                              "INCOMPLETE_RESPONSE")]
    hits = {}
    errors = []
    for entry in tree.get("tree", []):
        path = entry.get("path") or ""
        if entry.get("type") != "blob" or not path.startswith(".github/workflows/"):
            continue
        if not (path.endswith(".yml") or path.endswith(".yaml")):
            continue
        source = gh_json([f"repos/{full_name}/contents/{path}?ref={default_branch}"])
        if is_error(source):
            errors.append(source)
            continue
        try:
            import base64
            text = base64.b64decode("".join(source["content"].split()), validate=True).decode("utf-8")
        except (KeyError, ValueError, TypeError, UnicodeError):
            errors.append(api_error(f"Invalid workflow source {path}", "INVALID_RESPONSE"))
            continue
        for branch in branches:
            if branch in text:
                hits.setdefault(branch, []).append(path)
    return hits, errors


def classify_branch(branch, compare, open_pr, pages_source, env_match, workflow_hits,
                    exception, archived):
    if archived:
        return "HISTORICAL_ARCHIVED", "KEEP_FROZEN", "archived repository is frozen"
    if exception:
        return "KEEP_EXCEPTION", "KEEP_EXCEPTION", exception.get("reason") or "registered exception"
    if open_pr:
        return "OPEN_PR", "KEEP_TEMPORARY", "branch backs an open pull request"
    if pages_source:
        return "DEPLOYMENT", "KEEP_DEPLOYMENT", "GitHub Pages source branch"
    if env_match:
        return "DEPLOYMENT", "KEEP_DEPLOYMENT", "matches an environment branch policy"
    if workflow_hits:
        return "WORKFLOW_REFERENCED", "REVIEW", "named by default-branch workflow/config"
    if is_error(compare):
        return "BLOCKED", "NOT_VERIFIED", "containment comparison failed"
    status = compare.get("status")
    if status in ("identical", "behind"):
        return "MERGED_RESIDUAL", "DELETE_CANDIDATE_AFTER_APPROVAL", "content already in main"
    if status in ("ahead", "diverged"):
        return "UNLINKED", "REVIEW", "unique commits without an open pull request"
    return "BLOCKED", "NOT_VERIFIED", "unknown comparison status"


def audit_repository(repo, policy, compare_budget):
    full_name = repo["full_name"]
    meta = gh_json([f"repos/{full_name}"])
    if not is_error(meta):
        repo = {**repo, **{key: meta.get(key) for key in (
            "archived", "private", "default_branch", "delete_branch_on_merge")}}
    default_branch = repo.get("default_branch") or "main"
    record = {
        "repository": full_name, "private": bool(repo.get("private")),
        "archived": bool(repo.get("archived")),
        "delete_branch_on_merge": repo.get("delete_branch_on_merge"),
        "default_branch": default_branch, "default_branch_sha": None,
        "errors": {}, "branches": [],
    }
    if is_error(meta):
        record["errors"]["repository"] = meta
    branches = list_branches(full_name)
    if is_error(branches):
        record["errors"]["branches"] = branches
        return record
    default = next((b for b in branches if b["name"] == default_branch), None)
    if default is None:
        record["errors"]["default_branch"] = api_error(
            "Default branch missing from enumeration", "INVALID_RESPONSE")
        return record
    record["default_branch_sha"] = default["sha"]
    others = [b for b in branches if b["name"] != default_branch]
    record["non_default_branch_count"] = len(others)

    pulls = gh_json([f"repos/{full_name}/pulls?state=open&per_page=100"], paginate=True)
    open_by_head = {}
    if is_error(pulls):
        record["errors"]["open_pulls"] = pulls
    else:
        open_by_head = {(p.get("head") or {}).get("ref"): p for p in pulls}

    pages = gh_json([f"repos/{full_name}/pages"], paginate=False)
    pages_branch = None
    if not is_error(pages):
        pages_branch = (pages.get("source") or {}).get("branch")
    elif pages.get("_category") != "NOT_FOUND":
        record["errors"]["pages"] = pages

    patterns, env_errors = deployment_patterns(full_name)
    for error in env_errors:
        record["errors"].setdefault("environments", error)
    wf_hits, wf_errors = workflow_references(
        full_name, default_branch, default["sha"], [b["name"] for b in others])
    for error in wf_errors:
        record["errors"].setdefault("workflows", error)

    counts = Counter()
    for branch in others:
        name = branch["name"]
        if compare_budget[0] <= 0:
            compare = api_error("Compare budget exhausted", "BUDGET")
        else:
            compare_budget[0] -= 1
            compare = compare_branch(full_name, default_branch, name)
        open_pr = open_by_head.get(name)
        env_match = [f"{env}:{pattern}" for env, pattern in patterns
                     if pattern and fn_match(pattern, name, default_branch)]
        exception = find_exception(policy, full_name, name)
        klass, decision, reason = classify_branch(
            name, compare, open_pr, pages_branch == name, env_match,
            wf_hits.get(name), exception, record["archived"])
        closed = None
        if klass in ("UNLINKED", "REVIEW") and not is_error(compare) and \
                compare.get("status") in ("ahead", "diverged"):
            closed = closed_head_pr(full_name, name)
            if closed and not closed["merged"]:
                klass, decision, reason = ("CLOSED_UNMERGED", "REVIEW",
                                           "closed pull request left unique commits")
        age = commit_age(full_name, branch["sha"])
        flag = stale_flag(age, policy["thresholds_days"])
        if klass in EXEMPT_CLASSIFICATIONS:
            flag = "EXEMPT"
        counts[klass] += 1
        record["branches"].append({
            "branch": name, "sha": branch["sha"], "protected": branch["protected"],
            "classification": klass, "decision": decision, "reason": reason,
            "open_pr": {"number": open_pr.get("number"), "draft": open_pr.get("draft"),
                        "base": (open_pr.get("base") or {}).get("ref")} if open_pr else None,
            "closed_pr": closed,
            "pages_source": pages_branch == name,
            "environment_policies": env_match,
            "workflow_references": wf_hits.get(name, []),
            "last_commit_age_days": age, "review_flag": flag,
            "exception": exception,
            "end_condition": (exception or {}).get("end_condition") or (
                "pull request merged or closed" if open_pr else None),
        })
    record["classification_counts"] = dict(sorted(counts.items()))
    return record


def write_reports(output_dir, records, meta):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    public = [r for r in records if not r["private"]]
    private = [r for r in records if r["private"]]
    (output_dir / "branch-audit.json").write_text(
        json.dumps({"meta": meta, "repositories": public}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    private_path = None
    if private:
        private_path = output_dir / "branch-audit-private.json"
        private_path.write_text(
            json.dumps({"meta": {**meta, "scope": "PRIVATE_DO_NOT_PUBLISH"},
                        "repositories": private}, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
    totals = Counter()
    for record in public:
        totals.update(record.get("classification_counts") or {})
    lines = [
        "# Branch lifecycle audit", "",
        f"Generated {meta['generated_at']}. Public repositories audited: {len(public)}. "
        f"Private repositories excluded from this file: {len(private)}.",
        "",
        "Review-only report: age thresholds flag branches for review; nothing is deleted "
        "and no deletion automation exists.",
        "",
        "## Classification totals (public)", "",
        "| Classification | Branches |", "| --- | --- |",
    ]
    for klass, count in sorted(totals.items()):
        lines.append(f"| {klass} | {count} |")
    lines += ["", "## Review queue", "",
              "| Repository | Branch | Classification | Age (days) | Flag | Reason |",
              "| --- | --- | --- | --- | --- | --- |"]
    for record in sorted(public, key=lambda r: r["repository"].lower()):
        for branch in record["branches"]:
            if branch["review_flag"] in ("EXEMPT", "OK", "UNKNOWN"):
                continue
            lines.append(
                f"| {record['repository']} | {branch['branch']} | {branch['classification']} "
                f"| {branch['last_commit_age_days']} | {branch['review_flag']} | {branch['reason']} |")
    gaps = [r["repository"] for r in public
            if r.get("delete_branch_on_merge") is False and not r["archived"]]
    lines += ["", f"Repositories with delete_branch_on_merge disabled: {len(gaps)}."]
    for repository in gaps:
        lines.append(f"- {repository}")
    failures = {r["repository"]: sorted(r["errors"]) for r in records if r.get("errors")}
    lines += ["", f"Repositories with read failures: {len(failures)}."]
    for repository, names in failures.items():
        lines.append(f"- {repository}: {', '.join(names)}")
    (output_dir / "branch-lifecycle-summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"public": output_dir / "branch-audit.json", "private": private_path,
            "summary": output_dir / "branch-lifecycle-summary.md"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("evidence/branches"))
    parser.add_argument("--owner", default=OWNER)
    parser.add_argument("--repo", action="append", default=[])
    parser.add_argument("--include-private", action="store_true")
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument("--max-compare", type=int, default=250)
    args = parser.parse_args(argv)

    policy = load_policy(args.policy)
    repos = enumerate_repositories(args.owner, args.include_private)
    if is_error(repos):
        print(json.dumps({"fatal": repos}, indent=2))
        return 2
    if args.repo:
        wanted = set(args.repo)
        repos = [r for r in repos if r["full_name"] in wanted or r["name"] in wanted]
    budget = [max(0, args.max_compare)]
    records = []
    for repo in sorted(repos, key=lambda r: r["full_name"].lower()):
        records.append(audit_repository(repo, policy, budget))
        print(f"audited {repo['full_name']}", flush=True)
    meta = {
        "generated_at": _now(),
        "scope": "PUBLIC" if not args.include_private else "PUBLIC_AND_PRIVATE",
        "owner": args.owner,
        "repositories_audited": len(records),
        "repositories_with_read_failures": sum(1 for r in records if r.get("errors")),
        "thresholds_days": policy["thresholds_days"],
        "exceptions_registered": len(policy["exceptions"]),
        "compare_budget": args.max_compare,
        "compare_budget_exhausted": budget[0] <= 0,
        "status": "PARTIAL" if any(r.get("errors") for r in records) else "COMPLETE",
        "note": "Read-only lifecycle review; branch deletion always requires owner authorization.",
    }
    paths = write_reports(args.output_dir, records, meta)
    print(json.dumps({"meta": meta, "outputs": {k: str(v) for k, v in paths.items() if v}}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
