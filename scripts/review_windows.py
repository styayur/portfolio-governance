"""Read-only, finite Assurance I window review. No dispatch or mutation."""
from datetime import datetime, timedelta, timezone
import json
import subprocess

WINDOWS = [
    ("portfolio-governance", "project-sync", "2026-12-19T01:43"),
    ("portfolio-governance", "portfolio-audit", "2026-12-21T01:23"),
    ("portfolio-governance", "native-automerge", "2026-12-22T02:31"),
    ("mzk", "cargo", "2027-01-01T01:00"),
    ("developer-security-workspace", "cargo", "2027-01-01T01:00"),
]


def read(path):
    return json.loads(subprocess.check_output(
        ["gh", "api", "--method", "GET", path], stderr=subprocess.DEVNULL, timeout=45))


def snapshot(repo, workflow, start, now):
    due = datetime.fromisoformat(start).replace(tzinfo=timezone.utc)
    result = dict(repo=repo, workflow=workflow, due=due.isoformat(), status="PENDING", runs=[])
    if now < due:
        return result
    base = f"repos/styayur/{repo}/"
    suffix = ("runs?event=dynamic" if workflow == "cargo" else
              f"workflows/{workflow}.yml/runs?event=schedule")
    end = due + timedelta(hours=6)
    window = f"{due:%Y-%m-%dT%H:%M:%SZ}..{end:%Y-%m-%dT%H:%M:%SZ}"
    try:
        head = read(base + "commits/main")["sha"]
        data = read(base + "actions/" + suffix + "&branch=main&per_page=100&created=" + window)
        if data["total_count"] != len(data["workflow_runs"]):
            raise ValueError("Incomplete")
        for run in data["workflow_runs"]:
            if workflow == "cargo":
                folder = "/." if repo == "mzk" else "/src-tauri"
                if not run["name"].startswith(f"cargo in {folder} - Update"):
                    continue
            result["runs"].append(dict(id=run["id"], event=run["event"], created=run["created_at"],
                                       sha=run["head_sha"], current=head == run["head_sha"],
                                       conclusion=run["conclusion"]))
        if result["runs"]:
            result["status"] = "REVIEW_REQUIRED"
        elif now > end:
            result["status"] = "NO_EVIDENCE"
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
        result["status"] = "UNKNOWN"
    return result


if __name__ == "__main__":
    print(json.dumps([snapshot(*w, datetime.now(timezone.utc)) for w in WINDOWS], indent=2))
