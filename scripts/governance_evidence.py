"""Inspect governance receipts and verify a portable evidence bundle."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

FINAL_FAILURES = {"failure", "timed_out", "action_required", "cancelled", "startup_failure"}
SHA256 = re.compile(r"^[0-9a-f]{64}$")
FILENAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
MANIFEST = "EVIDENCE_MANIFEST.sha256"


def run_health(runs, sha=None):
    """Read attempts for one workflow or one upkeep lane and preserve failures."""
    selected = [run for run in runs if sha is None or run.get("head_sha") == sha]
    if not selected:
        return {"status": "NOT_TESTED", "attempts": []}
    selected.sort(key=lambda r: (r.get("created_at") or "", r.get("id", 0), r.get("run_attempt", 1)))
    latest = selected[-1]
    failures = [r for r in selected[:-1] if r.get("head_sha") == latest.get("head_sha")
                and r.get("conclusion") in FINAL_FAILURES]
    if latest.get("status") != "completed":
        status = "NOT_TESTED"
    elif latest.get("conclusion") == "success":
        status = "PASS_AFTER_RETRY" if failures else "PASS"
    elif latest.get("conclusion") in FINAL_FAILURES:
        status = "FAIL"
    else:
        status = "UNKNOWN"
    return {"status": status, "latest": latest, "previous_failures_at_same_sha": failures,
            "attempts": selected}


def release_integrity(row):
    """Evaluate positive recorded observations at the immutable release revision."""
    release = row.get("release", {})
    assets = release.get("assets") or []
    tag_sha = (release.get("tag_commit") or {}).get("sha")
    checksums = release.get("release_checksum_manifest_matches") or {}
    checks = {
        "source_tag": bool(tag_sha and tag_sha == row.get("after_sha")),
        "native_ci": any(run.get("head_sha") == tag_sha and run.get("conclusion") == "success"
                         and run.get("event") in {"push", "workflow_dispatch"}
                         and run.get("name") in {"CI", "Verify", "ci"}
                         for run in row.get("main_runs", [])),
        "release_workflow": any(run.get("head_sha") == tag_sha and run.get("conclusion") == "success"
                                for run in release.get("native_workflow_runs", [])),
        "published": bool(release.get("published_at") and release.get("html_url") and release.get("draft") is False),
        "published_asset_bytes": bool(assets) and all(
            SHA256.fullmatch(asset.get("download_sha256") or "")
            and asset.get("digest") == f"sha256:{asset['download_sha256']}"
            and asset.get("download_size") == asset.get("size")
            for asset in assets
        ),
        "checksum_manifest": bool(checksums) and all(checksums.values()) and all(
            asset["name"] in checksums for asset in assets
            if not asset["name"].lower().endswith(("sha256sums.txt", ".sha256"))
        ),
    }
    return {"status": "PASS" if all(checks.values()) else "PARTIAL", "checks": checks,
            "tag": release.get("tag_name"), "source_sha": tag_sha, "release_url": release.get("html_url"),
            "digital_signature": "NOT_TESTED", "attestation": "NOT_TESTED", "sbom": "NOT_TESTED",
            "reproducible_build": "NOT_TESTED", "deployment_assessed_separately": True}


def admission_status(record, policy_entry, profile, extras):
    """Evaluate read-only admission and preserve explicit exceptions."""
    def data(name):
        return record.get(name, {}).get("data") or {}

    checks = {"inventory": bool(record.get("identity"))}
    if profile.get("active"):
        branch, sha = policy_entry.get("defaultBranch"), data("head").get("sha")
        checks["default_branch"] = bool(branch and branch == data("settings").get("default_branch") and sha)
        checks["workflow_permissions"] = data("workflow_permissions").get("default_workflow_permissions") == "read"
        checks["disclosure"] = extras.get("private_vulnerability_reporting") is True or extras.get("security_policy") is True
        if profile.get("native_ci"):
            checks["native_ci"] = any(
                run.get("head_sha") == sha and run.get("conclusion") == "success"
                and run.get("event") in {"push", "workflow_dispatch"}
                and run.get("path") == policy_entry.get("ciWorkflow")
                for run in data("head_runs").get("records", [])
            )
            contexts = {check["context"] for rule in data("rules_for_default")
                        if rule.get("type") == "required_status_checks"
                        for check in rule["parameters"].get("required_status_checks", [])}
            required = set(policy_entry.get("requiredChecks", []))
            checks["native_required_checks"] = bool(required) and required <= contexts
            checks["no_ruleset_bypass"] = extras.get("bypass_actors") == []
        if policy_entry.get("dependencyUpdates"):
            checks["dependency_updates"] = record.get("dependabot_config", {}).get("state") == "OK"
        if policy_entry.get("securityScanning") == "codeql":
            checks["codeql"] = data("codeql_default").get("state") == "configured" and any(
                analysis.get("commit_sha") == sha and not analysis.get("error")
                for analysis in data("codeql_analyses")
            )
        if policy_entry.get("productionUrl"):
            checks["production_source"] = (policy_entry["productionUrl"] == data("pages").get("html_url")
                                           and extras.get("verified_public_deployment_sha") == sha)
    return {"profile": policy_entry.get("profile"), "checks": checks, "exceptions": policy_entry.get("exceptions", []),
            "status": "PASS" if all(checks.values()) else "PARTIAL"}


def file_digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Evidence is missing or is a symlink: {path.name}")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_manifest(root, names):
    names = sorted(names)
    if not names or len(names) != len(set(names)) or any(
        not FILENAME.fullmatch(name) or name == MANIFEST for name in names
    ):
        raise ValueError("Expected distinct evidence filenames")
    lines = [f"{file_digest(root / name)}  {name}\n" for name in names]
    manifest = root / MANIFEST
    if manifest.is_symlink():
        raise ValueError("Manifest destination is a symlink")
    manifest.write_text("".join(lines), encoding="utf-8", newline="\n")


def verify_manifest(root):
    manifest = root / MANIFEST
    if manifest.is_symlink():
        raise ValueError("Manifest is a symlink")
    entries = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        checksum, separator, name = line.partition("  ")
        if not separator or not SHA256.fullmatch(checksum) or not FILENAME.fullmatch(name) or name == MANIFEST or name in entries:
            raise ValueError("Invalid or repeated manifest entry")
        if file_digest(root / name) != checksum:
            raise ValueError(f"SHA-256 mismatch for {name}")
        entries[name] = checksum
    if not entries:
        raise ValueError("Evidence manifest is empty")
    return entries


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    write = commands.add_parser("write-manifest")
    write.add_argument("directory", type=Path)
    write.add_argument("names", nargs="+")
    verify = commands.add_parser("verify-manifest")
    verify.add_argument("directory", type=Path)
    release = commands.add_parser("release-integrity")
    release.add_argument("evidence", type=Path)
    args = cli.parse_args()
    if args.command == "release-integrity":
        document = json.loads(args.evidence.read_text(encoding="utf-8-sig"))
        records = {row["repository"]: release_integrity(row)
                   for row in document["repositories"] if row.get("release")}
        print(json.dumps(records, indent=2))
        return int(not records or any(row["status"] != "PASS" for row in records.values()))
    if args.command == "write-manifest":
        write_manifest(args.directory, args.names)
    print(f"Verified {len(verify_manifest(args.directory))} evidence files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
