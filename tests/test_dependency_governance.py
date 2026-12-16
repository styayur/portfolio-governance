import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from dependency_governance import assess, classify, required_checks

REPO = "styayur/portfolio-governance"
PILOT = {
    "defaultBranch": "main", "safeManifestPaths": ["requirements-dev.txt"],
    "requiredChecks": ["test"], "requiredChecksAppId": 15368, "productionDeployment": False,
}


def pr(**updates):
    return {
        "number": 1, "state": "open", "draft": False, "mergeable_state": "clean",
        "user": {"id": 49699333, "login": "dependabot[bot]"},
        "title": "Bump pytest from 9.2.0 to 9.2.1",
        "head": {"sha": "new", "repo": {"full_name": REPO}},
        "base": {"sha": "base", "ref": "main"}, **updates,
    }


FILES = [{"filename": "requirements-dev.txt", "status": "modified",
          "patch": "@@ -1 +1 @@\n-pytest==9.2.0\n+pytest==9.2.1"}]
CHECK = {"id": 1, "name": "test", "head_sha": "new", "app": {"id": 15368},
         "conclusion": "success", "html_url": "https://github.com/example/check"}


def test_patch_requires_real_pin_diff():
    assert classify(pr(), FILES, PILOT) == "patch"
    assert classify(pr(), [{**FILES[0], "patch": "-pytest==9.2.0\n+pytest==9.2.1\n+other"}], PILOT) == "unknown"
    assert classify(pr(), [{**FILES[0], "previous_filename": ".github/workflows/ci.yml"}], PILOT) == "workflow"


def test_high_risk_and_unknown_changes_hold():
    assert classify(pr(title="Bump the cargo group with 12 updates"), FILES, PILOT) == "grouped"
    assert classify(pr(body="Addresses CVE-2026-1234"), FILES, PILOT) == "security"
    assert classify(pr(title="Bump uv from 1.0.0 to 1.0.1"), FILES, PILOT) == "toolchain"
    assert classify(pr(title="Bump pytest from 9.2.0 to 9.3.0"), FILES, PILOT) == "minor"
    assert classify(pr(title="Bump pytest from 9.2.0 to 10.0.0"), FILES, PILOT) == "major"
    assert classify(pr(user={"id": 123, "login": "dependabot[bot]"}), FILES, PILOT) == "unknown"


def test_checks_are_native_strict_and_bound_to_current_head():
    rules = [{"type": "required_status_checks", "parameters": {
        "strict_required_status_checks_policy": True,
        "required_status_checks": [{"context": "test", "integration_id": 15368}],
    }}]
    checks = required_checks(rules, PILOT)
    assert checks == {"test": 15368}
    assert assess(pr(), FILES, checks, [CHECK], PILOT, REPO, "base")["action"] == "WOULD_ALLOW"
    assert assess(pr(), FILES, checks, [CHECK], PILOT, REPO, "drifted")["action"] == "HOLD"
    assert assess(pr(), FILES, checks, [{**CHECK, "head_sha": "old"}], PILOT, REPO, "base")["action"] == "HOLD"
    assert assess(pr(), FILES, checks, [{**CHECK, "id": 2, "conclusion": "skipped"}, CHECK], PILOT, REPO, "base")["action"] == "HOLD"
    rules[0]["parameters"]["strict_required_status_checks_policy"] = False
    assert required_checks(rules, PILOT) == {}


def test_deployment_and_fork_are_held():
    checks = {"test": 15368}
    assert assess(pr(), FILES, checks, [CHECK], {**PILOT, "productionDeployment": True}, REPO, "base")["action"] == "HOLD"
    fork = pr(head={"sha": "new", "repo": {"full_name": "elsewhere/fork"}})
    assert assess(fork, FILES, checks, [CHECK], PILOT, REPO, "base")["action"] == "HOLD"
