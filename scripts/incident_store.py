"""Restricted journal. Local SQLite for isolation, no connection to production runners."""
from contextlib import closing
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import re

from operations import REVISION

FAULTS = set("""TRANSIENT_NETWORK PLATFORM_TEMPORARY RATE_LIMIT PERMISSION_DENIED
TEST_REGRESSION BUILD_REGRESSION SECURITY_FAILURE LICENSE_FAILURE POLICY_FAILURE
DEPENDENCY_FAILURE STALE_HEAD UNKNOWN""".split())


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()


def incident(repo, workflow, head, revision, fault, job, run, now):
    if fault not in FAULTS or any(type(n) != int or n < 1 for n in (repo, workflow, run)):
        raise ValueError("Invalid observation")
    fingerprint = digest([fault, job])
    key = digest([repo, workflow, head, revision, fingerprint, run])
    return dict(incident_id=key, repository_id=repo, workflow_id=workflow, fault_fingerprint=fingerprint,
                created_at=now, first_seen=now, last_seen=now, affected_head=head, workflow_revision=revision,
                policy_revision=REVISION, runtime_health="FAILED", governance_evidence="UNKNOWN",
                remediation_state="DISCOVERED", autonomy_state="OBSERVE_ONLY", attempts=[],
                retry_budget=0, retry_after=None, repair_pr=None, authorization_scope=[],
                breaker_state="UNKNOWN", recovery_evidence=None, fault=fault, run_id=run)


def empty():
    return dict(version=2, incidents={}, locks=[], pending={}, usage={}, notices={}, grants=[], revocations=[])


def validate(state):
    if state.get("version") != 2 or not empty().keys() <= state.keys():
        raise ValueError("Unsupported state")
    schema = json.loads((Path(__file__).resolve().parents[1] /
                         "docs/assurance-ii/INCIDENT_LEDGER_SCHEMA.json").read_text())
    for key, item in state["incidents"].items():
        if (not item.keys() >= set(schema["required"]) or not schema["properties"].keys() >= item.keys()
                or item["incident_id"] != key or item["fault"] not in FAULTS):
            raise ValueError("Invalid incident")
        for name, value in item.items():
            rule = schema["properties"][name]
            types = rule.get("type", "string")
            expected = types if isinstance(types, list) else [types]
            kind = {str: "string", list: "array", int: "integer", dict: "object", type(None): "null"}.get(type(value))
            if kind not in expected:
                raise ValueError("Invalid field type")
            if kind == "string":
                if not value or ("pattern" in rule and not re.fullmatch(rule["pattern"], value)):
                    raise ValueError("Invalid field")
                if rule.get("format") == "date-time" and not datetime.fromisoformat(value.replace("Z", "+00:00")).tzinfo:
                    raise ValueError("Missing timezone")
            if kind == "integer" and not rule.get("minimum", 0) <= value <= rule.get("maximum", value):
                raise ValueError("Out of bounds")
            if kind == "array" and not all(isinstance(v, str) for v in value):
                raise ValueError("Invalid list")
    if not set(state["pending"]) <= state["incidents"].keys():
        raise ValueError("Orphan reservation")


def migrate(old):
    # A legacy snapshot has no trustworthy counter or authorization data.
    if old.get("version") != 1 or not isinstance(old.get("incidents"), dict):
        raise ValueError("Unknown legacy format")
    return dict(empty(), legacy=old["incidents"], locks=["migration_review"])


