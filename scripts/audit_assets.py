#!/usr/bin/env python3
"""Full-account asset audit: branches, file trees, duplicates, sizes,
branch-classification helpers, recoverability and integrity checks.

Read-only. Public scope by default; private repositories are only included with
--include-private and their records are written to a separate file that must
never be committed or uploaded by a public workflow.

This extends, but does not replace, scripts/audit_portfolio.py (public-only
portfolio evidence). Run locally with an authenticated gh CLI for the full
account; in GitHub Actions the App token sees public repositories only.
"""
import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

try:
    from .audit_portfolio import api_error, gh_json, is_error
except ImportError:  # pragma: no cover - direct script execution
    from audit_portfolio import api_error, gh_json, is_error

LARGE_FILE_BYTES = 5 * 1024 * 1024
MAX_COMPARE = 200


def _now():
    return datetime.now(timezone.utc).isoformat()


def flatten(pages):
    """gh_json(paginate=True) never returns a list for /user/repos, but the
    installation endpoint returns list pages; normalize both shapes."""
    if isinstance(pages, list) and pages and all(isinstance(p, list) for p in pages):
        out = []
        for page in pages:
            out.extend(page)
        return out
    return pages


def enumerate_repositories(owner, include_private):
    query = f"user/repos?affiliation=owner&per_page=100&sort=full_name"
    repos = flatten(gh_json([query], paginate=True))
    if is_error(repos):
        repos = flatten(gh_json(["installation/repositories?per_page=100"], paginate=True))
        if is_error(repos):
            return repos
    if not isinstance(repos, list):
        return api_error("Unexpected repository listing shape", "INVALID_RESPONSE")
    out = []
    for repo in repos:
        if not isinstance(repo, dict) or "full_name" not in repo:
            return api_error("Repository record missing fields", "INVALID_RESPONSE")
        if repo.get("private") and not include_private:
            continue
        out.append(repo)
    return out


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


def default_tree(full_name, sha):
    tree = gh_json([f"repos/{full_name}/git/trees/{sha}?recursive=1"])
    if is_error(tree):
        return tree
    if not isinstance(tree, dict) or not isinstance(tree.get("tree"), list):
        return api_error("Tree response invalid", "INVALID_RESPONSE")
    if tree.get("truncated"):
        return api_error("Git tree truncated by GitHub; use a local mirror for exactness",
                         "INCOMPLETE_RESPONSE")
    return tree["tree"]


def analyze_tree(entries):
    files = [e for e in entries if e.get("type") == "blob"]
    by_sha = defaultdict(list)
    for e in files:
        if (e.get("size") or 0) > 0:
            by_sha[e["sha"]].append(e["path"])
    duplicates = [{"sha": sha, "size": None, "paths": paths}
                  for sha, paths in by_sha.items() if len(paths) > 1]
    total = sum(e.get("size") or 0 for e in files)
    large = sorted(({"path": e["path"], "size": e.get("size") or 0} for e in files
                    if (e.get("size") or 0) >= LARGE_FILE_BYTES),
                   key=lambda x: -x["size"])[:50]
    exts = Counter(Path(e["path"]).suffix.lower() or "<none>" for e in files)
    return {
        "file_count": len(files),
        "total_bytes": total,
        "duplicate_groups": duplicates,
        "large_files": large,
        "extensions": dict(exts.most_common(25)),
    }


def compare_branch(full_name, default_branch, branch):
    data = gh_json([f"repos/{full_name}/compare/{default_branch}...{branch}"])
    if is_error(data):
        return data
    total = data.get("total_commits")
    if type(total) is not int or total < 0:
        return api_error("Compare response invalid", "INVALID_RESPONSE")
    return {
        "status": data.get("status"),
        "ahead_by": data.get("ahead_by"),
        "behind_by": data.get("behind_by"),
        "total_commits": total,
        "merge_base_sha": (data.get("merge_base_commit") or {}).get("sha"),
    }


def classify_from_compare(compare, open_pr):
    """Auxiliary classification only; deletion always stays owner-gated."""
    if open_pr:
        return "ACTIVE_PR", "KEEP"
    if is_error(compare):
        return "BLOCKED", "BLOCKED"
    status = compare.get("status")
    if status == "identical":
        return "SUPERSEDED", "DELETE_CANDIDATE"
    if status == "behind":
        return "MERGED_ANCESTOR", "DELETE_CANDIDATE"
    if status in ("ahead", "diverged"):
        return "UNIQUE_FEATURE", "KEEP"
    return "BLOCKED", "BLOCKED"


def check_recoverability(name, mirror_dir, bundle_dir):
    if not mirror_dir and not bundle_dir:
        return {"status": "NOT_VERIFIED",
                "reason": "no local mirror/bundle directory supplied"}
    result = {"status": "VERIFIED", "mirror": None, "bundle": None}
    if mirror_dir:
        mirror = Path(mirror_dir) / f"{name}.git"
        result["mirror"] = {"path": str(mirror), "exists": mirror.is_dir()}
        if not mirror.is_dir():
            result["status"] = "MISSING"
    if bundle_dir:
        bundle = Path(bundle_dir) / f"{name}.bundle"
        result["bundle"] = {"path": str(bundle),
                            "exists": bundle.is_file(),
                            "bytes": bundle.stat().st_size if bundle.is_file() else 0}
        if not bundle.is_file() or bundle.stat().st_size == 0:
            result["status"] = "MISSING"
    return result


