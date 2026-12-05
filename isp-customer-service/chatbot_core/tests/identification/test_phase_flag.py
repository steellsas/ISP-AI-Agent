"""The `PHASE_OWNED` flag (D-23): read from the environment the config page sets, written on
every call's versions, chosen per eval run, and the identify phase's limits from
`limits.yaml` (D-17)."""

import pytest
from agent.contract import limits
from agent.identify import phase_owned, phase_owned_value

FUNCTION = "Identifikacijos fazė"

UNKNOWN = "+37000000000"


@pytest.mark.parametrize(
    ("raw", "owned", "value"),
    [
        (None, False, "off"),
        ("", False, "off"),
        ("off", False, "off"),
        ("identify", True, "identify"),
        (" Identify , intake", True, "identify,intake"),
    ],
)
def test_flag_value(monkeypatch, raw, owned, value):
    if raw is None:
        monkeypatch.delenv("PHASE_OWNED", raising=False)
    else:
        monkeypatch.setenv("PHASE_OWNED", raw)
    assert phase_owned("identify") is owned
    assert phase_owned_value() == value


def test_versions_carry_the_path(monkeypatch):
    from agent.config import get_config
    from agent.versions import call_versions

    monkeypatch.setenv("PHASE_OWNED", "identify")
    assert call_versions(get_config())["flags"] == {"phase_owned": "identify"}
    monkeypatch.delenv("PHASE_OWNED")
    assert call_versions(get_config())["flags"] == {"phase_owned": "off"}


def test_session_tag_ends_the_session_id_and_the_trace_name(monkeypatch, tmp_path):
    from agent.runtime import new_call

    monkeypatch.setenv("TRACE_DIR", str(tmp_path))
    _, rt = new_call("+37060000000", session_tag="I10_address_in_first_sentence")
    assert rt.session_id.endswith("-I10_address_in_first_sentence")
    assert rt.tracer.path.name == f"{rt.session_id}.jsonl"


def test_eval_scenario_runs_only_on_its_path(monkeypatch):
    from agent.eval.run_eval import _path_matches

    scn = {"id": "I10", "phase_owned": "identify"}
    monkeypatch.delenv("PHASE_OWNED", raising=False)
    assert not _path_matches(scn)
    assert _path_matches({"id": "S1"})
    monkeypatch.setenv("PHASE_OWNED", "identify")
    assert _path_matches(scn)
    assert _path_matches({"id": "S1"})
    monkeypatch.setenv("PHASE_OWNED", "identify,intake")
    assert _path_matches(scn)


def test_scenarios_name_their_path_not_an_env():
    import json
    from pathlib import Path

    import agent.eval

    path = Path(agent.eval.__file__).parent / "scenarios.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    scenarios = data if isinstance(data, list) else data["scenarios"]
    assert not [s["id"] for s in scenarios if "requires_env" in s]
    flagged = {s["id"] for s in scenarios if s.get("phase_owned") == "identify"}
    assert {"I9_ginkunai_narrowing", "I10_address_in_first_sentence"} <= flagged


def test_identify_limits_are_in_the_file():
    assert limits.get("ident_refusals_max") == 2
    assert limits.get("ident_reader_min_words") == 2
    assert limits.get("ident_choice_match_min") == 0.6
    assert limits.get("ident_repeat_heard_min_words") == 3
    assert limits.get("ident_choices_max") == 3


def test_refusals_limit_is_read_from_the_file(call, monkeypatch):
    """With the limit at 3 the second refusal is explained again, the third ends the call."""
    monkeypatch.setenv("PHASE_OWNED", "identify")
    real = limits.get
    monkeypatch.setattr(
        limits, "get", lambda name: 3 if name == "ident_refusals_max" else real(name)
    )
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Nesakysiu")
    c.say("Nesakysiu adreso")
    assert c.rule == "identify.ask_address"
    c.say("Nesakysiu")
    assert c.rule == "identify.give_up.refused"