def transition(state, change):
    locks = set(state["locks"])
    revoked = set(state["revocations"])
    grants = deepcopy(state["grants"])
    prior = deepcopy(state["incidents"])
    usage = dict(state["usage"])
    change(state)
    validate(state)
    for key, before in prior.items():
        current = state["incidents"].get(key)
        if (not current or any(current[k] != before[k] for k in
                ("incident_id", "repository_id", "workflow_id", "run_id", "fault", "fault_fingerprint",
                 "affected_head", "workflow_revision", "policy_revision", "authorization_scope", "autonomy_state"))
                or current["retry_budget"] > before["retry_budget"]
                or current["attempts"][:len(before["attempts"])] != before["attempts"]
                or (before["breaker_state"] != "CLEAR" and current["breaker_state"] == "CLEAR")):
            raise ValueError("Protected incident")
    if (not locks.issubset(state["locks"]) or not revoked.issubset(state["revocations"])
            or state["grants"] != grants or any(state["usage"].get(k, -1) < v for k, v in usage.items())):
        raise ValueError("Protected control")


class Journal:
    def __init__(self, path, create=False):
        self.path = Path(path).resolve()
        if create:
            self.path.touch(mode=0o600, exist_ok=False)
            with closing(self.connect()) as db:
                db.execute("CREATE TABLE journal(seq INTEGER PRIMARY KEY, op TEXT UNIQUE, "
                           "stamp TEXT, state TEXT, hash TEXT)")
                self.commit(0, "initialize", lambda state: None)

    def connect(self):
        return sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, timeout=5)

    @staticmethod
    def verify(db):
        prev, seq, state = "", 0, empty()
        for i, op, stamp, payload, checksum in db.execute("SELECT * FROM journal ORDER BY seq"):
            if i != seq + 1 or digest([prev, i, op, stamp, payload]) != checksum:
                raise ValueError("Corrupt journal")
            state = json.loads(payload)
            validate(state)
            prev, seq = checksum, i
        return seq, state, prev

    def read(self):
        with closing(self.connect()) as db:
            seq, state, _ = self.verify(db)
            if not seq:
                raise ValueError("Missing genesis")
            return seq, state

    def backup(self, target):
        Path(target).touch(mode=0o600, exist_ok=False)
        with closing(self.connect()) as db, closing(sqlite3.connect(target)) as dest:
            db.backup(dest)
            self.verify(dest)

    def commit(self, expected, op, change):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            seq, state, prev = self.verify(db)
            if db.execute("SELECT 1 FROM journal WHERE op=?", (op,)).fetchone():
                raise ValueError("Replay")
            if expected != seq or (not seq and op != "initialize"):
                raise ValueError("Stale revision")
            transition(state, change)
            stamp = datetime.now(timezone.utc).isoformat()
            payload = json.dumps(state, sort_keys=True, allow_nan=False)
            row = [seq + 1, op, stamp, payload]
            db.execute("INSERT INTO journal VALUES(?,?,?,?,?)", (*row, digest([prev, *row])))
            return seq + 1


def reserve(state, key, kind, day):
    """Charge once before invoking an isolated adapter. Uncertain effects stay pending."""
    item = state["incidents"][key]
    if kind not in ("rerun", "repair") or item["attempts"] or state["locks"] or state["pending"]:
        raise ValueError("Locked or already attempted")
    if item["autonomy_state"] != "ISOLATED" or item["breaker_state"] != "CLEAR":
        raise ValueError("No sandbox admission")
    if kind == "rerun" and item["fault"] not in {"TRANSIENT_NETWORK", "PLATFORM_TEMPORARY"}:
        raise ValueError("Non-transient")
    counters = [day, f"{day}/{item['repository_id']}"]
    if item["retry_budget"] != 1 or any(state["usage"].get(k, 0) >= 1 for k in counters):
        raise ValueError("Budget unavailable")
    for k in counters:
        state["usage"][k] = 1
    item["retry_budget"] = 0
    item["attempts"].append(kind)
    state["pending"][key] = kind


def notice(state, key, level):
    if level not in {"CRITICAL", "ACTION_REQUIRED", "DEGRADED", "INFORMATIONAL", "RECOVERED"}:
        raise ValueError("Invalid severity")
    if state["notices"].get(key) == level:
        return None
    state["notices"][key] = level
    return "immediate" if level in {"CRITICAL", "ACTION_REQUIRED"} else "digest"
