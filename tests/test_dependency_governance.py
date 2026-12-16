import base64
from copy import deepcopy
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import audit_portfolio
import dependency_change as change
import dependency_governance as policy
from dependency_governance import assess, classify, required_checks

REPO = "styayur/portfolio-governance"
PILOTS = json.loads((ROOT / "policy/dependency-governance.json").read_text())["pilots"]
PILOT = PILOTS[REPO]
RUST = PILOTS["styayur/trucli"]
BASE, HEAD = "a" * 40, "b" * 40
REF = "dependabot/pip/pytest-9.2.1"


def pr(**updates):
    return {
        "number": 1, "state": "open", "draft": False, "mergeable_state": "clean",
        "mergeable": True, "auto_merge": None, "commits": 1, "changed_files": 1,
        "user": {"id": 49699333, "login": "dependabot[bot]", "type": "Bot"},
        "title": "Bump pytest from 9.2.0 to 9.2.1",
        "head": {"sha": HEAD, "ref": REF, "repo": {"full_name": REPO}},
        "base": {"sha": BASE, "ref": "main", "repo": {"full_name": REPO}}, **updates,
    }


FILES = [{"filename": "requirements-dev.txt", "status": "modified", "sha": "c" * 40,
          "patch": "@@ -1 +1 @@\n-pytest==9.2.0\n+pytest==9.2.1"}]


def ci(pull=False):
    return {"status": "PASS", "jobs": {"test": 1, "security CodeQL": 2},
            "latest": {"head_sha": HEAD if pull else BASE, "event": "pull_request" if pull else "push",
                       "head_branch": REF if pull else "main", "status": "completed", "id": 100,
                       "conclusion": "success", "path": PILOT["postMergeWorkflowPath"]}}


def inputs():
    checks = {k: 15368 for k in PILOT["requiredChecks"]}
    return dict(pr=pr(), files=deepcopy(FILES), guard={"id": PILOT["rulesetId"], "no_bypass": True,
                "checks": checks}, pilot=deepcopy(PILOT), repository=REPO, base_sha=BASE,
                main_ci=ci(), pr_ci=ci(True), stable=True,
                proof={"base": BASE, "head": HEAD, "verified_bot_commit": True,
                       "workflow_tree": PILOT["reviewedWorkflowTree"], "new_blob": FILES[0]["sha"]},
                runs=[{"id": i, "name": k, "head_sha": HEAD, "app": {"id": 15368},
                       "conclusion": "success", "status": "completed", "html_url": "https://example.org"}
                      for i, k in enumerate(checks, 1)])


def test_patch_requires_real_pin_diff():
    assert classify(pr(), FILES, PILOT) == "patch"
    for extra in ("\n+other", "\n+++stealth", "\n---hidden"):
        assert classify(pr(), [{**FILES[0], "patch": FILES[0]["patch"] + extra}], PILOT) == "unknown"
    assert classify(pr(), [{**FILES[0], "previous_filename": ".github/workflows/ci.yml"}], PILOT) == "workflow"
    assert change.pin_change("PyYAML==6.0.4\n", "PyYAML==6.0.5\n", "pyyaml", "6.0.4", "6.0.5")
    assert not change.pin_change("a==1\n", "a==2\n--index-url x\n", "a", "1", "2")


def test_high_risk_and_unknown_changes_hold():
    assert classify(pr(title="Bump the cargo group with 12 updates"), FILES, PILOT) == "grouped"
    assert classify(pr(body="Addresses CVE-2026-1234"), FILES, PILOT) == "security"
    assert classify(pr(title="Bump uv from 1.0.0 to 1.0.1"), FILES, PILOT) == "toolchain"
    assert classify(pr(title="Bump pytest from 9.2.0 to 9.3.0"), FILES, PILOT) == "minor"
    assert classify(pr(title="Bump pytest from 9.2.0 to 10.0.0"), FILES, PILOT) == "major"
    assert classify(pr(user={"id": 123, "login": "dependabot[bot]"}), FILES, PILOT) == "unknown"
    assert classify(pr(), [{"filename": "deploy/signing.key"}], PILOT) == "privileged"


