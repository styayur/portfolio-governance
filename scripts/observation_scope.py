"""Use only explicitly reviewed ID/name pairs, before and after token issuance."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def verify(expected, rows, exact):
    if not expected or not all(re.fullmatch(r"[A-Za-z0-9_.-]+", k) and type(v) is int
                               for k, v in expected.items()):
        raise ValueError("Invalid inventory")
    observed = {r["name"]: r["id"] for r in rows
                if r.get("private") is False and r.get("visibility") == "public"
                and r["owner"]["id"] == 324560549 and r["owner"]["login"] == "styayur"}
    if (not expected.items() <= observed.items() or len(set(expected.values())) != len(expected)
            or (exact and (len(rows) != len(expected) or expected != observed))):
        raise ValueError("Scope mismatch")
    return ",".join(sorted(expected))


def main():
    expected = json.loads(Path("policy/observation-scope.json").read_text())
    exact = sys.argv[1:] == ["token"]
    endpoint = "installation/repositories" if exact else "users/styayur/repos"
    result = json.loads(subprocess.check_output(
        ["gh", "api", "--method", "GET", endpoint + "?per_page=100"],
        stderr=subprocess.DEVNULL, timeout=45))
    if exact and result["total_count"] != len(expected):
        raise ValueError("Unexpected token size")
    names = verify(expected, result["repositories"] if exact else result, exact)
    if not exact:
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            print("repositories=" + names, file=output)
    print("Effective scope MATCH" if exact else "Public ID inventory verified")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit("Scope verification failed. Token use blocked.")

