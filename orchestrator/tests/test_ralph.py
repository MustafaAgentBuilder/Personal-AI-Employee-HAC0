"""Ralph Wiggum Stop hook — the safety logic lives in `decide()`.

`decide()` answers one question: may this Claude session exit yet? Getting it wrong
in one direction wastes a run; getting it wrong in the other traps a session in an
infinite loop. Every escape hatch below is deliberate — the default answer on ANY
uncertainty is "allow exit".
"""

import json
from pathlib import Path

from aiemp_orchestrator import ralph


def _state(**overrides) -> dict:
    base = {
        "task_file": "EMAIL_demo_2026-07-26.md",
        "prompt": "Finish the demo email task.",
        "max_iterations": 10,
        "iteration": 0,
        "started": ralph.utcnow_iso(),
    }
    base.update(overrides)
    return base


def _vault(tmp_path: Path) -> Path:
    for d in ("Done", "Needs_Action", "In_Progress/executor", "Logs"):
        (tmp_path / d).mkdir(parents=True, exist_ok=True)
    return tmp_path


# ── the four cases the plan pins down ────────────────────────────────────────

def test_task_in_done_allows_exit(tmp_path: Path):
    vault = _vault(tmp_path)
    (vault / "Done" / "EMAIL_demo_2026-07-26.md").write_text("done", encoding="utf-8")

    should_block, reason = ralph.decide(_state(), vault)

    assert should_block is False
    assert "done" in reason.lower()


def test_unfinished_task_blocks_with_prompt_and_iteration_count(tmp_path: Path):
    vault = _vault(tmp_path)

    should_block, reason = ralph.decide(_state(iteration=0), vault)

    assert should_block is True
    assert "Finish the demo email task." in reason      # the original prompt is fed back
    assert "iteration 1 of 10" in reason


def test_iteration_cap_allows_exit_and_says_so(tmp_path: Path):
    vault = _vault(tmp_path)

    should_block, reason = ralph.decide(_state(iteration=10), vault)

    assert should_block is False
    assert "cap" in reason.lower()
    assert "10" in reason


def test_missing_or_corrupt_state_never_traps_a_session(tmp_path: Path):
    vault = _vault(tmp_path)

    assert ralph.decide(None, vault)[0] is False
    assert ralph.decide({}, vault)[0] is False
    assert ralph.decide({"task_file": ""}, vault)[0] is False
    assert ralph.decide(_state(task_file=""), vault)[0] is False


# ── stale-state guard: a crashed run must not trap Mustafa's own session ─────

def test_stale_state_file_allows_exit(tmp_path: Path):
    vault = _vault(tmp_path)

    should_block, _ = ralph.decide(_state(started="2020-01-01T00:00:00Z"), vault)

    assert should_block is False


def test_unparseable_started_timestamp_allows_exit(tmp_path: Path):
    vault = _vault(tmp_path)

    assert ralph.decide(_state(started="not-a-timestamp"), vault)[0] is False


# ── state file round-trip (I/O half) ─────────────────────────────────────────

def test_start_writes_state_and_load_reads_it_back(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(ralph, "STATE_FILE", tmp_path / "state" / "ralph.json")

    ralph.start("EMAIL_x.md", "Do the thing.", max_iterations=4)
    state = ralph.load_state()

    assert state["task_file"] == "EMAIL_x.md"
    assert state["prompt"] == "Do the thing."
    assert state["max_iterations"] == 4
    assert state["iteration"] == 0


def test_bump_iteration_increments_and_clear_removes(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(ralph, "STATE_FILE", tmp_path / "state" / "ralph.json")
    ralph.start("EMAIL_x.md", "Do the thing.", max_iterations=4)

    ralph.bump_iteration()
    ralph.bump_iteration()
    assert ralph.load_state()["iteration"] == 2

    ralph.clear()
    assert ralph.load_state() is None


def test_corrupt_state_file_loads_as_none_not_an_exception(tmp_path: Path, monkeypatch):
    state_file = tmp_path / "state" / "ralph.json"
    state_file.parent.mkdir(parents=True)
    state_file.write_text("{not json", encoding="utf-8")
    monkeypatch.setattr(ralph, "STATE_FILE", state_file)

    assert ralph.load_state() is None


def test_state_write_is_atomic_no_tmp_left_behind(tmp_path: Path, monkeypatch):
    state_file = tmp_path / "state" / "ralph.json"
    monkeypatch.setattr(ralph, "STATE_FILE", state_file)

    ralph.start("EMAIL_x.md", "Do the thing.", max_iterations=4)
    ralph.bump_iteration()

    assert list(state_file.parent.glob("*.tmp")) == []
    json.loads(state_file.read_text(encoding="utf-8"))     # never torn


def test_bump_on_missing_state_is_a_noop_not_a_crash(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(ralph, "STATE_FILE", tmp_path / "state" / "ralph.json")

    ralph.bump_iteration()      # must not raise — the hook calls this blind
    ralph.clear()               # nor this

    assert ralph.load_state() is None
