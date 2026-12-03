#!/usr/bin/env python3
"""Collect public portfolio evidence using read-only GitHub API requests."""

import argparse
import base64
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import quote, urlencode


OWNER = "styayur"
EXCLUDED_REPOSITORY = "styayur/site"
ROOT = Path(__file__).resolve().parents[1]
DOCUMENT_PATHS = (
    "AGENTS.md", "SECURITY.md", "CONTRIBUTING.md", "README.md",
    ".github/PULL_REQUEST_TEMPLATE.md", ".github/ISSUE_TEMPLATE/config.yml",
)
CODEQL_ACTION = re.compile(
    r"""^\s*(?:-\s*)?uses\s*:\s*['"]?github/codeql-action/(?:init|analyze)@""",
    re.IGNORECASE | re.MULTILINE,
)
LANGUAGE_ALIASES = {
    "javascript": "javascript-typescript", "typescript": "javascript-typescript",
    "java": "java-kotlin", "kotlin": "java-kotlin", "cpp": "c-cpp", "c": "c-cpp",
}
REPOSITORY_LANGUAGES = {
    "C": "c-cpp", "C++": "c-cpp", "C#": "csharp", "Go": "go",
    "Java": "java-kotlin", "Kotlin": "java-kotlin",
    "JavaScript": "javascript-typescript", "TypeScript": "javascript-typescript",
    "Python": "python", "Ruby": "ruby", "Rust": "rust", "Swift": "swift",
}


def api_error(message, category, exit_code=None, http_status=None):
    return {
        "_error": message, "_category": category,
        "_status": exit_code, "_http_status": http_status,
    }


def is_error(value):
    return isinstance(value, dict) and "_error" in value


def has_fields(record, fields):
    return isinstance(record, dict) and all(
        field in record and isinstance(record[field], kind) for field, kind in fields.items()
    )


def classify_error(message, http_status=None):
    text = message.casefold()
    if http_status == 429 or "rate limit" in text or "abuse detection" in text:
        return "RATE_LIMIT"
    if http_status == 401 or "bad credentials" in text or "gh auth login" in text:
        return "AUTHENTICATION"
    if any(phrase in text for phrase in (
        "code scanning is not enabled", "code scanning is disabled",
        "secret scanning is not enabled", "secret scanning is disabled",
        "dependabot alerts are disabled", "dependabot alerts are not enabled",
        "advanced security must be enabled",
    )):
        return "DISABLED"
    if http_status == 403 or any(phrase in text for phrase in (
        "resource not accessible", "forbidden", "insufficient", "requires authentication",
    )):
        return "PERMISSION"
    if http_status == 404:
        return "NOT_FOUND"
    if http_status and http_status >= 500:
        return "SERVICE"
    return "API" if http_status else "TRANSPORT"


def parse_json_pages(text):
    decoder = json.JSONDecoder()
    remaining = text.strip()
    pages = []
    while remaining:
        page, end = decoder.raw_decode(remaining)
        pages.append(page)
        remaining = remaining[end:].lstrip()
    if not pages:
        raise ValueError("GitHub returned an empty response body")
    return pages


def run_gh(args):
    try:
        result = subprocess.run(
            ["gh", "api", *args], text=True, encoding="utf-8",
            capture_output=True, timeout=60,
        )
    except subprocess.TimeoutExpired:
        return api_error("GitHub API request timed out", "TIMEOUT")
    except OSError as exc:
        return api_error(str(exc), "TRANSPORT")
    if result.returncode:
        message = result.stderr.strip()
        http_status = None
        try:
            body = json.loads(result.stdout)
            if isinstance(body, dict):
                if isinstance(body.get("message"), str):
                    message = body["message"] or message
                status = str(body.get("status", ""))
                if status.isdigit():
                    http_status = int(status)
        except ValueError:
            pass
        match = re.search(r"\bHTTP (\d{3})\b", result.stderr)
        if match:
            http_status = int(match.group(1))
        message = message or "GitHub API command failed"
        return api_error(
            message, classify_error(message, http_status), result.returncode, http_status,
        )
    try:
        return parse_json_pages(result.stdout)
    except ValueError as exc:
        return api_error(f"Invalid GitHub JSON response: {exc}", "INVALID_RESPONSE")


