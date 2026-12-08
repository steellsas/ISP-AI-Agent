"""D-23 symmetry (T21): a yes or a no to a confirming identification question acts only on the
caller's own word, and only when the model does not say the opposite. The live call
20261207-144218 („Ai taip, … nes skambina" to the code's offer) and „nes", „nesgi", „nebe-"
both ways, through the real graph."""

import dataclasses

import pytest
from agent.contract.locale import phrase

from tests.understanding_layer.ident_states import CODE, at

FUNCTION = "Identifikacija: taip / ne simetrija"

LIVE_1442 = "Ai taip, tai singai dėl švadaras, nes skambina."


@pytest.fixture(autouse=True)
def _layer(monkeypatch):
    monkeypatch.setenv("UNDERSTANDING", "layer")


def _model(monkeypatch, kind, quote="", value=None, parts=None):
    """The reader's model is on and answers `kind`."""
    monkeypatch.setenv("IDENT_READER", "on")
    calls = []

    def fake(messages, **kw):
        calls.append(kw.get("role"))
        return {
            "kind": kind,
            "value": value,
            "quote": quote,
            "confidence": 0.9,
            "side_facts": [],
            "parts": parts or [],
        }

    monkeypatch.setattr("src.services.llm.client.llm_json_completion", fake)
    monkeypatch.setattr("agent.understanding.reader.llm_enabled", lambda: True)
    return calls


def _at_code_offer(call):
    c = at(call, "ident_code")
    c.say(f"Mano abonento kodas {CODE}")
    assert c.rule == "identify.code_offer"
    return c


# --- the live call 1442 ----------------------------------------------------------------------


def test_1442_the_callers_yes_with_nes_takes_the_codes_offer(call):
    c = _at_code_offer(call)
    c.say(LIVE_1442)
    assert c.identity.customer_id == "CUST104"


def test_1442_a_model_no_against_the_callers_yes_asks_again(call, monkeypatch):
    calls = _model(monkeypatch, "no", quote="nes skambina")
    c = _at_code_offer(call)
    c.say(LIVE_1442)
    assert "reader" in calls, "a long answer to a confirmation is checked by the model"
    assert c.identity.customer_id is None
    assert not c.state.closing.case_closed
    assert c.rule == "identify.code_offer"  # asked again, not dropped, never nothing_found
    c.say("Taip")
    assert c.identity.customer_id == "CUST104"


def test_a_model_yes_agreeing_with_the_callers_yes_commits(call, monkeypatch):
    _model(monkeypatch, "yes", quote="taip")
    c = _at_code_offer(call)
    c.say(LIVE_1442)
    assert c.identity.customer_id == "CUST104"


def test_the_callers_no_to_the_codes_offer_asks_where_the_service_fails(call):
    c = _at_code_offer(call)
    reply = c.say("Ne")
    assert c.identity.customer_id is None
    assert c.rule == "identify.ask_service_address"
    assert reply == phrase("identification.phase.ask_service_address")
    assert c.state.identify.code_declined


# --- a model-only yes or no is never acted on --------------------------------------------------


def test_a_model_only_no_to_the_read_back_drops_nothing(call, monkeypatch):
    _model(monkeypatch, "no", quote="man čia neaišku")
    c = at(call, "ident_confirm")
    street = c.identity.profile.street.value
    c.say("Na kažkaip man čia neaišku viskas")  # no „ne" of the caller's own
    assert c.rule == "identify.address_confirm"
    assert c.identity.profile.street.value == street
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"


def test_a_model_only_yes_to_the_read_back_commits_nothing(call, monkeypatch):
    _model(monkeypatch, "yes", quote="na gerai")
    c = at(call, "ident_confirm")
    c.say("Na gerai, tegul bus kaip sakote")
    assert c.identity.customer_id is None
    assert c.rule == "identify.address_confirm"


# --- „nes", „nesgi" are no no; „nebe-" is -------------------------------------------------------


@pytest.mark.parametrize(
    "said",
    ["Taip, nes ten gyvenu", "Taip, nesgi ten mano butas"],
    ids=["nes", "nesgi"],
)
def test_nes_and_nesgi_are_no_negation(call, said):
    c = at(call, "ident_confirm")
    c.say(said)
    assert c.identity.customer_id == "CUST102"


@pytest.mark.parametrize("said", ["Ne, ne tas", "Nebegyvenu ten"], ids=["ne tas", "nebegyvenu"])
def test_a_no_to_the_read_back_commits_nothing(call, said):
    c = at(call, "ident_confirm")
    c.say(said)
    assert c.identity.customer_id is None
    assert not c.state.closing.case_closed


def test_an_ident_question_without_a_handler_stops_the_service_at_start(monkeypatch):
    from agent.contract import loader
    from agent.contract.loader import KnowledgeError
    from agent.decide import dispatch
    from agent.decide.rules import identify_phase
    from agent.understanding.contracts import AnswerKind

    question = identify_phase.QUESTIONS[0]
    handlers = {k: h for k, h in question.handlers.items() if k != AnswerKind.UNCLEAR}
    broken = dataclasses.replace(question, handlers=handlers)
    monkeypatch.setattr(dispatch, "questions", lambda: [broken])
    with pytest.raises(KnowledgeError, match=question.id):
        loader._check_questions()
