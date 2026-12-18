"""Offline adapter contract for one trailing newline in a synthetic fixture."""
import hashlib
from incident_store import reserve

PATH = "fixtures/Cargo.lock"
ORIGINAL = b"# isolated lockfile fixture\nversion = 4"
TARGET = ORIGINAL + b"\n"


def plan(item, content):
    if (content != ORIGINAL or item["fault"] != "DEPENDENCY_FAILURE"
            or item["autonomy_state"] != "ISOLATED" or item["authorization_scope"] != [PATH]):
        raise ValueError("Unsupported change")
    return dict(repository_id=item["repository_id"], head=item["affected_head"],
                evidence=item["fault_fingerprint"], paths=[PATH], maximum_added_bytes=1,
                check="exact fixture bytes and final LF", effect="isolated branch and draft",
                rollback="close isolated draft and discard fixture branch",
                authorization="offline fixture only", target=hashlib.sha256(TARGET).hexdigest())


def execute(db, key, adapter, day):
    seq, state = db.read()
    item = state["incidents"][key]
    if item["remediation_state"] != "DISCOVERED" or state["locks"]:
        raise ValueError("Reconcile before another action")
    head = item["affected_head"]
    branch = "fixture/" + key

    def advance(stage, **fields):
        nonlocal seq

        def change(current):
            if current["locks"]:
                raise ValueError("Breaker")
            current["incidents"][key].update(fields, remediation_state=stage)
            if stage == "POLICY_APPROVED":
                reserve(current, key, "repair", day)
            if stage == "EVIDENCE_RECORDED":
                del current["pending"][key]

        seq = db.commit(seq, key + "/" + stage, change)

    if adapter.head() != head or adapter.draft_exists(branch):
        raise ValueError("Stale or duplicate")
    content = adapter.read(head, PATH)
    advance("DIAGNOSED")
    proposal = plan(item, content)
    advance("PLAN_CREATED", plan=proposal)
    if proposal != plan(item, adapter.read(head, PATH)) or adapter.head() != head:
        raise ValueError("Plan drift")
    advance("POLICY_APPROVED")
    commit = adapter.branch(branch, head, PATH, TARGET)
    advance("BRANCH_CREATED", branch_commit=commit)
    if adapter.changed(head, commit) != [PATH] or adapter.read(commit, PATH) != TARGET:
        raise ValueError("Test failed")
    advance("TESTED")
    if adapter.head() != head or adapter.tip(branch) != commit or adapter.draft_exists(branch):
        raise ValueError("Reconciliation required")
    number = adapter.draft(branch, head)
    if type(number) != int or number < 1:
        raise ValueError("Unknown draft result")
    advance("DRAFT_PR_CREATED", repair_pr=number)
    advance("EVIDENCE_RECORDED")
    return number
