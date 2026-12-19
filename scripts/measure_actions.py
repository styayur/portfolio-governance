"""Collect aggregate job and artifact costs for a bounded UTC window using gh."""
import argparse
import json
import re
import subprocess
from collections import Counter
from datetime import datetime


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("start")
    parser.add_argument("end")
    parser.add_argument("repositories", nargs="+")
    args = parser.parse_args()
    if not all(re.fullmatch(r"[0-9-]+T[0-9:]+Z", x) for x in (args.start, args.end)):
        parser.error("Expected UTC seconds")
    if args.start >= args.end or len(set(args.repositories)) != len(args.repositories):
        parser.error("Invalid range or duplicate repository")
    stats = Counter()
    events = Counter()

    def rows(repo, path, key):
        endpoint = f"repos/styayur/{repo}/actions/{path}"
        endpoint += ("&" if "?" in endpoint else "?") + "per_page=100"
        result = json.loads(subprocess.check_output(["gh", "api", endpoint]))
        stats["measurement_api_reads"] += 1
        if len(result[key]) != result["total_count"]:
            raise ValueError("Incomplete result. Use a smaller interval or inspect the run separately.")
        return result[key]

    def dt(s):
        return datetime.fromisoformat(s.replace("Z", "+00:00"))

    for repo in args.repositories:
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", repo):
            parser.error("Invalid repository")
        for run in rows(repo, f"runs?created={args.start}..{args.end}", "workflow_runs"):
            events[run["event"]] += 1
            stats["runs"] += 1
            stats["attempts"] += run["run_attempt"]
            stats["incomplete"] += run["status"] != "completed"
            base = "runs/" + str(run["id"])
            for job in rows(repo, base + "/jobs?filter=all", "jobs"):
                if job["started_at"] and job["completed_at"]:
                    duration = dt(job["completed_at"]) - dt(job["started_at"])
                    stats["completed_job_seconds"] += int(duration.total_seconds())
            for artifact in rows(repo, base + "/artifacts", "artifacts"):
                stats["artifacts"] += 1
                stats["artifact_bytes"] += artifact["size_in_bytes"]
    print(json.dumps(dict(start_utc=args.start, end_utc=args.end, events=events,
                          repositories=len(args.repositories), **stats), indent=2))


if __name__ == "__main__":
    main()
