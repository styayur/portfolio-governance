"""Aggregate a bounded public Actions window without collecting logs or artifact content."""
import json
import subprocess
from datetime import datetime, timezone
import sys

REPOS = ("portfolio-governance", "ogleans", "whinset", "gitpad-plus")


def measure(start, end, fetch):
    calls = runs = attempts = seconds = artifacts = size = unfinished = 0

    def query(repo, path, field):
        nonlocal calls
        calls += 1
        result = fetch(repo, path)
        if len(result[field]) != result["total_count"]:
            raise ValueError("Incomplete cost window")
        return result[field]

    for repo in REPOS:
        path = f"actions/runs?per_page=100&created={start}..{end}"
        for run in query(repo, path, "workflow_runs"):
            runs += 1
            attempts += run["run_attempt"]
            if run["status"] != "completed":
                unfinished += 1
            for job in query(repo, f"actions/runs/{run['id']}/jobs?filter=all&per_page=100", "jobs"):
                if job["started_at"] and job["completed_at"]:
                    elapsed = instant(job["completed_at"]) - instant(job["started_at"])
                    seconds += int(elapsed.total_seconds())
            for item in query(repo, f"actions/runs/{run['id']}/artifacts?per_page=100", "artifacts"):
                artifacts += 1
                size += item["size_in_bytes"]
    return dict(start=start, end=end, requests=calls, runs=runs, attempts=attempts,
                unfinished=unfinished, completed_job_seconds=seconds, artifacts=artifacts,
                artifact_bytes=size, rerun_share=(attempts-runs)/attempts if attempts else None)


def instant(value):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def read(repo, path):
    return json.loads(subprocess.check_output(
        ["gh", "api", "--method", "GET", f"repos/styayur/{repo}/{path}"],
        stderr=subprocess.DEVNULL, timeout=30))


if __name__ == "__main__":
    start, end = sys.argv[1:]
    if not 0 < (instant(end) - instant(start)).total_seconds() <= 86400:
        raise SystemExit("Choose a window of at most one day")
    print(json.dumps(measure(start, end, read)))