def gh_json(args, paginate=False, collection=None):
    pages = run_gh([*args, *(["--paginate"] if paginate else [])])
    if is_error(pages):
        return pages
    if not paginate:
        if len(pages) != 1 or not isinstance(pages[0], dict):
            return api_error("Expected one GitHub JSON object", "INVALID_RESPONSE")
        return pages[0]
    records = []
    for page in pages:
        if collection and not isinstance(page, dict):
            return api_error("Expected a GitHub collection object", "INVALID_RESPONSE")
        values = page.get(collection) if collection else page
        if not isinstance(values, list) or any(not isinstance(row, dict) for row in values):
            return api_error("Expected a complete GitHub collection", "INVALID_RESPONSE")
        records.extend(values)
    if collection:
        totals = [page.get("total_count") for page in pages]
        if any(type(total) is not int or total < 0 for total in totals):
            return api_error("Invalid GitHub collection total", "INVALID_RESPONSE")
        if any(total != len(records) for total in totals):
            return api_error("GitHub collection totals do not match its pages", "INCOMPLETE_RESPONSE")
        ids = [row.get("id") for row in records]
        if any(type(identifier) is not int for identifier in ids):
            return api_error("GitHub collection IDs are invalid", "INVALID_RESPONSE")
        if len(set(ids)) != len(ids):
            return api_error("GitHub collection repeated records across pages", "INCOMPLETE_RESPONSE")
        return {**pages[0], collection: records}
    return records


def gh_graphql(query, variables):
    args = ["graphql", "-f", f"query={query}"]
    for key, value in variables.items():
        args.extend(["-f", f"{key}={value}"])
    response = gh_json(args)
    if is_error(response):
        return response
    if response.get("errors"):
        message = json.dumps(response["errors"], ensure_ascii=False)
        category = classify_error(message)
        return api_error(message, "GRAPHQL" if category == "TRANSPORT" else category)
    data = response.get("data")
    if not isinstance(data, dict) or not isinstance(data.get("repository"), dict):
        return api_error("GraphQL repository data is unavailable", "INVALID_RESPONSE")
    return response


def count_or_error(value):
    if isinstance(value, list) and all(isinstance(row, dict) for row in value):
        return {"status": "OK", "count": len(value)}
    error = value if is_error(value) else api_error("Expected a list", "INVALID_RESPONSE")
    return {
        "status": "ERROR", "error": error["_error"],
        "error_category": error["_category"], "http_status": error["_http_status"],
        "exit_code": error["_status"],
    }


def endpoint(repository, suffix):
    return f"repos/{repository}{suffix}"


def public_repository(repository):
    return (
        repository.get("private") is False
        and repository.get("visibility", "").casefold() == "public"
        and repository.get("full_name", "").casefold().startswith(f"{OWNER}/")
        and repository.get("full_name", "").casefold() != EXCLUDED_REPOSITORY
    )


def latest_by(records, key, timestamp):
    latest = {}
    for record in sorted(records, key=lambda row: (
        row.get(timestamp) or row.get("created_at") or "", row["id"],
    )):
        latest[key(record)] = record
    return list(latest.values())


def analysis_group(analysis):
    return (
        analysis["analysis_key"], analysis.get("category"), analysis["environment"],
    )


def analysis_language(analysis):
    try:
        environment = json.loads(analysis.get("environment") or "{}")
    except ValueError:
        environment = {}
    language = environment.get("language") if isinstance(environment, dict) else None
    if not language:
        match = re.search(r"(?:^|/)language:([^/]+)", analysis.get("category") or "")
        language = match.group(1) if match else None
    # These fixed categories predate the language matrix in self-governance.yml.
    if not language and analysis.get("category") in {"governance-python", "governance-actions"}:
        language = analysis["category"].removeprefix("governance-")
    if not isinstance(language, str):
        return None
    return LANGUAGE_ALIASES.get(language, language)