def audit_repository(repo, include_private, mirror_dir, bundle_dir, compare_budget):
    full_name = repo["full_name"]
    name = repo["name"]
    default_branch = repo.get("default_branch") or "main"
    record = {
        "repository": full_name, "private": bool(repo.get("private")),
        "archived": bool(repo.get("archived")), "default_branch": default_branch,
        "default_branch_sha": None, "errors": {}, "integrity": {},
    }
    branches = list_branches(full_name)
    if is_error(branches):
        record["errors"]["branches"] = branches
        return record
    record["branch_count"] = len(branches)
    default = next((b for b in branches if b["name"] == default_branch), None)
    if default is None:
        record["errors"]["default_branch"] = api_error(
            "Default branch missing from enumeration", "INVALID_RESPONSE")
        return record
    record["default_branch_sha"] = default["sha"]
    branches = [b for b in branches if b["name"] != default_branch]
    record["non_default_branch_count"] = len(branches)

    pulls = gh_json([f"repos/{full_name}/pulls?state=open&per_page=100"], paginate=True)
    open_heads = set()
    if is_error(pulls):
        record["errors"]["open_pulls"] = pulls
    else:
        open_heads = {(p.get("head") or {}).get("ref") for p in pulls}

    classification = []
    for branch in branches:
        if compare_budget[0] <= 0:
            classification.append({"branch": branch["name"], "sha": branch["sha"],
                                   "classification": "NOT_CHECKED", "decision": "NOT_VERIFIED"})
            continue
        compare_budget[0] -= 1
        cmp = compare_branch(full_name, default_branch, branch["name"])
        klass, decision = classify_from_compare(cmp, branch["name"] in open_heads)
        classification.append({"branch": branch["name"], "sha": branch["sha"],
                               "classification": klass, "decision": decision,
                               "compare": cmp if not is_error(cmp) else None,
                               "compare_error": cmp if is_error(cmp) else None})
    record["branches"] = classification
    record["classification_counts"] = dict(Counter(b["classification"] for b in classification))

    tree = default_tree(full_name, default["sha"])
    if is_error(tree):
        record["errors"]["tree"] = tree
    else:
        record["tree"] = analyze_tree(tree)

    record["recoverability"] = check_recoverability(name, mirror_dir, bundle_dir)
    record["integrity"] = {
        "branches_enumerated": record["branch_count"],
        "default_present": True,
        "tree_available": "tree" in record,
        "compare_checked": sum(1 for b in classification if b.get("compare")),
        "compare_budget_exhausted": compare_budget[0] <= 0,
        "read_failures": sorted(record["errors"]),
    }
    return record


def write_reports(output_dir, records, meta):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    public = [r for r in records if not r["private"]]
    private = [r for r in records if r["private"]]
    payload = {"meta": meta, "repositories": public}
    (output_dir / "assets-audit.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    private_path = None
    if private:
        private_path = output_dir / "assets-audit-private.json"
        private_path.write_text(
            json.dumps({"meta": {**meta, "scope": "PRIVATE_DO_NOT_PUBLISH"},
                        "repositories": private}, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
    lines = [
        "# Asset audit summary", "",
        f"Generated {meta['generated_at']}. Public repositories: {len(public)}. Private repositories excluded from this file: {len(private)}.",
        "", "| Repository | Branches (non-default) | Files | Bytes | Duplicate groups | Recoverability |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for r in sorted(public, key=lambda x: x["repository"].lower()):
        tree = r.get("tree") or {}
        lines.append(
            f"| {r['repository']} | {r.get('branch_count', '?')} ({r.get('non_default_branch_count', '?')}) "
            f"| {tree.get('file_count', 'n/a')} | {tree.get('total_bytes', 'n/a')} "
            f"| {len(tree.get('duplicate_groups', []))} | {r.get('recoverability', {}).get('status', '?')} |")
    failures = {r["repository"]: r["errors"] for r in records if r.get("errors")}
    lines += ["", f"Repositories with read failures: {len(failures)}."]
    for repo, errs in failures.items():
        lines.append(f"- {repo}: {', '.join(sorted(errs))}")
    (output_dir / "assets-summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"public": output_dir / "assets-audit.json",
            "private": private_path, "summary": output_dir / "assets-summary.md"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("evidence/assets"))
    parser.add_argument("--owner", default="styayur")
    parser.add_argument("--repo", action="append", default=[])
    parser.add_argument("--include-private", action="store_true")
    parser.add_argument("--mirror-dir", default="")
    parser.add_argument("--bundle-dir", default="")
    parser.add_argument("--max-compare", type=int, default=MAX_COMPARE)
    args = parser.parse_args(argv)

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
        record = audit_repository(repo, args.include_private, args.mirror_dir,
                                  args.bundle_dir, budget)
        records.append(record)
    meta = {
        "generated_at": _now(),
        "scope": "PUBLIC" if not args.include_private else "PUBLIC_AND_PRIVATE",
        "owner": args.owner,
        "repositories_audited": len(records),
        "repositories_with_read_failures": sum(1 for r in records if r.get("errors")),
        "compare_budget": args.max_compare,
        "compare_budget_exhausted": budget[0] <= 0,
        "note": "Auxiliary classification only; remote branch deletion requires owner authorization.",
    }
    paths = write_reports(args.output_dir, records, meta)
    print(json.dumps({"meta": meta, "outputs": {k: str(v) for k, v in paths.items() if v}}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
