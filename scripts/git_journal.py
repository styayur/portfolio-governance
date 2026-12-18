"""Isolated Git CAS backend. Only a dedicated local bare repository, never a remote."""
import json
import os
from pathlib import Path
import re
import subprocess

from incident_store import digest, empty, validate, transition

REF = "refs/heads/incident-state"


class GitJournal:
    """Commit immutable snapshots to a single local ref, with an independent receipt per operation."""

    def __init__(self, directory, create=False):
        self.path = Path(directory).resolve()
        if create:
            self.path.mkdir(mode=0o700, exist_ok=False)
            self.run("init", "--bare", "--quiet", "--object-format=sha1", ".")
        if (self.run("rev-parse", "--is-bare-repository") != b"true"
                or Path(self.run("rev-parse", "--absolute-git-dir").decode()).resolve() != self.path
                or self.run("remote")):
            raise ValueError("Requires an isolated local bare repository")
        if create:
            self._publish(None, "initialize", empty())

    def run(self, *args, data=None, raw=False):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                   GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid",
                   GIT_NO_REPLACE_OBJECTS="1", GIT_ALLOW_PROTOCOL="")
        output = subprocess.check_output(["git", "-c", "core.hooksPath=" + os.devnull, *args],
                                       input=data, cwd=self.path, env=env,
                                       stderr=subprocess.DEVNULL, timeout=15)
        return output if raw else output.strip()

    def tip(self):
        return self.run("rev-parse", "--verify", REF).decode()

    def snapshot(self, oid):
        if not re.fullmatch("[0-9a-f]{40}", oid):
            raise ValueError("Invalid revision")
        state = json.loads(self.run("cat-file", "blob", oid + ":state.json"))
        receipt = json.loads(self.run("cat-file", "blob", oid + ":receipt.json"))
        parent = self.run("show", "--no-patch", "--format=%P", oid).decode()
        if receipt["parent"] != (parent or None) or receipt["checksum"] != digest(state):
            raise ValueError("Invalid state receipt")
        validate(state)
        return state, receipt

    def read(self):
        head = self.tip()
        state, _ = self.snapshot(head)
        return head, state

    def _publish(self, parent, op, state):
        validate(state)
        receipt = dict(parent=parent, operation=digest(op), checksum=digest(state))
        entries = []
        for name, item in (("state.json", state), ("receipt.json", receipt)):
            raw = json.dumps(item, sort_keys=True, allow_nan=False).encode()
            oid = self.run("hash-object", "-w", "--stdin", data=raw).decode()
            entries.append(f"100644 blob {oid}\t{name}\n")
        tree = self.run("mktree", data="".join(sorted(entries)).encode()).decode()
        parents = ["-p", parent] if parent else []
        oid = self.run("commit-tree", tree, *parents, "-m", "Isolated journal snapshot").decode()
        # One atomic compare-and-swap. A timeout requires checking receipts, not retrying.
        self.run("update-ref", REF, oid, parent or "0"*40)
        return oid

    def commit(self, expected, op, change):
        head, state = self.read()
        if expected != head:
            raise ValueError("Stale revision")
        cursor = head
        while cursor:
            _, receipt = self.snapshot(cursor)
            if receipt["operation"] == digest(op):
                raise ValueError("Replay")
            cursor = receipt["parent"]
        transition(state, change)
        return self._publish(head, op, state)