def codeql_coverage(sha, branch, evidence):
    ref = f"refs/heads/{branch}"
    analyses = evidence["codeql_analyses"]
    setup = evidence["codeql_default_setup"]
    workflows = evidence["workflows"]
    runs = evidence["codeql_runs"]
    sources = evidence["workflow_sources"]
    languages = evidence["repository_languages"]
    errors = {
        key: value for key, value in {
            "branch": evidence["branch"], "codeql_analyses": analyses, "codeql_default_setup": setup,
            "workflows": workflows, "codeql_runs": runs, "actions_permissions": evidence["actions_permissions"],
            "repository_languages": languages,
            **sources,
        }.items() if is_error(value)
    }
    history = []
    if isinstance(analyses, list):
        for analysis in analyses:
            if not has_fields(analysis, {
                "id": int, "error": str, "created_at": str, "commit_sha": str,
                "ref": str, "tool": dict, "analysis_key": str, "environment": str,
            }) or not has_fields(analysis["tool"], {"name": str}) or not isinstance(
                analysis.get("category"), (str, type(None)),
            ):
                errors["codeql_analyses"] = api_error("Incomplete analysis record", "INVALID_RESPONSE")
                continue
            if analysis["ref"] == ref and analysis["tool"].get("name") == "CodeQL":
                history.append(analysis)
    analysis_paths = {row.get("analysis_key", "").split(":", 1)[0] for row in history}
    codeql_workflows = [
        workflow for workflow in workflows.get("workflows", [])
        if (
            "codeql" in f"{workflow.get('name')} {workflow.get('path')}".casefold()
            or workflow.get("path") in analysis_paths
            or sources.get(workflow.get("path"), {}).get("uses_codeql") is True
        )
    ]
    workflow_ids = {workflow["id"] for workflow in codeql_workflows}
    active_paths = {
        workflow["path"] for workflow in codeql_workflows if workflow["state"] == "active"
    }
    current = latest_by(
        [analysis for analysis in history if analysis["commit_sha"] == sha],
        analysis_group, "created_at",
    )
    current_runs = latest_by(
        [
            run for run in runs.get("workflow_runs", [])
            if run.get("workflow_id") in workflow_ids and run.get("head_sha") == sha
            and run.get("head_branch") == branch
            and run.get("event") not in {"pull_request", "pull_request_target"}
        ],
        lambda run: run["workflow_id"], "run_started_at",
    )
    configured_languages = [
        LANGUAGE_ALIASES.get(language, language) for language in setup.get("languages", [])
    ] if setup.get("state") == "configured" else []
    detected_languages = {
        REPOSITORY_LANGUAGES[language] for language in languages if language in REPOSITORY_LANGUAGES
    }
    if any(
        workflow["path"].startswith(".github/workflows/")
        and workflow["state"] != "deleted"
        for workflow in workflows.get("workflows", [])
    ):
        detected_languages.add("actions")
    expected_languages = sorted(set(configured_languages) | detected_languages)
    observed_languages = {
        analysis_language(analysis) for analysis in current if not analysis["error"]
    } - {None}
    missing_languages = sorted(set(expected_languages) - observed_languages)
    unidentified = [analysis["id"] for analysis in current if analysis_language(analysis) is None]
    language_status = "COMPLETE"
    if missing_languages:
        language_status = "PARTIAL" if observed_languages else "MISSING"
    analysis_count_known = bool(sha) and "codeql_analyses" not in errors
    if unidentified or not analysis_count_known or any(
        key in errors for key in ("branch", "repository_languages", "workflows", "codeql_default_setup")
    ):
        language_status = "UNKNOWN"
    result = {
        "status": "MISSING", "reason": "CURRENT_COMMIT_ANALYSIS_MISSING",
        "commit_sha": sha, "ref": ref,
        "current_analysis_count": len(current) if analysis_count_known else None,
        "successful_analysis_count": (
            sum(not analysis["error"] for analysis in current) if analysis_count_known else None
        ),
        "expected_languages": expected_languages, "missing_languages": missing_languages,
        "language_coverage": {
            "status": language_status, "detected": sorted(detected_languages),
            "configured": sorted(configured_languages), "analyzed": sorted(observed_languages),
            "missing": missing_languages, "unidentified_analysis_ids": unidentified,
        },
        "analyses": current, "workflow_runs": current_runs,
        "default_setup": setup, "errors": errors,
    }
    failed_runs = [
        run for run in current_runs if run.get("conclusion") in {
            "failure", "cancelled", "timed_out", "action_required", "startup_failure", "stale",
        }
    ]
    if not sha:
        status = "PERMISSION" if evidence["branch"].get("_category") in {
            "PERMISSION", "AUTHENTICATION",
        } else "ERROR"
        result.update(status=status, reason="DEFAULT_BRANCH_SHA_UNAVAILABLE")
    elif any(analysis["error"] for analysis in current) or failed_runs:
        result.update(status="FAILED", reason="CURRENT_COMMIT_ANALYSIS_OR_WORKFLOW_FAILED")
    elif errors and {error["_category"] for error in errors.values()} != {"DISABLED"}:
        categories = {error["_category"] for error in errors.values()}
        status = "PERMISSION" if categories & {"PERMISSION", "AUTHENTICATION"} else "ERROR"
        result.update(status=status, reason="API_EVIDENCE_UNAVAILABLE")
    elif any(run.get("status") != "completed" for run in current_runs):
        result.update(status="PENDING", reason="CURRENT_COMMIT_SCAN_PENDING")
    elif not expected_languages and not codeql_workflows and not history:
        result.update(status="NOT_APPLICABLE", reason="NO_SUPPORTED_LANGUAGES_OR_WORKFLOWS")
        result["language_coverage"]["status"] = "NOT_APPLICABLE"
    elif errors:
        result.update(status="DISABLED", reason="API_REPORTS_SCANNING_DISABLED")
    elif evidence["actions_permissions"].get("enabled") is False:
        result.update(status="DISABLED", reason="ACTIONS_DISABLED")
    elif setup.get("state") == "not-configured" and not active_paths:
        result.update(status="DISABLED", reason="CODEQL_NOT_CONFIGURED")
    elif any(run.get("conclusion") != "success" for run in current_runs):
        result.update(reason="CURRENT_COMMIT_SCAN_NOT_SUCCESSFUL")
    elif any(
        run["path"].startswith(".github/workflows/")
        and not any(
            analysis["analysis_key"].split(":", 1)[0] == run["path"].split("@", 1)[0]
            and analysis["created_at"] >= (run.get("run_started_at") or run["created_at"])
            for analysis in current
        )
        for run in current_runs
    ) or any(
        analysis["analysis_key"].split(":", 1)[0] == run["path"].split("@", 1)[0]
        and analysis["created_at"] < (run.get("run_started_at") or run["created_at"])
        for analysis in current for run in current_runs
    ):
        result.update(reason="LATEST_RUN_ANALYSIS_MISSING")
    elif current and missing_languages:
        result.update(reason="PARTIAL_LANGUAGE_COVERAGE")
    elif current and not unidentified:
        result.update(status="SUCCESS", reason="CURRENT_COMMIT_ANALYSES_SUCCEEDED")
    return result


