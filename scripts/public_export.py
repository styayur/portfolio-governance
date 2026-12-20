"""Export only typed, reviewed values from the runner's private workspace."""
import json
from pathlib import Path
import sys
from datetime import datetime, timezone
from operations import ledger, RUNTIME, EVIDENCE, REMEDIATION, AUTONOMY, POLICY

STATES = {"HEALTHY", "RECOVERED", "FAILED", "NO_EVIDENCE", "DEGRADED", "BLOCKED_MANUAL",
          "BLOCKED_PERMISSION", "BLOCKED_UPSTREAM", "NOT_APPLICABLE"}
PERMISSIONS = ("administration", "security_events", "secret_scanning_alerts",
               "vulnerability_alerts", "discussions", "metadata", "contents", "issues",
               "actions", "checks", "pull_requests")
ALERTS = ("secret_scanning_alerts", "dependabot_alerts", "code_scanning_alerts")


def count(value):
    return value if type(value) is int and value >= 0 else None


def enum(value, choices):
    return value if isinstance(value, str) and value in choices else "UNKNOWN"


LAYERS = ("registration_permissions", "granted_permissions", "requested_permissions")


def denial_counts(errors, evidence):
    frozen = evidence.get("authentication") == "GITHUB_APP_INSTALLATION" and all(
        evidence.get(field, {}).get("metadata") == "read"
        and evidence[field].get("secret_scanning_alerts", "none") == "none" for field in LAYERS)
    denials = [x for x in errors if x.get("error_category") == "PERMISSION"]
    expected = sum(frozen and x.get("endpoint") == "secret_scanning" for x in denials)
    return dict(denied=len(denials), policy_frozen=expected,
                unexpected_denials=len(denials) - expected)


def export(root):
    def load(file, default):
        path = root / file
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default

    data = load("portfolio-inventory.json", {})
    meta = data.get("meta", {})
    repos = data.get("repositories", [])
    status = enum(meta.get("status"), {"COMPLETE", "PARTIAL", "FAILED"})
    ids = {}
    inventory = []
    for r in repos:
        if r.get("private") is not False or r.get("visibility") != "PUBLIC":
            raise ValueError("Unsafe inventory")
        rid = count(r["id"])
        if not rid or r["full_name"] in ids or rid in ids.values():
            raise ValueError("Invalid inventory")
        ids[r["full_name"]] = rid
        alerts = {key: count(r[key].get("count")) if r[key].get("status") == "OK" else None
                  for key in ALERTS if isinstance(r.get(key), dict)}
        coverage = r.get("codeql_coverage", {})
        inventory.append(dict(repository_id=rid, alerts=alerts,
                              coverage=enum(coverage.get("status"), {
                                  "SUCCESS", "FAILED", "MISSING", "PENDING", "DISABLED",
                                  "PERMISSION", "ERROR", "NOT_APPLICABLE"}),
                              language_coverage=enum(coverage.get("language_coverage", {}).get("status"),
                                                     {"COMPLETE", "PARTIAL", "MISSING", "NOT_APPLICABLE"}),
                              current_analyses=count(r.get("codeql_coverage", {}).get("current_analysis_count"))))
    if not repos or meta.get("repo_count") != len(repos) or not isinstance(meta.get("errors"), list):
        status = "FAILED"
    elif (status == "COMPLETE") != (not meta["errors"]):
        status = "FAILED"
    evidence = load("app-permissions.json", {})
    counts = denial_counts(meta.get("errors", []), evidence)
    rows = []
    for row in load("automation-health.json", []):
        rid = ids[row["repository"]]
        rows.append(dict(repository_id=rid, workflow_id=count(row["id"]), run_id=count(row.get("run_id")),
                         runtime_health=enum(row.get("runtime_health"), RUNTIME),
                         governance_evidence=enum(row.get("governance_evidence"), EVIDENCE),
                         remediation_state=enum(row.get("remediation_state"), REMEDIATION),
                         autonomy_state=enum(row.get("autonomy_state"), AUTONOMY),
                         status=enum(row["status"], STATES),
                         controls=enum(row["controls"], STATES | {"VERIFIED"}),
                         expectation=enum(row["expectation"], {"REQUIRED_CI", "REQUIRED_SECURITY",
                             "SCHEDULED_GOVERNANCE", "SCHEDULED_SYNC", "ON_DEMAND_DEPLOYMENT",
                             "ON_DEMAND_RELEASE", "OPTIONAL", "INTENTIONALLY_DISABLED", "ARCHIVED", "UPSTREAM_FORK"})))
    app = evidence.get("granted_permissions", {})
    perms = {k: enum(app.get(k, "none"), {"read", "write", "none"}) if app else "UNKNOWN" for k in PERMISSIONS}
    sources = [{"repository_id": ids[k], "status": enum(v.get("status"), {"verified", "unverified"})}
               for k, v in load("special-sources.json", {}).items()]
    pages = [{"repository_id": ids[k], "status": enum(v, {"unreachable","match","mismatch","unverified"})}
             for k, v in load("pages-versions.json", {}).items()]
    # Runner-local only. Never include HEADs, prior state or action history in publish/.
    heads = {r["id"]: r.get("default_branch_sha") for r in repos}
    incidents = ledger(rows, heads, datetime.now(timezone.utc).isoformat(), load("incidents.json", {}))
    (root / "incidents.json").write_text(json.dumps(incidents, indent=2))
    output = root / "publish"
    output.mkdir()
    for filename, payload in [
        ("portfolio-inventory", dict(schema=2, status=status, repositories=inventory, **counts)),
        ("audit-scope", dict(selection=enum(evidence.get("selection"), {"all", "selected"}),
                             reads={key: [enum(evidence[field].get(key, "none"), {"read", "write", "none"})
                                          if evidence.get(field) else "UNKNOWN" for field in LAYERS]
                                    for key in PERMISSIONS[:4]})),
        ("automation-health", rows), ("app-permissions", perms),
        ("special-sources", sources), ("pages-versions", pages)
    ]:
        (output / (filename + ".json")).write_text(json.dumps(payload, indent=2) + "\n")
    (output / "audit-summary.md").write_text(
        f"## Portfolio audit {status}\n\nPublic repositories {len(repos)}. "
        f"Denied reads {counts['denied']}. Frozen {counts['policy_frozen']}. Unexpected {counts['unexpected_denials']}. "
        f"Workflow observations {len(rows)}. See sanitized JSON for results.\n")
    if sum(f.stat().st_size for f in output.iterdir()) > POLICY["audit_artifact_bytes"]:
        raise ValueError("Audit export budget exceeded")
    return int(status in ("UNKNOWN", "FAILED") or not rows)


if __name__ == "__main__":
    try:
        sys.exit(export(Path(sys.argv[1])))
    except Exception:
        sys.exit("Public export rejected")