def test_native_rules_and_check_provenance():
    rules = [{"type": "required_status_checks", "parameters": {
        "strict_required_status_checks_policy": True,
        "required_status_checks": [{"context": k, "integration_id": 15368} for k in PILOT["requiredChecks"]],
    }}]
    assert required_checks(rules, PILOT) == inputs()["guard"]["checks"]
    assert not required_checks(rules * 2, PILOT)
    for extra in ({"context": "extra", "integration_id": 15368}, {"context": "test", "integration_id": 0}):
        drift = deepcopy(rules)
        drift[0]["parameters"]["required_status_checks"].append(extra)
        assert not required_checks(drift, PILOT)
    rules[0]["parameters"]["strict_required_status_checks_policy"] = False
    assert not required_checks(rules, PILOT)
    args = inputs()
    assert assess(**args)["action"] == "WOULD_ALLOW"
    args["runs"].append({**args["runs"][0], "id": 3, "conclusion": "skipped"})
    assert assess(**args)["action"] == "HOLD"


@pytest.mark.parametrize("path,value", [
    ("pr.user.type", "User"), ("pr.user.login", "unknown"), ("pr.user.id", 123),
    ("pr.draft", True), ("pr.draft", None), ("pr.state", "closed"),
    ("pr.base.ref", "dev"), ("pr.base.repo.full_name", "another/repo"),
    ("pr.head.repo.full_name", "elsewhere/fork"), ("pr.head.ref", "user/branch"),
    ("pr.auto_merge", {}), ("pr.commits", 2), ("pr.changed_files", 2), ("pr.mergeable", None),
    ("pr.mergeable_state", "behind"), ("base_sha", "d" * 40), ("stable", False),
    ("proof", None), ("proof.verified_bot_commit", False), ("proof.workflow_tree", "d" * 40),
    ("proof.new_blob", "d" * 40), ("proof.head", BASE), ("proof.base", HEAD),
    ("pilot.productionDeployment", True), ("guard.checks", {}), ("guard.no_bypass", False),
    ("guard.id", 12), ("guard.checks.test", 123), ("pr_ci.status", "FAIL"),
    ("main_ci.status", "FAIL"), ("main_ci.status", "NOT_TESTED"), ("main_ci.status", "BLOCKED"),
    ("main_ci.latest.head_sha", HEAD), ("main_ci.latest.path", "ci.yml"),
    ("main_ci.latest.event", "pull_request"), ("main_ci.jobs", {}), ("pr_ci.jobs.test", 42),
    ("runs.0.status", "in_progress"), ("runs.0.head_sha", BASE), ("runs.0.app.id", 8),
    ("runs.0.conclusion", "skipped"), ("runs", []), ("files.0.filename", ".github/workflows/ci.yml"),
    ("pr.title", "Bump pytest from 9.2.0 to 9.2.1-rc1"), ("pr.body", "GHSA-1111-2222-3333"),
])
def test_each_gate_fails_closed(path, value):
    args = inputs()
    node = args
    *keys, key = path.split(".")
    for k in keys:
        node = node[int(k) if k.isdigit() else k]
    node[key] = value
    assert assess(**args)["action"] == "HOLD"


def test_lockfile_requires_a_single_reachable_registry_leaf():
    before = """version = 4
[[package]]
name = "trucli"
version = "1.0.0"
dependencies = ["colorchoice"]
[[package]]
name = "colorchoice"
version = "1.0.5"
source = "registry+https://github.com/rust-lang/crates.io-index"
checksum = "{}"
""".format("1" * 64)
    after = before.replace("1.0.5", "1.0.6").replace("1" * 64, "2" * 64)
    def valid(text):
        return change.cargo_change(before, text, "colorchoice", "1.0.5", "1.0.6", RUST)
    assert valid(after)
    assert not valid(after.replace("1.0.0", "1.0.1"))
    assert not valid(after.replace("2" * 64, "1" * 64))
    assert not valid(after + 'dependencies = ["trucli"]\n')
    for bad in (after.replace("github.com", "elsewhere"), after.replace('["colorchoice"]', '[]'),
                after + '[[package]]\nname = "colorchoice"\n'):
        with pytest.raises(ValueError):
            valid(bad)