def audit_repository(repository):
    name = repository["full_name"]
    branch = repository.get("default_branch") or "main"
    evidence = {}

    def read(key, suffix, paginate=False, collection=None, required=None):
        response = gh_json([endpoint(name, suffix)], paginate=paginate, collection=collection)
        if not is_error(response):
            rows = response.get(collection, []) if collection else response
            rows = rows if isinstance(rows, list) else [rows]
            if any(not has_fields(row, required or {}) for row in rows):
                response = api_error(f"Incomplete {key} response", "INVALID_RESPONSE")
        evidence[key] = response
        return response

    branch_path = f"/branches/{quote(branch, safe='')}"
    branch_data = read("branch", branch_path, required={"commit": dict})
    commit = branch_data.get("commit")
    sha = commit.get("sha") if isinstance(commit, dict) else None
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha):
        sha = None
        if not is_error(branch_data):
            evidence["branch"] = api_error("Default branch SHA is unavailable", "INVALID_RESPONSE")
    pulls = read("pulls", "/pulls?state=open&per_page=100", True)
    issues = read("issues", "/issues?state=open&per_page=100", True)
    workflows = read(
        "workflows", "/actions/workflows?per_page=100", True, "workflows",
        required={"id": int, "path": str, "state": str},
    )
    rulesets = read("rulesets", "/rulesets?includes_parents=true&per_page=100", True)
    labels = read("labels", "/labels?per_page=100", True, required={"name": str})
    releases = read("releases", "/releases?per_page=100", True, required={"assets": list})
    tags = read("tags", "/tags?per_page=100", True)
    protection = read("protection", f"{branch_path}/protection")
    actions_perms = read("actions_permissions", "/actions/permissions", required={"enabled": bool})
    languages = read("repository_languages", "/languages")
    if not is_error(languages) and any(
        type(size) is not int or size < 0 for size in languages.values()
    ):
        evidence["repository_languages"] = api_error("Invalid repository language data", "INVALID_RESPONSE")
    community = read("community", "/community/profile", required={"health_percentage": int})
    dependabot = read("dependabot", "/dependabot/alerts?state=open&per_page=100", True)
    secret_scanning = read("secret_scanning", "/secret-scanning/alerts?state=open&per_page=100", True)
    if isinstance(secret_scanning, list):
        # The endpoint returns literal credentials alongside alert metadata.
        secret_scanning = [{key: value for key, value in alert.items() if key != "secret"}
                           for alert in secret_scanning]
        evidence["secret_scanning"] = secret_scanning
    code_scanning = read("code_scanning", "/code-scanning/alerts?state=open&per_page=100", True)
    setup = read("codeql_default_setup", "/code-scanning/default-setup", required={"state": str})
    if not is_error(setup) and (
        setup["state"] not in {"configured", "not-configured"}
        or setup["state"] == "configured" and (
            not isinstance(setup.get("languages"), list)
            or any(not isinstance(language, str) for language in setup["languages"])
        )
    ):
        evidence["codeql_default_setup"] = api_error("Invalid default setup configuration", "INVALID_RESPONSE")
    read("codeql_analyses", "/code-scanning/analyses?" + urlencode({
        "ref": f"refs/heads/{branch}", "tool_name": "CodeQL", "per_page": 100,
    }), True)
    evidence["codeql_runs"] = evidence["branch"]
    if sha:
        read("codeql_runs", "/actions/runs?" + urlencode({
            "head_sha": sha, "branch": branch, "per_page": 100,
        }), True, "workflow_runs", required={
            "id": int, "workflow_id": int, "status": str, "head_sha": str,
            "head_branch": (str, type(None)), "event": str, "path": str,
            "created_at": str, "run_started_at": (str, type(None)),
            "conclusion": (str, type(None)),
        })
    files = {}
    for path in DOCUMENT_PATHS:
        files[path] = gh_json([endpoint(name, f"/contents/{path}?{urlencode({'ref': sha or branch})}")])
        if not is_error(files[path]) and not files[path].get("sha"):
            files[path] = api_error("Missing file metadata", "INVALID_RESPONSE")
    evidence["files"] = files
    sources = {}
    for workflow in workflows.get("workflows", []):
        path = workflow["path"]
        if not path.startswith(".github/workflows/") or workflow["state"] != "active" or not sha:
            continue
        source = gh_json([endpoint(name, f"/contents/{path}?{urlencode({'ref': sha})}")])
        if is_error(source):
            sources[path] = source
            continue
        try:
            if source.get("encoding") != "base64" or not has_fields(source, {"sha": str, "content": str}):
                raise ValueError("Expected base64 file contents")
            content = base64.b64decode("".join(source["content"].split()), validate=True).decode("utf-8")
            sources[path] = {"sha": source["sha"], "uses_codeql": bool(CODEQL_ACTION.search(content))}
        except (KeyError, ValueError, TypeError, UnicodeError):
            sources[path] = api_error("Invalid workflow source", "INVALID_RESPONSE")
    evidence["workflow_sources"] = sources
    gql = gh_graphql("""
      query($owner:String!,$name:String!) {
        repository(owner:$owner,name:$name) {
          id nameWithOwner isArchived visibility
          discussionCategories(first:50) { totalCount nodes { id name slug description isAnswerable } }
          discussions(first:20, orderBy:{field:UPDATED_AT,direction:DESC}) { totalCount nodes { id number title url createdAt updatedAt category {name} author {login} answer {id} } }
        }
      }
    """, {"owner": OWNER, "name": repository["name"]})
    evidence["discussion_graphql"] = gql
    item = {key: repository.get(key) for key in (
        "id", "node_id", "name", "full_name", "private", "fork", "archived",
        "description", "homepage", "language", "has_issues", "has_discussions",
        "has_projects", "has_wiki", "is_template", "created_at", "updated_at",
        "pushed_at", "permissions", "security_and_analysis", "open_issues_count",
    )}
    item.update({
        "visibility": "PUBLIC", "default_branch": branch, "default_branch_sha": sha,
        "license": (repository.get("license") or {}).get("spdx_id"), "size_kb": repository.get("size"),
        "open_prs": len(pulls) if isinstance(pulls, list) else None,
        "open_issues": len([issue for issue in issues if "pull_request" not in issue]) if isinstance(issues, list) else None,
        "workflows": [
            {key: workflow.get(key) for key in ("id", "name", "path", "state")}
            for workflow in workflows.get("workflows", [])
        ],
        "rulesets": [
            {key: ruleset.get(key) for key in ("id", "name", "target", "enforcement", "source_type")}
            for ruleset in rulesets
        ] if isinstance(rulesets, list) else [],
        "labels": sorted(label["name"] for label in labels) if isinstance(labels, list) else [],
        "releases": [
            {**{key: release.get(key) for key in (
                "id", "tag_name", "name", "draft", "prerelease", "published_at",
            )}, "assets": len(release.get("assets", []))} for release in releases
        ] if isinstance(releases, list) else [],
        "tags": [tag.get("name") for tag in tags] if isinstance(tags, list) else [],
        "branch_protection": "present" if not is_error(protection) else (
            "absent" if protection["_category"] == "NOT_FOUND" and "Branch not protected" in protection["_error"] else "unknown"
        ),
        "actions_permissions": actions_perms if not is_error(actions_perms) else {"status": "unknown"},
        "dependabot_alerts": count_or_error(dependabot),
        "secret_scanning_alerts": count_or_error(secret_scanning),
        "code_scanning_alerts": count_or_error(code_scanning),
        "files": {},
        "community_health": {
            "health_percentage": community.get("health_percentage"), "files": community.get("files"),
        } if not is_error(community) else {"status": "unknown"},
        "discussion_state": {} if is_error(gql) else gql["data"]["repository"],
        "codeql_coverage": codeql_coverage(sha, branch, evidence),
    })
    for path, data in files.items():
        if not is_error(data):
            item["files"][path] = {key: data.get(key) for key in ("sha", "size", "type")}
        elif data["_category"] == "NOT_FOUND":
            item["files"][path] = {"status": "absent"}
        else:
            item["files"][path] = {"status": "unknown", "error": data}
    item["api_status"] = {}
    for key, value in {**evidence, **files, **sources}.items():
        if is_error(value):
            item["api_status"][key] = count_or_error(value)
        else:
            item["api_status"][key] = {"status": "OK"}
    for key, error in item["codeql_coverage"]["errors"].items():
        item["api_status"][key] = count_or_error(error)
    return item, evidence


