#!/usr/bin/env python3
"""Collect public portfolio evidence using read-only GitHub API requests."""

import argparse
import time
if __package__:
    from .operations import POLICY
else:
    from operations import POLICY
import base64
from collections import Counter
from datetime import datetime, timezone
import hashlib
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
ARCHIVED_SECURITY_ENDPOINTS = {
    "dependabot", "secret_scanning", "code_scanning",
    "codeql_default_setup", "codeql_analyses",
}
SARIF_QUERY_LANGUAGES = {
    f"codeql/{language}-queries": LANGUAGE_ALIASES.get(language, language)
    for language in ("actions", "cpp", "csharp", "go", "java", "javascript", "python", "ruby", "rust", "swift")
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
    if http_status and http_status >= 500:
        return "SERVICE"
    if http_status == 403 and "not available for archived repositories" in text:
        return "NOT_APPLICABLE"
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


_remaining_reads = POLICY["network"]["extra_reads_per_process"]


def gh_json(args, paginate=False, collection=None):
    global _remaining_reads
    command = [*args, *(["--paginate"] if paginate else [])]
    pages = run_gh(command)
    if (is_error(pages) and pages.get("_category") in ("TIMEOUT", "SERVICE")
            and _remaining_reads > 0 and POLICY["network"]["retry_per_incident"] > 0
            and len(args) == 1 and args[0].startswith(("repos/", "users/", "search/"))
            and not paginate):
        _remaining_reads -= 1
        time.sleep(POLICY["network"]["cooldown_seconds"])
        pages = run_gh(command)
    if is_error(pages):
        return pages
    if not pages:
        return api_error('No GitHub response pages', 'INVALID_RESPONSE')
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
        if any(page.get("incomplete_results") for page in pages):
            return api_error("GitHub search incomplete", "INCOMPLETE_RESPONSE")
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
    normalized = LANGUAGE_ALIASES.get(language, language)
    return normalized if normalized in SARIF_QUERY_LANGUAGES.values() else None


def sarif_language_evidence(sarif, analysis, repository):
    """Summarize the existing analysis SARIF without retaining source or findings."""
    if is_error(sarif):
        return sarif
    if not isinstance(sarif, dict) or sarif.get("version") != "2.1.0" or not isinstance(
        sarif.get("runs"), list,
    ) or not sarif["runs"]:
        return api_error("Expected SARIF 2.1.0 analysis runs", "INVALID_RESPONSE")
    packages = set()
    for run in sarif["runs"]:
        if not has_fields(run, {"tool": dict}) or not has_fields(run["tool"], {"driver": dict}):
            return api_error("Invalid SARIF tool", "INVALID_RESPONSE")
        if run["tool"]["driver"].get("name") != "CodeQL":
            return api_error("Expected CodeQL SARIF", "INVALID_RESPONSE")
        provenance = run.get("versionControlProvenance", [])
        if not isinstance(provenance, list) or any(not isinstance(item, dict) for item in provenance):
            return api_error("Invalid SARIF provenance", "INVALID_RESPONSE")
        for item in provenance:
            # The analysis endpoint binds this response to the verified ID/SHA/ref.
            # Optional SARIF provenance must agree whenever it supplies a field.
            if any(key in item and item[key] != expected for key, expected in {
                "revisionId": analysis["commit_sha"], "branch": analysis["ref"],
                "repositoryUri": f"https://github.com/{repository}",
            }.items()):
                return api_error("SARIF provenance does not match the requested analysis", "INVALID_RESPONSE")
        extensions = run["tool"].get("extensions", [])
        if not isinstance(extensions, list) or any(not has_fields(item, {"name": str}) for item in extensions):
            return api_error("Invalid SARIF query packages", "INVALID_RESPONSE")
        packages.update(item["name"] for item in extensions if item["name"] in SARIF_QUERY_LANGUAGES)
    return {
        "analysis_id": analysis["id"], "commit_sha": analysis["commit_sha"], "ref": analysis["ref"],
        "source": "sarif_query_packages",
        "endpoint": endpoint(repository, f"/code-scanning/analyses/{analysis['id']}"),
        "media_type": "application/sarif+json",
        "packages": sorted(packages),
        "languages": sorted({SARIF_QUERY_LANGUAGES[package] for package in packages}),
        "sha256": hashlib.sha256(
            json.dumps(sarif, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest(),
    }


def codeql_coverage(sha, branch, evidence, *, archived=False):
    ref = f"refs/heads/{branch}"
    analyses = evidence["codeql_analyses"]
    setup = evidence["codeql_default_setup"]
    workflows = evidence["workflows"]
    runs = evidence["codeql_runs"]
    sources = evidence["workflow_sources"]
    languages = evidence["repository_languages"]
    sarif = evidence.get("codeql_sarif", {})
    errors = {
        key: value for key, value in {
            "branch": evidence["branch"], "codeql_analyses": analyses, "codeql_default_setup": setup,
            "workflows": workflows, "codeql_runs": runs, "actions_permissions": evidence["actions_permissions"],
            "repository_languages": languages,
            "workflow_tree": evidence.get("workflow_tree", {}),
            **{f"codeql_sarif/{identifier}": value for identifier, value in sarif.items()},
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
        if sources.get(workflow.get("path"), {}).get("status") != "ABSENT" and (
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
        and sources.get(workflow["path"], {}).get("status") != "ABSENT"
        for workflow in workflows.get("workflows", [])
    ):
        detected_languages.add("actions")
    expected_languages = sorted(set(configured_languages) | detected_languages)
    language_evidence = [
        sarif[str(analysis["id"])] for analysis in current
        if not analysis["error"] and str(analysis["id"]) in sarif
        and not is_error(sarif[str(analysis["id"])])
    ]
    languages_by_id = {}
    for analysis in current:
        observed = {analysis_language(analysis)} - {None}
        record = sarif.get(str(analysis["id"]))
        if record and not is_error(record):
            if (record.get("analysis_id"), record.get("commit_sha"), record.get("ref")) != (
                analysis["id"], sha, ref,
            ):
                errors[f"codeql_sarif/{analysis['id']}"] = api_error(
                    "SARIF evidence is not bound to the current analysis", "INVALID_RESPONSE",
                )
            elif record["languages"]:
                observed = set(record["languages"])
        languages_by_id[analysis["id"]] = observed
    observed_languages = {
        language for analysis in current if not analysis["error"]
        for language in languages_by_id[analysis["id"]]
    }
    missing_languages = sorted(set(expected_languages) - observed_languages)
    unidentified = [analysis["id"] for analysis in current if not languages_by_id[analysis["id"]]]
    language_status = "COMPLETE"
    if missing_languages:
        language_status = "PARTIAL" if observed_languages else "MISSING"
    analysis_count_known = bool(sha) and "codeql_analyses" not in errors
    if unidentified or not analysis_count_known or any(key.startswith("codeql_sarif/") for key in errors) or any(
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
        "language_evidence": language_evidence,
        "default_setup": setup, "errors": errors,
    }
    failed_runs = [
        run for run in current_runs if run.get("conclusion") in {
            "failure", "cancelled", "timed_out", "action_required", "startup_failure", "stale",
        }
    ]
    if archived:
        result.update(status="NOT_APPLICABLE", reason="REPOSITORY_ARCHIVED")
        result["language_coverage"]["status"] = "NOT_APPLICABLE"
    elif not sha:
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


def collect_sarif_languages(repository, sha, branch, evidence):
    archived = repository.get("archived") is True
    coverage = codeql_coverage(sha, branch, evidence, archived=archived)
    evidence["codeql_sarif"] = {}
    if archived or not coverage["current_analysis_count"]:
        return
    # Read each existing current successful analysis at most once. Workflow
    # declarations alone cannot establish that its languages were analyzed.
    for analysis in coverage["analyses"]:
        if analysis["error"] or str(analysis["id"]) in evidence["codeql_sarif"] or (
            analysis_language(analysis) and not coverage["missing_languages"]
        ):
            continue
        route = endpoint(repository["full_name"], f"/code-scanning/analyses/{analysis['id']}")
        sarif = gh_json([route, "-H", "Accept: application/sarif+json"])
        evidence["codeql_sarif"][str(analysis["id"])] = sarif_language_evidence(
            sarif, analysis, repository["full_name"],
        )


def audit_repository(repository):
    import yaml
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
    code_scanning = read("code_scanning", "/code-scanning/alerts?state=open&per_page=100", True)
    # Never persist alert bodies, nested metadata or upstream error text.
    for key, result in (("secret_scanning", secret_scanning), ("dependabot", dependabot),
                        ("code_scanning", code_scanning)):
        if is_error(result):
            result["_error"] = "Alert collection unavailable"
        else:
            evidence[key] = count_or_error(result)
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
    workflow_tree_paths = None
    for workflow in workflows.get("workflows", []):
        path = workflow["path"]
        if not path.startswith(".github/workflows/") or workflow["state"] != "active" or not sha:
            continue
        source = gh_json([endpoint(name, f"/contents/{path}?{urlencode({'ref': sha})}")])
        if is_error(source) and source["_category"] == "NOT_FOUND":
            # Actions can retain active registrations for files removed from the
            # default branch. Only a complete tree at the sampled SHA proves absence.
            if "workflow_tree" not in evidence:
                tree = read("workflow_tree", f"/git/trees/{sha}?recursive=1",
                            required={"tree": list, "truncated": bool})
                if not is_error(tree):
                    if tree["truncated"]:
                        evidence["workflow_tree"] = api_error("Truncated workflow tree", "INCOMPLETE_RESPONSE")
                    elif any(not has_fields(entry, {"path": str, "type": str}) for entry in tree["tree"]):
                        evidence["workflow_tree"] = api_error("Invalid workflow tree", "INVALID_RESPONSE")
                    else:
                        workflow_tree_paths = {entry["path"] for entry in tree["tree"]}
            if workflow_tree_paths is not None and path not in workflow_tree_paths:
                sources[path] = {
                    "status": "ABSENT", "reason": "WORKFLOW_NOT_IN_DEFAULT_COMMIT",
                    "commit_sha": sha, "api_error": source,
                }
                continue
        if is_error(source):
            sources[path] = source
            continue
        try:
            if source.get("encoding") != "base64" or not has_fields(source, {"sha": str, "content": str}):
                raise ValueError("Expected base64 file contents")
            content = base64.b64decode("".join(source["content"].split()), validate=True).decode("utf-8")
            workflow = yaml.load(content, Loader=yaml.BaseLoader) or {}
            events = workflow.get("on", {})
            if isinstance(events, str):
                events = [events]
            if isinstance(events, list):
                events = dict.fromkeys(events, {})
            push = events.get("push") or {}
            sources[path] = {
                "events": list(events), "schedule": events.get("schedule", []),
                "scheduled": "schedule" in events,
                "push": "push" in events and not any(k in push for k in ("paths", "paths-ignore"))
                        and ("tags" not in push or "branches" in push)
                        and ("branches" not in push or branch in push["branches"]),
                "sha": source["sha"], "uses_codeql": bool(CODEQL_ACTION.search(content))}
        except (KeyError, ValueError, TypeError, UnicodeError, AttributeError, yaml.YAMLError):
            sources[path] = api_error("Invalid workflow source", "INVALID_RESPONSE")
    evidence["workflow_sources"] = sources
    collect_sarif_languages(repository, sha, branch, evidence)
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
        "has_pages", "has_projects", "has_wiki", "is_template", "created_at", "updated_at",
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
        "codeql_coverage": codeql_coverage(
            sha, branch, evidence, archived=repository.get("archived") is True,
        ),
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
        elif isinstance(value, dict) and value.get("status") == "ABSENT":
            item["api_status"][key] = {
                "status": "ABSENT", "reason": value["reason"], "commit_sha": value["commit_sha"],
            }
        else:
            item["api_status"][key] = {"status": "OK"}
    for key, error in item["codeql_coverage"]["errors"].items():
        item["api_status"][key] = count_or_error(error)
    for key in ARCHIVED_SECURITY_ENDPOINTS:
        status = item["api_status"][key]
        if item["archived"] is True and status.get("error_category") in {"DISABLED", "NOT_APPLICABLE"}:
            status.update(expected_unavailable=True, reason="REPOSITORY_ARCHIVED")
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
        or not isinstance(repository.get("archived"), bool)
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
                if status.get("expected_unavailable") is True:
                    continue
                errors.append({"repository": repository["full_name"], "endpoint": key, **status})
            print(f"Audited public repository {len(inventory)}", flush=True)
    meta = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "GitHub API live audit", "repo_count": len(inventory),
        "private_repositories_excluded": True, "auth": {"account": OWNER},
        "status": "FAILED" if is_error(repositories) else ("PARTIAL" if errors else "COMPLETE"),
        "enumeration": count_or_error(repositories),
        "errors": errors,
        "error_counts": dict(sorted(Counter(error["error_category"] for error in errors).items())),
        "expected_unavailable_endpoints": [
            {"repository": item["full_name"], "endpoint": key, **status}
            for item in inventory for key, status in item["api_status"].items()
            if status.get("expected_unavailable") is True
        ],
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


def pr_follow_up(raw, notes, thresholds, now):
    """Report retention notes without inferring merge eligibility."""
    rows = []
    for repo, evidence in sorted(raw.items()):
        pulls = evidence.get("pulls")
        if not isinstance(pulls, list):
            rows.append({"repository": repo, "flag": "UNAVAILABLE"})
            continue
        for pr in pulls:
            number = pr.get("number")
            head = (pr.get("head") or {}).get("sha")
            try:
                created = datetime.fromisoformat(pr["created_at"].replace("Z", "+00:00"))
                age = (now - created).days
            except (KeyError, AttributeError, ValueError, TypeError):
                age = None
            note = notes.get(f"{repo}#{number}", {})
            fields = ("reason", "blocker", "resume", "next", "evidence")
            missing = [k for k in fields if not isinstance(note.get(k), str) or not note[k].strip()]
            if age is None or not number or not re.fullmatch("[0-9a-f]{40}", head or ""):
                flag = "UNAVAILABLE"
            elif note and note.get("head") != head:
                flag = "HEAD_CHANGED"
            elif age >= thresholds["mandatory_review"]:
                flag = "MANDATORY_REVIEW"
            elif missing and age >= thresholds["justify"]:
                flag = "JUSTIFY"
            elif missing:
                flag = "UNTRACKED"
            else:
                flag = "DOCUMENTED"
            rows.append({
                "repository": repo, "number": number, "head": head, "age_days": age,
                "draft": pr.get("draft"), "flag": flag, "missing": missing,
                "record": note if head and note.get("head") == head else None,
            })
    return rows


# GitHub App repository permissions for the read endpoints below.
# CodeQL setup is an Administration read, unlike analyses and alerts.
PERMISSION_READS = {
    "protection": "administration",
    "actions_permissions": "administration",
    "codeql_default_setup": "administration",
    "dependabot": "vulnerability_alerts",
    "secret_scanning": "secret_scanning_alerts",
    "code_scanning": "security_events",
    "codeql_analyses": "security_events",
}


def permission_diagnostics(errors, app):
    """Group observed denials without changing collection results or guessing access."""
    requested = app.get("requested_permissions", {})
    missing = app.get("unavailable_read_permissions", [])
    groups = {}
    for error in errors:
        if error.get("error_category") != "PERMISSION":
            continue
        endpoint = error["endpoint"]
        permission = PERMISSION_READS.get(endpoint, "unmapped")
        status = "UNKNOWN"
        if permission != "unmapped" and app.get("authentication") == "GITHUB_APP_INSTALLATION":
            if requested.get(permission) == "read":
                status = "REQUESTED_BUT_DENIED"
            elif permission in missing:
                status = "UNAVAILABLE"
        group = groups.setdefault(permission, {"status": status, "count": 0, "endpoints": {}})
        group["count"] += 1
        key = endpoint if permission != "unmapped" else "other"
        group["endpoints"][key] = group["endpoints"].get(key, 0) + 1
    return groups


def public_artifact(raw):
    # The full alert is only needed in memory. Never publish alert bodies.
    alerts = {"secret_scanning", "dependabot", "code_scanning"}
    return {
        repo: {key: count_or_error(value) if key in alerts and isinstance(value, list) else value
               for key, value in evidence.items()}
        for repo, evidence in raw.items()
    }


def write_evidence(output, inventory, raw):
    output.mkdir(parents=True, exist_ok=True)
    for filename, data in (("portfolio-inventory.json", inventory), ("raw-github.json", public_artifact(raw))):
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

    app_path = output / "app-permissions.json"
    app = json.loads(app_path.read_text(encoding="utf-8")) if app_path.is_file() else {}
    groups = permission_diagnostics(meta["errors"], app)
    (output / "app-permission-gaps.json").write_text(
        json.dumps(groups, indent=2, sort_keys=True) + "\n", encoding="utf-8",
    )
    if groups:
        lines.extend(["", "## Denied reads by repository permission", "",
                      "Review the installation and rerun after owner approval. See docs/native-governance-lifecycle.md.", ""])
        for name, group in sorted(groups.items()):
            lines.append(f"- `{name}` {group['status']} ({group['count']})")

    lines.extend(["", "API error categories", ""])
    lines.extend(f"- {category} {count}" for category, count in meta["error_counts"].items())
    for error in meta["errors"]:
        lines.append(
            f"- {error.get('repository', OWNER)} `{error['endpoint']}` "
            f"`{error['error_category']}` HTTP `{error['http_status']}`"
        )
    lines.extend(["", "Expected unavailable endpoints", ""])
    for endpoint_status in meta["expected_unavailable_endpoints"]:
        lines.append(
            f"- {endpoint_status['repository']} `{endpoint_status['endpoint']}` "
            f"`{endpoint_status['error_category']}` `{endpoint_status['reason']}`"
        )
    policy = json.loads((ROOT / "policy/branch-lifecycle.json").read_text(encoding="utf-8"))
    notes = json.loads((ROOT / "policy/pr-retention.json").read_text(encoding="utf-8"))
    rows = pr_follow_up(raw, notes, policy["thresholds_days"], datetime.now(timezone.utc))
    (output / "pr-follow-up.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    counts = Counter(row["flag"] for row in rows)
    lines.extend(["", "## Pull request follow-up", "",
                  "See pr-follow-up.json in the audit artifact for review flags.", ""])
    lines.extend(f"- {key} {count}" for key, count in sorted(counts.items()))
    (output / "audit-summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def installation_scope(repositories):
    result = gh_json(["installation/repositories?per_page=100"], paginate=True, collection="repositories")
    rows = result.get("repositories") if not is_error(result) else None
    if not isinstance(rows, list) or not repositories:
        return "UNKNOWN"
    if not all(r.get("private") is False and r.get("visibility") == "public" for r in rows):
        return "MISMATCH"
    return ("MATCH" if {r["id"] for r in rows} == {r["id"] for r in repositories}
            else "MISMATCH")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence" / "current")
    args = parser.parse_args(argv)
    inventory, raw = collect_inventory()
    if (args.output_dir / "app-permissions.json").is_file():
        print("Installation public inventory match", installation_scope(inventory["repositories"]))
    write_evidence(args.output_dir, inventory, raw)
    print(f"wrote {inventory['meta']['repo_count']} repos to {args.output_dir}")
    return 0 if inventory["meta"]["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
