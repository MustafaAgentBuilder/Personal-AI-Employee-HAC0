"""Settings are re-read every tick, never snapshotted at import.

That is deliberate: S2's D11 finding was that constructor-time snapshots make a
running process ignore the world changing under it. A long-lived orchestrator must
pick up an edited `.env` (and a Gmail token that appeared) on the next tick, not on
the next reboot.
"""

import dataclasses

import pytest

from aiemp_orchestrator import config


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch, tmp_path):
    """Every knob unset, and a real vault dir so vault_path() resolves."""
    (tmp_path / "Logs").mkdir()
    monkeypatch.setenv("VAULT_PATH", str(tmp_path))
    for name in ("POLL_SECONDS", "CLAUDE_BIN", "MAX_RALPH_ITERATIONS", "DRY_RUN"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def test_defaults_match_the_contract(_clean_env):
    s = config.settings()

    assert s.vault == _clean_env
    assert s.poll_seconds == 20
    assert s.claude_bin == "claude"
    assert s.max_ralph_iterations == 10
    assert s.dry_run is True          # the default that keeps the network untouched


def test_settings_are_frozen(_clean_env):
    s = config.settings()
    with pytest.raises(dataclasses.FrozenInstanceError):
        s.poll_seconds = 99           # type: ignore[misc]


def test_env_overrides_every_knob(monkeypatch, _clean_env):
    monkeypatch.setenv("POLL_SECONDS", "5")
    monkeypatch.setenv("CLAUDE_BIN", r"C:\tools\claude.exe")
    monkeypatch.setenv("MAX_RALPH_ITERATIONS", "3")
    monkeypatch.setenv("DRY_RUN", "false")

    s = config.settings()

    assert s.poll_seconds == 5
    assert s.claude_bin == r"C:\tools\claude.exe"
    assert s.max_ralph_iterations == 3
    assert s.dry_run is False


def test_blank_is_absent_not_empty(monkeypatch, _clean_env):
    """env-vars.md v2: a var set to "" is ABSENT. `.env.example` ships blanks, and
    int("") would crash the loop on a variable the user never filled in."""
    for name in ("POLL_SECONDS", "CLAUDE_BIN", "MAX_RALPH_ITERATIONS", "DRY_RUN"):
        monkeypatch.setenv(name, "   ")

    s = config.settings()

    assert s.poll_seconds == 20
    assert s.claude_bin == "claude"
    assert s.max_ralph_iterations == 10
    assert s.dry_run is True


# ── DRY_RUN is a safety switch: only an explicit "false" may disarm it ───────

@pytest.mark.parametrize("value", ["false", "False", "FALSE", " false "])
def test_explicit_false_disables_dry_run(monkeypatch, _clean_env, value):
    monkeypatch.setenv("DRY_RUN", value)
    assert config.settings().dry_run is False


@pytest.mark.parametrize("value", ["true", "yes", "0", "no", "off", "maybe", "flase"])
def test_anything_else_leaves_dry_run_on(monkeypatch, _clean_env, value):
    """A typo must not send real email. "0" and "no" read as "not dry run" to a
    human, which is exactly why they must not be accepted as such here — the only
    way to arm this system is to say `false` and mean it."""
    monkeypatch.setenv("DRY_RUN", value)
    assert config.settings().dry_run is True


# ── malformed numbers fall back rather than crashing the loop ───────────────

@pytest.mark.parametrize("name,attr,default", [
    ("POLL_SECONDS", "poll_seconds", 20),
    ("MAX_RALPH_ITERATIONS", "max_ralph_iterations", 10),
])
def test_unparseable_numbers_fall_back_with_a_warning(monkeypatch, _clean_env,
                                                      name, attr, default):
    monkeypatch.setenv(name, "twenty")

    with pytest.warns(RuntimeWarning, match=name):
        s = config.settings()

    assert getattr(s, attr) == default


@pytest.mark.parametrize("name,attr,default", [
    ("POLL_SECONDS", "poll_seconds", 20),
    ("MAX_RALPH_ITERATIONS", "max_ralph_iterations", 10),
])
def test_nonsense_values_fall_back(monkeypatch, _clean_env, name, attr, default):
    """0 or negative would mean "spin with no delay" / "never iterate" — both are
    almost certainly a mistake, and one of them is a busy-loop."""
    monkeypatch.setenv(name, "0")
    with pytest.warns(RuntimeWarning):
        assert getattr(config.settings(), attr) == default

    monkeypatch.setenv(name, "-5")
    with pytest.warns(RuntimeWarning):
        assert getattr(config.settings(), attr) == default


def test_settings_reread_env_on_every_call(monkeypatch, _clean_env):
    assert config.settings().poll_seconds == 20
    monkeypatch.setenv("POLL_SECONDS", "7")
    assert config.settings().poll_seconds == 7      # no import-time snapshot