def collect_inventory():
    repositories = gh_json([
        f"users/{OWNER}/repos?type=owner&per_page=100",
    ], paginate=True)
    inventory = []
    raw = {}
    errors = []
    if isinstance(repositories, list) and any(
        not isinstance(repository.get("id"), int)
        or not isinstance(repository.get("name"), str)
        or not isinstance(repository.get("full_name"), str)
        or not isinstance(repository.get("private"), bool)
        or not isinstance(repository.get("visibility"), str)
        for repository in repositories
    ):
        repositories = api_error("Incomplete repository enumeration", "INVALID_RESPONSE")
    if is_error(repositories):
        errors.append({"endpoint": "repositories", **count_or_error(repositories)})
    else:
        for repository in sorted(filter(public_repository, repositories), key=lambda row: row["full_name"]):
            item, evidence = audit_repository(repository)
            inventory.append(item)
            raw[repository["full_name"]] = evidence
            for key, status in item["api_status"].items():
                if status["status"] != "ERROR":
                    continue
                if key in DOCUMENT_PATHS and status["error_category"] == "NOT_FOUND":
                    continue
                if key == "protection" and item["branch_protection"] == "absent":
                    continue
                errors.append({"repository": repository["full_name"], "endpoint": key, **status})
            print(f"audited {repository['full_name']}", flush=True)
    meta = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "GitHub API live audit", "repo_count": len(inventory),
        "private_repo_excluded": EXCLUDED_REPOSITORY, "auth": {"account": OWNER},
        "status": "FAILED" if is_error(repositories) else ("PARTIAL" if errors else "COMPLETE"),
        "enumeration": count_or_error(repositories),
        "errors": errors,
        "error_counts": dict(sorted(Counter(error["error_category"] for error in errors).items())),
        "codeql_coverage_counts": dict(sorted(Counter(
            item["codeql_coverage"]["status"] for item in inventory
        ).items())),
        "repositories_with_current_analysis": sum(
            bool(item["codeql_coverage"]["current_analysis_count"]) for item in inventory
        ),
        "repositories_with_unknown_analysis_count": sum(
            item["codeql_coverage"]["current_analysis_count"] is None for item in inventory
        ),
        "language_coverage_counts": dict(sorted(Counter(
            item["codeql_coverage"]["language_coverage"]["status"] for item in inventory
        ).items())),
    }
    return {"meta": meta, "repositories": inventory}, raw