@pytest.mark.parametrize("pages", [[], [{}], [{"total_count": 2, "jobs": [{"id": 1}]}],
                                   [{"total_count": 2, "jobs": [{"id": 1}]}] * 2,
                                   [{"total_count": 0, "jobs": []}],
                                   {"_error": "Forbidden", "_http_status": 403}])
def test_incomplete_pages_cannot_report_success(monkeypatch, pages):
    monkeypatch.setattr(audit_portfolio, "run_gh", lambda *args: pages)
    with pytest.raises(ValueError):
        policy.collection("jobs", "jobs")


def test_no_push_is_not_success_and_dispatch_requires_exact_sha_and_jobs(monkeypatch):
    latest = {**ci()["latest"], "run_attempt": 1, "created_at": "2026-01-01", "html_url": "run"}
    jobs = [{"name": k, "id": i, "run_id": 100, "head_sha": BASE, "status": "completed",
             "conclusion": "success", "html_url": "job"} for k, i in ci()["jobs"].items()]
    live = [{**latest, "head_sha": HEAD}]
    monkeypatch.setattr(policy, "collection", lambda p, k: jobs if k == "jobs" else live)
    def status():
        return policy.native_ci("root", PILOT, BASE, "main")["status"]
    assert status() == "NOT_TESTED"
    live.append({**latest, "event": "workflow_dispatch"})
    assert status() == "PASS"
    jobs[0]["conclusion"] = "skipped"
    assert status() == "BLOCKED"


def test_proof_requires_signed_parent_and_complete_git_content(monkeypatch):
    root = f"repos/{REPO}"
    docs = {}

    def entry(value):
        raw = value.encode()
        oid = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False).hexdigest()
        docs[f"{root}/git/blobs/{oid}"] = {"sha": oid, "encoding": "base64",
                                          "content": base64.b64encode(raw).decode(), "size": len(raw)}
        return {"sha": oid, "type": "blob", "path": "requirements-dev.txt", "mode": "100644"}

    directory = {"sha": "e" * 40, "type": "tree", "path": ".github", "mode": "040000"}
    before, after = entry("pytest==9.2.0\n"), entry("pytest==9.2.1\n")
    docs[f"{root}/git/trees/{BASE}"] = {"truncated": False, "tree": [before, directory]}
    docs[f"{root}/git/trees/{HEAD}"] = {"truncated": False, "tree": [after, directory]}
    docs[f"{root}/git/trees/{directory['sha']}"] = {"truncated": False, "tree": [
        {"sha": PILOT["reviewedWorkflowTree"], "path": "workflows", "type": "tree"}]}
    commit = {"sha": HEAD, "parents": [{"sha": BASE}], "author": pr()["user"],
              "committer": {"login": "web-flow"},
              "commit": {"verification": {"verified": True}, "message": pr()["title"]}}
    docs[f"{root}/commits/{HEAD}"] = commit
    monkeypatch.setattr(change, "read", docs.__getitem__)
    def proof():
        return change.dependency_proof(root, pr(), [{**FILES[0], "sha": after["sha"]}], PILOT, BASE)
    assert proof()["verified_bot_commit"]
    commit["commit"]["verification"]["verified"] = False
    assert not proof()
    commit["commit"]["verification"]["verified"] = True
    commit["parents"][0]["sha"] = HEAD
    assert not proof()
    commit["parents"][0]["sha"] = BASE
    docs[f"{root}/git/trees/{HEAD}"]["tree"][0] = after = entry("pytest==9.2.1\ninjected==1\n")
    assert not proof()
    docs[f"{root}/git/trees/{HEAD}"]["truncated"] = True
    with pytest.raises(ValueError):
        proof()


