from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from incident_store import Journal, incident, reserve, notice, migrate
from isolated_repair import execute, PATH, ORIGINAL

DAY = "2026-12-19"


def setup_store(tmp_path, fault="TRANSIENT_NETWORK"):
    store = Journal(tmp_path / "state.db", create=True)
    item = incident(1, 2, "a"*40, "b"*40, fault, "fixture", 3, DAY + "T00:00:00Z")
    item.update(retry_budget=1, autonomy_state="ISOLATED", breaker_state="CLEAR", authorization_scope=[PATH])
    key = item["incident_id"]
    store.commit(1, key, lambda s: s["incidents"].update({key: item}))
    return store, key


def test_cas_restart_and_uncertain_rerun(tmp_path):
    db, key = setup_store(tmp_path)

    def worker(i):
        try:
            return Journal(db.path).commit(2, str(i), lambda s: reserve(s, key, "rerun", DAY))
        except ValueError:
            return None

    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(worker, [1, 2])).count(3) == 1
    loaded = Journal(db.path)
    seq, state = loaded.read()
    assert seq == 3 and state["pending"] == {key: "rerun"} and state["usage"][DAY] == 1
    with pytest.raises(ValueError):
        loaded.commit(seq, "another", lambda s: reserve(s, key, "rerun", DAY))
    with pytest.raises(ValueError, match="Replay"):
        loaded.commit(seq, key, lambda s: None)
    loaded.backup(tmp_path / "copy.db")
    assert Journal(tmp_path / "copy.db").read() == (seq, state)
    with db.connect() as conn:
        conn.execute("UPDATE journal SET state = '{}' WHERE seq = 2")
    with pytest.raises(ValueError, match="Corrupt"):
        db.read()


def test_breaker_and_notices(tmp_path):
    db, key = setup_store(tmp_path)
    db.commit(2, "manual", lambda s: s["locks"].append("owner"))
    with pytest.raises(ValueError):
        db.commit(3, "clear", lambda s: s["locks"].clear())
    state = Journal(db.path).read()[1]
    assert state["locks"] == ["owner"]
    for field, value in (("authorization_scope", ["unsafe"]), ("attempts", [1]), ("autonomy_state", "ACTIVE")):
        with pytest.raises(ValueError):
            db.commit(3, "escalate", lambda s: s["incidents"][key].update({field: value}))
    assert notice(state, key, "CRITICAL") == "immediate"
    assert notice(state, key, "CRITICAL") is None
    assert notice(state, key, "RECOVERED") == "digest"
    assert migrate(dict(version=1, incidents={}))["locks"]


class Fixture:
    calls = 0

    def head(self):
        return "a"*40

    def draft_exists(self, branch):
        return self.calls > 0

    def branch(self, branch, head, path, data):
        self.data = data
        return "c"*40

    def changed(self, head, commit):
        return [PATH]

    def read(self, commit, path):
        return ORIGINAL if commit == self.head() else self.data

    def tip(self, branch):
        return "c"*40

    def draft(self, branch, head):
        self.calls += 1
        if self.interrupt:
            raise TimeoutError
        return 7


@pytest.mark.parametrize("interrupt", [True, False])
def test_fixture(tmp_path, interrupt):
    db, key = setup_store(tmp_path, "DEPENDENCY_FAILURE")
    fixture = Fixture()
    fixture.interrupt = interrupt
    if interrupt:
        with pytest.raises(TimeoutError):
            execute(db, key, fixture, DAY)
    else:
        assert execute(db, key, fixture, DAY) == 7
    with pytest.raises(ValueError):
        execute(Journal(db.path), key, fixture, DAY)
    state = db.read()[1]
    assert fixture.calls == 1 and (key in state["pending"]) == interrupt
    assert state["incidents"][key]["repair_pr"] == (None if interrupt else 7)


def test_private_journal_excluded(tmp_path):
    from public_export import export
    db, key = setup_store(tmp_path)
    db.commit(2, "marker", lambda s: s["locks"].append("PRIVATE_MARKER"))
    (tmp_path / "incidents.json").write_text(json.dumps(db.read()[1]["incidents"]))
    export(tmp_path)
    for path in (tmp_path / "publish").iterdir():
        assert "PRIVATE_MARKER" not in path.read_text() and key not in path.read_text()

def test_isolated_retry_reservation(tmp_path):
    from isolation_checks import GUARDS, MONITORS, classify, exercise, watchdog
    db, key = setup_store(tmp_path)
    facts = dict(db.read()[1]["incidents"][key], **dict.fromkeys(GUARDS, True), runner_network=True)
    calls = []
    for k in GUARDS:
        with pytest.raises(ValueError):
            exercise(db, key, lambda: dict(facts, **{k: None}), calls.append, DAY)
    assert classify(dict(facts, test=True)) == "UNKNOWN"
    assert classify(dict(facts, rate_limited=True)) == "RATE_LIMIT"
    assert classify(dict(facts, security_clear=False)) == "SECURITY_FAILURE"
    exercise(db, key, lambda: facts, calls.append, DAY)
    with pytest.raises(ValueError):
        exercise(Journal(db.path), key, lambda: facts, calls.append, DAY)
    assert calls == [3]
    assert watchdog({})["reasons"] == list(MONITORS)
    assert not watchdog(dict.fromkeys(MONITORS, True))["stop"]


