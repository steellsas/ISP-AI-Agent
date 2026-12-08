"""The identification reader (LLM) gives signals, never decisions (T11).

Its yes commits nothing — not the address, not the phone offer, not a noted part, not a
choice — the step is asked again and the caller's own yes (read by the rules) commits. Its
refusal is explained but never ends the call. Every answer kind the reader can give, and the
turn after it. The reader runs on, stubbed.
"""

import os

import pytest
from agent.contract.locale import phrase
from agent.slots import SlotStatus

FUNCTION = "Identifikacija: LLM signalai"

# The legacy reader (`understand_identity`). Under the understanding layer the one reader reads
# identification; its signals are covered in tests/understanding_layer/test_ident_matrix.py.
pytestmark = pytest.mark.skipif(
    os.getenv("UNDERSTANDING", "").strip().lower() == "layer",
    reason="legacy identification reader; the layer is covered in test_ident_matrix",
)

UNKNOWN = "+37000000000"
OFFERED = "+37060020112"  # this number is registered at an address: it is offered first
VAGUE = "Kažkas tokio būtų"  # nothing the rules read


def _reader(monkeypatch, answer="none", parts=None, name=None):
    monkeypatch.setenv("IDENT_READER", "on")
    calls = []

    def fake(messages, **kw):
        calls.append(messages)
        return {"parts": parts or [], "answer": answer, "name": name}

    monkeypatch.setattr("src.services.llm.client.llm_json_completion", fake)
    return calls


def _at_confirm(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Dainų gatvė 5 butas 5")
    assert c.rule == "identify.address_confirm"
    return c


# --- the reader's yes ----------------------------------------------------------------------


def test_reader_yes_does_not_commit_the_address(call, monkeypatch):
    c = _at_confirm(call)
    calls = _reader(monkeypatch, "yes")
    c.say(VAGUE)
    assert calls, "the reader read the turn"
    assert c.identity.customer_id is None
    assert not c.identity.address_confirmed
    assert c.rule == "identify.address_confirm"  # asked again
    assert any(e.get("action") == "llm_yes_ignored" for e in c.tracer.events)
    c.say("Taip")  # the caller's own yes
    assert c.identity.customer_id == "CUST102"


def test_reader_yes_does_not_take_the_phone_offer(call, monkeypatch):
    c = call(OFFERED)
    c.say("Laba diena, neveikia internetas")
    assert c.rule == "identify.offer"
    _reader(monkeypatch, "yes")
    c.say(VAGUE)
    assert c.identity.customer_id is None
    assert c.rule == "identify.offer"
    c.say("Taip")
    assert c.identity.customer_id == "CUST112"


def test_reader_yes_after_the_last_offer_asks_the_offer_again(call, monkeypatch):
    c = call(OFFERED)
    c.say("Laba diena, neveikia internetas")
    _reader(monkeypatch, "none")
    c.say(VAGUE)  # about something else: the offer is asked again (its second ask)
    assert c.rule == "identify.offer"
    _reader(monkeypatch, "yes")
    c.say(VAGUE)  # past the asks limit, yet a yes to check: not the address question
    assert c.identity.customer_id is None
    assert c.rule == "identify.offer"
    c.say("Taip")
    assert c.identity.customer_id == "CUST112"


def test_reader_yes_does_not_confirm_a_noted_part(call, monkeypatch):
    c = call(UNKNOWN)
    c.say("Ne iki internetos Dainų gatvė.")
    assert c.rule == "identify.note_confirm"
    _reader(monkeypatch, "yes")
    c.say(VAGUE)
    assert c.identity.profile.street.status != SlotStatus.CONFIRMED
    assert c.rule == "identify.note_confirm"
    c.say("Taip.")
    assert c.rule == "identify.ask_house"


def test_reader_yes_does_not_pick_the_offered_street(call, monkeypatch):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Šiaulių rajonas")
    c.say("Ginkūnai")
    c.say("Žėmo gatvė")
    assert c.rule == "identify.choose_street_one"
    _reader(monkeypatch, "yes")
    c.say(VAGUE)
    assert c.identity.profile.street.status != SlotStatus.RESOLVED
    assert c.rule != "identify.ask_house"
    _reader(monkeypatch, "none")
    c.say("Taip")
    assert c.identity.profile.street.value == "Žeimių g."
    assert c.rule == "identify.ask_house"


def test_reader_yes_with_a_part_is_only_heard(call, monkeypatch):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    _reader(
        monkeypatch,
        "yes",
        parts=[{"part": "street", "value": "Dainų", "quote": "dainos gat", "confidence": 0.8}],
    )
    c.say("Pas mus dainos gat kažkur")
    assert c.identity.profile.street.status != SlotStatus.CONFIRMED
    assert c.identity.customer_id is None
    assert c.rule == "identify.ask_house"


# --- the reader's other answers to the confirmation, and the turn after ---------------------


def test_reader_no_commits_nothing_and_the_address_is_asked_on(call, monkeypatch):
    c = _at_confirm(call)
    _reader(monkeypatch, "no")
    c.say(VAGUE)
    assert c.identity.customer_id is None
    assert c.rule.startswith("identify.")
    assert not c.state.closing.case_closed


def test_reader_question_is_answered_and_the_confirmation_asked_again(call, monkeypatch):
    c = _at_confirm(call)
    _reader(monkeypatch, "question")
    c.say(VAGUE)
    assert c.identity.customer_id is None
    assert c.rule == "identify.address_confirm"
    _reader(monkeypatch, "none")
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"


def test_reader_farewell_does_not_end_the_call(call, monkeypatch):
    c = _at_confirm(call)
    _reader(monkeypatch, "farewell")
    c.say(VAGUE)
    assert not c.state.closing.case_closed
    assert c.rule == "identify.address_confirm"


def test_reader_name_instead_of_a_yes_commits_nothing(call, monkeypatch):
    c = _at_confirm(call)
    _reader(monkeypatch, "none", name={"value": "Jonas", "quote": "Jonas"})
    c.say("Čia skambina Jonas")
    assert c.identity.customer_id is None
    assert c.rule == "identify.address_confirm"
    _reader(monkeypatch, "none")
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"


# --- the reader's refusal: explained, never the end of the call ----------------------------


def test_reader_refusal_is_explained_but_never_ends_the_call(call, monkeypatch):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    assert c.rule == "identify.ask_address"
    _reader(monkeypatch, "refusal")
    for _ in range(2):
        said = c.say("Nu va dar ko norit")
        assert said.startswith(phrase("identification.phase.why_address", ask="").strip()[:20])
        assert not c.state.closing.case_closed
    assert c.state.identify.refusals == 0
    assert c.rule == "identify.ask_address"


def test_callers_own_refusal_twice_still_ends_the_call(call, monkeypatch):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    _reader(monkeypatch, "refusal")
    c.say("Nu va dar ko norit")  # the reader's: not counted
    c.say("Nesakysiu")
    assert not c.state.closing.case_closed
    c.say("Nesakysiu adreso")
    assert c.rule == "identify.give_up.refused"