@pytest.mark.parametrize("drift", ["head", "base", "rule", "main_ci", "pr_ci", "draft", "denied", "none"])
def test_observation_rechecks_mutable_state(monkeypatch, drift):
    args = inputs()
    snapshot = (BASE, args["guard"], ci())
    again = deepcopy(snapshot)
    if drift == "base":
        again = (HEAD, *again[1:])
    if drift == "rule":
        again[1]["no_bypass"] = False
    if drift == "main_ci":
        again[2]["status"] = "FAIL"
    snapshots = iter([snapshot, again])
    monkeypatch.setattr(policy, "baseline", lambda *a: next(snapshots))
    old, fresh = pr(), pr()
    if drift == "head":
        fresh["head"]["sha"] = BASE
    if drift == "draft":
        fresh["draft"] = True
    if drift == "denied":
        fresh = {"_error": "denied"}
    reads = iter([[old], old, deepcopy(FILES), fresh])
    monkeypatch.setattr(policy, "read", lambda *a, **kw: next(reads))
    monkeypatch.setattr(policy, "dependency_proof", lambda *a: args["proof"])
    checks = iter([(ci(True), args["runs"]), (ci(True), [] if drift == "pr_ci" else args["runs"])])
    monkeypatch.setattr(policy, "pr_evidence", lambda *a: next(checks))
    result = policy.observe_repository(REPO, PILOT)
    assert result["pull_requests"][0]["action"] == ("WOULD_ALLOW" if drift == "none" else "HOLD")
    assert result["status"] == ("PASS" if drift == "none" else "PARTIAL")


def test_revision_pin_requires_explicit_live_authority():
    detail = dict(id=123, source=REPO, target="branch", enforcement="active",
                  conditions={"ref_name": {"include": ["~DEFAULT_BRANCH"]}}, rules=[{"type": "deletion"}])
    digest = hashlib.sha256(json.dumps(detail, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    spec = {"reviewedRuleset": {"version": 2, "updatedAt": "2026-01-01T08:00:00+08:00", "sha256": digest}}
    detail.update(updated_at="2026-01-01T00:00:00Z")
    assert policy.ruleset_visibility(detail, spec)["no_bypass"] is None
    detail.update(current_user_can_bypass="never")
    assert policy.ruleset_visibility(detail, spec)["no_bypass"] is None
    detail.update(bypass_actors=[])
    assert policy.ruleset_visibility(detail, spec)["no_bypass"] is True
    for edit in (dict(enforcement="disabled"), dict(rules=[]), dict(conditions={}),
                 dict(updated_at="2026-01-01T00:00:00.001Z"), dict(bypass_actors=[{}]),
                 dict(current_user_can_bypass="always"), dict(bypass_actors=None)):
        with pytest.raises(ValueError):
            policy.ruleset_visibility({**detail, **edit}, spec)


@pytest.mark.parametrize("category,expected", [
    ("workflow", "HOLD_ONLY"), ("grouped", "HOLD_ONLY"), ("unknown", "PARTIAL"),
    ("patch", "PARTIAL"), (None, "PARTIAL"),
])
def test_hidden_bypass_never_permits_patches(monkeypatch, category, expected):
    args = inputs()
    args["guard"]["no_bypass"] = None
    assert assess(**args)["action"] == "HOLD"
    monkeypatch.setattr(policy, "baseline", lambda *a: (BASE, args["guard"], ci()))
    monkeypatch.setattr(policy, "read", lambda *a, **k: [pr()] if category else [])
    monkeypatch.setattr(policy, "proposal", lambda *a: {"category": category, "action": "HOLD"})
    result = policy.observe_repository(REPO, PILOT)
    assert result["admission_status"] == "BLOCKED"
    assert result["status"] == expected
    assert result["native_rules_confirmed"] is False