def test_unacknowledged_state_write_and_rollback(tmp_path):
    db, key = setup_store(tmp_path)
    db.commit(2, "reservation", lambda s: reserve(s, key, "rerun", DAY))

    def crash(state):
        del state["pending"][key]
        raise OSError("failed commit")

    with pytest.raises(OSError):
        db.commit(3, "complete", crash)
    assert Journal(db.path).read()[1]["pending"][key] == "rerun"
    with pytest.raises(ValueError):
        db.commit(2, "reservation", lambda s: reserve(s, key, "rerun", DAY))


def test_restart_in_fresh_process(tmp_path):
    import subprocess
    db, key = setup_store(tmp_path)
    db.commit(2, "trip", lambda state: state["locks"].append("owner"))
    subprocess.run([sys.executable, "-c",
                    "from incident_store import Journal; import sys; "
                    "seq,state=Journal(sys.argv[1]).read(); "
                    "assert seq==3 and state['locks']==['owner'] and sys.argv[2] in state['incidents']",
                    str(db.path), key], cwd=Path(__file__).resolve().parents[1] / "scripts", check=True)
    with pytest.raises(ValueError):
        db.commit(3, "invalid", lambda s: s["incidents"][key].update(retry_budget=2))


def test_replay_excludes_future(monkeypatch):
    import shadow_replay as replay
    repo = dict(id=1)
    head = "a"*40
    event = dict(head_sha=head, head_repository=repo, repository=repo, event="pull_request",
                 run_attempt=1, conclusion="success", pull_requests=[dict(number=2)],
                 path=".github/workflows/native-automerge.yml", updated_at="2026-01-02T00:00:00Z")
    records = [dict(head_sha=head, app=dict(id=15368), id=i, completed_at=f"2026-01-0{i}T00:00:00Z")
               for i in (1, 3)]
    responses = iter([event, [dict(sha=head)], dict(check_runs=records),
                      dict(sha=head, files=[dict(filename=".github/workflows/test.yml")])])
    monkeypatch.setattr(replay, "read", lambda *args: next(responses))
    decision = replay.replay("example", 2, 1)
    assert decision["available"] == [1] and not decision["eligible"] and decision["label"] == "UNSAFE"

def test_accounting_window():
    from assurance_cost import measure

    def fetch(repo, path):
        if "/jobs?" in path:
            return dict(total_count=1, jobs=[dict(started_at="2026-01-01T00:00:00Z",
                                                  completed_at="2026-01-01T00:00:10Z")])
        if "/artifacts?" in path:
            return dict(total_count=1, artifacts=[dict(size_in_bytes=8)])
        return dict(total_count=1, workflow_runs=[dict(id=1, status="completed", run_attempt=2)])

    costs = measure("start", "end", fetch)
    assert costs["requests"] == 12 and costs["rerun_share"] == 0.5
    assert costs["completed_job_seconds"] == 40 and costs["artifact_bytes"] == 32
    with pytest.raises(ValueError):
        measure("start", "end", lambda *args: dict(total_count=1, workflow_runs=[]))

def test_git_cas_conflict_and_recovery(tmp_path):
    import subprocess
    from threading import Barrier
    from git_journal import GitJournal
    db = GitJournal(tmp_path / "bare", create=True)
    checkpoint, old = db.read()
    barrier = Barrier(2)

    def worker(i):
        def update(state):
            state["locks"].append("manual")
            barrier.wait(timeout=15)
        try:
            return GitJournal(db.path).commit(checkpoint, "trip", update)
        except subprocess.CalledProcessError:
            return None

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(worker, [1, 2]))
    assert results.count(None) == 1
    reopened = GitJournal(db.path)
    head, state = reopened.read()
    assert head in results and state["locks"] == ["manual"]
    assert reopened.snapshot(checkpoint)[0] == old
    with pytest.raises(ValueError, match="Replay"):
        reopened.commit(head, "trip", lambda s: None)
    with pytest.raises(ValueError, match="Stale"):
        reopened.commit(checkpoint, "replace", lambda s: None)
    with pytest.raises(ValueError, match="Protected"):
        reopened.commit(head, "clear", lambda s: s["locks"].clear())


def test_git_branch_adapter_interruption(tmp_path):
    from git_journal import GitJournal
    sqlite_db, key = setup_store(tmp_path, "DEPENDENCY_FAILURE")
    db = GitJournal(tmp_path / "bare", create=True)
    db.commit(db.tip(), "discover", lambda s: s["incidents"].update(sqlite_db.read()[1]["incidents"]))
    fixture = Fixture()
    fixture.interrupt = True
    with pytest.raises(TimeoutError):
        execute(db, key, fixture, DAY)
    with pytest.raises(ValueError):
        execute(GitJournal(db.path), key, fixture, DAY)
    assert fixture.calls == 1 and db.read()[1]["pending"][key] == "repair"
