"""The identify phase's limits from `limits.yaml` (D-17), and the eval session tag on the
session id and the trace name."""

import pytest
from agent.contract import limits

FUNCTION = "Identifikacijos fazė"

UNKNOWN = "+37000000000"


def test_session_tag_ends_the_session_id_and_the_trace_name(monkeypatch, tmp_path):
    from agent.runtime import new_call

    monkeypatch.setenv("TRACE_DIR", str(tmp_path))
    _, rt = new_call("+37060000000", session_tag="I10_address_in_first_sentence")
    assert rt.session_id.endswith("-I10_address_in_first_sentence")
    assert rt.tracer.path.name == f"{rt.session_id}.jsonl"


def test_identify_limits_are_in_the_file():
    assert limits.get("ident_refusals_max") == 2
    assert limits.get("ident_reader_min_words") == 2
    assert limits.get("ident_choice_match_min") == 0.6
    assert limits.get("ident_repeat_heard_min_words") == 3
    assert limits.get("ident_choices_max") == 3


def test_refusals_limit_is_read_from_the_file(call, monkeypatch):
    """With the limit at 3 the second refusal is explained again, the third ends the call."""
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
