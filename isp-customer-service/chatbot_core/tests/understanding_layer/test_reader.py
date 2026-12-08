"""The reader: the model's schema, the prompt per question, failures."""

from unittest.mock import patch

import pytest
from agent.understanding import reader
from agent.understanding.contracts import AnswerKind, Expectation

FUNCTION = "Skaitytuvas"

QUESTION_IDS = [
    "ticket_phone",
    "ticket_hours",
    "phone_readback",
    "ticket_cancel_confirm",
    "post_registration_readback",
    "post_registration_phone",
]


def _exp(**kw):
    return Expectation(**{"question_id": "q", "expects": "yes_no_or_value", **kw})


def test_the_kinds_are_a_closed_set():
    s = reader.schema_for(_exp())
    assert s["properties"]["kind"]["enum"] == [k.value for k in AnswerKind]


def test_choices_close_the_value():
    s = reader.schema_for(_exp(choices=["register", "cancel"]))
    assert s["properties"]["value"]["enum"] == ["register", "cancel", None]


def test_json_object_is_the_default(monkeypatch):
    monkeypatch.delenv("READER_RESPONSE_FORMAT", raising=False)
    assert reader.response_format(_exp()) is None


def test_json_schema_on_request(monkeypatch):
    monkeypatch.setenv("READER_RESPONSE_FORMAT", "json_schema")
    rf = reader.response_format(_exp())
    assert rf["type"] == "json_schema" and rf["json_schema"]["schema"]["required"]


@pytest.mark.parametrize("qid", QUESTION_IDS)
def test_every_question_has_its_prompt(qid):
    text = reader.system_prompt(_exp(question_id=qid, anchor="Kada patogu?"))
    assert "<<" not in text and "Kada patogu?" in text


def test_a_failed_model_call_leaves_the_rules():
    exp = _exp(question_id="ticket_hours", value_type="hours", expects="value")
    with (
        patch.object(reader, "llm_enabled", return_value=True),
        patch("src.services.llm.client.llm_json_completion", side_effect=RuntimeError("down")),
    ):
        out = reader.read(exp, "kažkas neaiškaus")
    assert out.kind == AnswerKind.UNCLEAR and out.source == "rule"


def test_the_model_reading_is_validated():
    exp = _exp(question_id="ticket_hours", value_type="hours", expects="value")
    said = {"kind": "value", "value": "po pietų", "quote": "kažkas", "confidence": 0.9}
    with (
        patch.object(reader, "llm_enabled", return_value=True),
        patch("src.services.llm.client.llm_json_completion", return_value=said),
    ):
        out = reader.read(exp, "kažkas neaiškaus")
    assert out.kind == AnswerKind.UNCLEAR and out.source == "llm"


def test_an_empty_turn_is_unclear():
    assert reader.read(_exp(), "  ").kind == AnswerKind.UNCLEAR


@pytest.mark.parametrize("said", ["Ne, dar pats pabandysiu", "Ne, pabandysiu perkrauti dar kartą"])
def test_a_no_with_solving_content_is_not_a_question_when_the_model_fails(said):
    """„dar " holds the question word „ar ": without the model the rule reading stands, and it
    must be the refusal that keeps the fix going."""
    exp = _exp(
        question_id="ticket_phone",
        value_type="phone",
        refusals=["no_ticket", "keep_solving", "call_back"],
    )
    with (
        patch.object(reader, "llm_enabled", return_value=True),
        patch("src.services.llm.client.llm_json_completion", side_effect=RuntimeError("down")),
    ):
        out = reader.read(exp, said)
    assert (out.kind, out.value) == (AnswerKind.REFUSAL, "keep_solving")


def test_a_question_word_counts_at_the_start_of_a_word():
    exp = _exp(question_id="ticket_hours", value_type="hours", expects="value")
    assert reader.read(exp, "Ar galite vakare?").kind == AnswerKind.QUESTION


def test_a_model_reading_without_confidence_is_not_taken():
    exp = _exp(question_id="ticket_hours", value_type="hours", expects="value")
    said = {"kind": "question", "quote": "kažkas"}
    with (
        patch.object(reader, "llm_enabled", return_value=True),
        patch("src.services.llm.client.llm_json_completion", return_value=said),
    ):
        out = reader.read(exp, "kažkas neaiškaus")
    assert out.kind == AnswerKind.UNCLEAR and "low_confidence" in out.notes


def test_the_fallback_model_gets_plain_json_mode():
    """A json_schema was checked for the first model only: the fallback reads in JSON mode."""
    from src.services.llm import client

    seen = []

    def _one(messages, model, *args):
        seen.append((model, args[-1] if len(args) == 6 else None))
        if len(seen) == 1:
            raise ValueError("not json")
        return {"kind": "unclear"}

    rf = {"type": "json_schema", "json_schema": {"name": "r", "schema": {}}}
    with (
        patch.object(client, "_json_completion", side_effect=_one),
        patch.object(client, "_fallback_for", return_value="backup"),
    ):
        client.llm_json_completion([], model="first", response_format=rf, role="reader")
    assert seen == [("first", rf), ("backup", None)]