def write_evidence(output, inventory, raw):
    output.mkdir(parents=True, exist_ok=True)
    for filename, data in (("portfolio-inventory.json", inventory), ("raw-github.json", raw)):
        (output / filename).write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
        )
    meta = inventory["meta"]
    lines = [
        "# Portfolio audit", "",
        f"Collection status `{meta['status']}`. Public repositories {meta['repo_count']}.",
        f"Repositories with current commit analyses {meta['repositories_with_current_analysis']}.",
        f"Repositories with unavailable analysis counts {meta['repositories_with_unknown_analysis_count']}.",
        "", "| Repository | Default commit | CodeQL coverage | Current analyses | Language coverage | Analyzed languages | Missing languages | Reason |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for item in inventory["repositories"]:
        coverage = item["codeql_coverage"]
        analysis_count = coverage["current_analysis_count"]
        if analysis_count is None:
            analysis_count = "unknown"
        lines.append(
            f"| {item['full_name']} | {item['default_branch_sha'] or 'unavailable'} "
            f"| {coverage['status']} | {analysis_count} "
            f"| {coverage['language_coverage']['status']} "
            f"| {', '.join(coverage['language_coverage']['analyzed'])} "
            f"| {', '.join(coverage['missing_languages'])} | {coverage['reason']} |"
        )
    lines.extend(["", "API error categories", ""])
    lines.extend(f"- {category} {count}" for category, count in meta["error_counts"].items())
    for error in meta["errors"]:
        lines.append(
            f"- {error.get('repository', OWNER)} `{error['endpoint']}` "
            f"`{error['error_category']}` HTTP `{error['http_status']}`"
        )
    (output / "audit-summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence" / "current")
    args = parser.parse_args(argv)
    inventory, raw = collect_inventory()
    write_evidence(args.output_dir, inventory, raw)
    print(f"wrote {inventory['meta']['repo_count']} repos to {args.output_dir}")
    return 0 if inventory["meta"]["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
