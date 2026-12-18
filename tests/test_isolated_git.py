"""Real Git objects and refs in a temporary local repository, no GitHub credentials."""
import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from git_journal import GitJournal
from incident_store import Journal, incident
from isolated_repair import execute, PATH, ORIGINAL, TARGET


class LocalTarget:
    def __init__(self, path):
        self.git = GitJournal(path, create=True)
        self.drafts = []
        self.base = self.write("main", None, ORIGINAL)

    def write(self, name, parent, data):
        run = self.git.run
        blob = run("hash-object", "-w", "--stdin", data=data).decode()
        folder = run("mktree", data=f"100644 blob {blob}\tCargo.lock\n".encode()).decode()
        tree = run("mktree", data=f"040000 tree {folder}\tfixtures\n".encode()).decode()
        parents = ["-p", parent] if parent else []
        sha = run("commit-tree", tree, *parents, "-m", "Fixture").decode()
        run("update-ref", "refs/heads/" + name, sha, "0"*40)
        return sha

    def head(self):
        return self.tip("main")

    def tip(self, name):
        return self.git.run("rev-parse", "refs/heads/" + name).decode()

    def draft_exists(self, branch):
        return branch in self.drafts

    def draft(self, branch, base):
        assert self.head() == base
        self.drafts.append(branch)
        return len(self.drafts)

    def read(self, commit, path):
        assert path == PATH
        blob = self.git.run("rev-parse", commit + ":" + path).decode()
        return self.git.run("cat-file", "blob", blob, raw=True)

    def branch(self, branch, head, path, data):
        assert path == PATH and head == self.head()
        return self.write(branch, head, data)

    def changed(self, head, commit):
        return self.git.run("diff", "--name-only", head, commit).decode().splitlines()


def test_local_branch_and_mock_draft(tmp_path):
    target = LocalTarget(tmp_path / "target.git")
    journal = Journal(tmp_path / "journal.db", create=True)
    day = "2026-12-19"
    record = incident(1, 2, target.head(), target.head(), "DEPENDENCY_FAILURE",
                      "fixture", 3, day + "T00:00:00Z")
    record.update(retry_budget=1, autonomy_state="ISOLATED", breaker_state="CLEAR", authorization_scope=[PATH])
    key = record["incident_id"]
    journal.commit(1, "discover", lambda s: s["incidents"].update({key: record}))
    assert execute(journal, key, target, day) == 1
    with pytest.raises(ValueError):
        execute(Journal(journal.path), key, target, day)
    assert target.head() == target.base and target.read(target.base, PATH) == ORIGINAL
    assert target.drafts == ["fixture/" + key]
    assert target.read(target.tip(target.drafts[0]), PATH) == TARGET
    assert journal.read()[1]["incidents"][key]["remediation_state"] == "EVIDENCE_RECORDED"
