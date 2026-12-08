"""The understanding gaps closed with the layer as default (T22), through the real graph.

- A sound-only yes with a hesitation („Mhm nu") confirms nothing: the address, the name and the
  number read-back are asked again; a bare „Mhm" and „Nu taip" stay a yes. Both paths.
- „Lemputės dega" to the name read-back is no new name. Both paths.
- „Registruoti, ar tikrai nereikia?" is read by the model too; a no or a cancel only the model
  heard asks once more, the caller's own words cancel (layer).
- After the registration the model reads a turn only when it may hold a number (layer).
- „Ar …?" is a question.
"""

from unittest.mock import patch

import pytest
from agent.perceive.detectors import is_hesitant_yes, is_real_question
from agent.understanding.contracts import AnswerKind, Reading

from tests.understanding_layer.conftest import NEW, TO_REGISTERED, reading
from tests.understanding_layer.ident_states import at

FUNCTION = "Supratimo spragos (T22)"


@pytest.fixture(params=["legacy", "layer"])
def mode(request, monkeypatch):
    monkeypatch.setenv("UNDERSTANDING", request.param)
    return request.param


# --- the words ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("said", "hesitant"),
    [
        ("mhm nu", True),
        ("Mhm, nu.", True),
        ("Aha hm", True),
        ("Nu mhm", True),
        ("Mhm", False),
        ("Aha", False),
        ("Nu taip", False),
        ("Mhm, taip", False),
        ("Nu", False),
        ("Hm", False),
    ],
    ids=str,
)
def test_a_hesitant_yes(said, hesitant):
    assert is_hesitant_yes(said) == hesitant


@pytest.mark.parametrize(
    ("said", "asks"),
    [
        ("Ar galite paskambinti vakare", True),
        ("Taip. Ar ilgai užtruks", True),
        ("Ar gerai užrašėte? Taip, teisingai", False),  # answers its own question
        ("Gerai, ar meistras atvažiuos rytoj", False),  # „ar" mid-sentence: not by itself
        ("Dar ne", False),
        ("Žinau ar ne", False),
        ("Areną matau", False),
    ],
    ids=str,
)
def test_ar_opens_a_question(said, asks):
    assert is_real_question(said) == asks


# --- the address confirmation (both paths) -----------------------------------------------------


def test_mhm_nu_never_confirms_the_address(call, mode):
    c = at(call, "ident_confirm")
    c.say("mhm nu")
    assert c.identity.customer_id is None
    assert c.rule == "identify.address_confirm"  # the confirmation is asked again
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"


@pytest.mark.parametrize("said", ["Mhm", "Nu taip"], ids=str)
def test_a_bare_sound_or_a_yes_after_nu_still_confirms(call, mode, said):
    c = at(call, "ident_confirm")
    c.say(said)
    assert c.identity.customer_id == "CUST102"


# --- the name read-back (both paths) -----------------------------------------------------------


def test_a_fault_report_to_the_name_read_back_is_no_name(call, mode):
    c = at(call, "name_confirm")
    c.say("Lemputės dega")
    assert c.identity.caller_name == "Vilma"
    assert c.rule != "identification.caller_name"
    assert c.state.case.facts.get("lights") == "on"


@pytest.mark.parametrize(
    "said",
    ["Ne, mano vardas Jonas, internetas neveikia", "Ne, Jonas. Internetas neveikia"],
    ids=str,
)
def test_a_correction_with_a_fault_report_still_corrects_the_name(call, mode, said):
    c = at(call, "name_confirm")
    c.say(said)
    assert c.identity.caller_name == "Jonas"


def test_mhm_nu_to_the_name_read_back_confirms_nothing(call, mode):
    c = at(call, "name_confirm")
    c.say("mhm nu")
    assert c.identity.caller_name == "Vilma"
    actions = [e.get("action") for e in c.of("decision") if e.get("intent") == "caller_name"]
    assert "confirmed" not in actions and "corrected" not in actions


# --- the number read-back (both paths) ---------------------------------------------------------


def test_mhm_nu_to_the_number_read_back_asks_it_again(at_contacts, mode):
    c = at_contacts()
    c.say(f"Skambinkite {NEW}")
    assert c.rule == "ticket.phone_confirm"
    c.say("mhm nu")
    assert c.state.ticket.contact_phone is None
    assert c.rule == "ticket.phone_confirm"
    c.say("Taip")
    assert c.state.ticket.contact_phone == NEW


def test_mhm_nu_to_the_read_back_after_the_registration_asks_it_again(at_contacts, mode):
    c = at_contacts()
    for text in TO_REGISTERED:
        c.say(text)
    c.say(f"Skambinkite {NEW}")
    assert c.rule == "closing.ticket_phone_confirm"
    c.say("mhm nu")
    assert c.state.ticket.contact_phone != NEW
    assert c.rule == "closing.ticket_phone_confirm"
    c.say("Taip")
    assert c.state.ticket.contact_phone == NEW


def test_a_question_to_the_number_read_back_is_no_yes(at_contacts, mode):
    """„Ar …?" with „gerai" in it asks; before T22 its „gerai" took the number."""
    c = at_contacts()
    c.say(f"Skambinkite {NEW}")
    c.say("Ar jūs mane gerai girdite")
    assert c.state.ticket.contact_phone is None


def test_a_yes_after_its_own_question_takes_the_number(at_contacts, mode):
    c = at_contacts()
    c.say(f"Skambinkite {NEW}")
    c.say("Ar gerai užrašėte? Taip, teisingai")
    assert c.state.ticket.contact_phone == NEW


# --- „Registruoti, ar tikrai nereikia?" (layer) ------------------------------------------------


@pytest.fixture
def layer(monkeypatch):
    monkeypatch.setenv("UNDERSTANDING", "layer")


def _at_cancel_confirm(at_contacts):
    c = at_contacts()
    c.say("Nereikia registruoti")
    assert c.rule == "ticket.cancel_confirm"
    return c


@pytest.mark.parametrize(
    ("kind", "value"), [("no", None), ("refusal", "no_ticket"), ("value", "cancel")], ids=str
)
def test_a_cancel_only_the_model_heard_asks_once_more(layer, at_contacts, kind, value):
    c = _at_cancel_confirm(at_contacts)
    with reading(kind, value) as read:
        c.say("Na kažkaip tai gal ir ne")
    assert read == ["ticket_cancel_confirm"]
    assert c.rule == "ticket.cancel_confirm" and c.state.ticket.stage == "phone"
    c.say("Nereikia")
    assert c.rule == "ticket.cancelled"


def test_the_model_heard_a_cancel_twice_the_registration_goes_on(layer, at_contacts):
    c = _at_cancel_confirm(at_contacts)
    with reading("no"):
        c.say("Na kažkaip tai gal ir ne")
    with reading("no"):
        c.say("Nu va nežinau ką ir sakyt")
    assert c.rule == "ticket.phone" and c.state.ticket.stage == "phone"


def test_the_model_reads_register_and_the_registration_goes_on(layer, at_contacts):
    c = _at_cancel_confirm(at_contacts)
    with reading("value", "register"):
        c.say("Na gerai jau, tegul atvažiuoja")
    assert c.rule == "ticket.phone" and c.state.ticket.stage == "phone"
    c.say("Taip")
    assert c.rule == "ticket.hours"


# --- after the registration (layer) ------------------------------------------------------------


def _model_calls():
    from agent.understanding import reader as reader_mod

    calls = []

    def _llm(exp, text, model):
        calls.append((exp.question_id, text))
        return Reading(
            question_id=exp.question_id,
            kind=AnswerKind.QUESTION,
            quote=text,
            source="llm",
            confidence=0.9,
            utterance=text,
        )

    return calls, patch.multiple(reader_mod, _llm_read=_llm, llm_enabled=lambda: True)


@pytest.mark.parametrize("said", ["Gerai", "Ačiū, viso gero", "Nieko daugiau", "mhm nu"], ids=str)
def test_no_number_no_model_call_after_the_registration(layer, at_contacts, said):
    c = at_contacts()
    for text in TO_REGISTERED:
        c.say(text)
    calls, patched = _model_calls()
    with patched:
        c.say(said)
    assert [q for q, _ in calls if q == "post_registration_phone"] == []


def test_a_number_the_rules_cannot_put_together_is_read_by_the_model(layer, at_contacts):
    c = at_contacts()
    for text in TO_REGISTERED:
        c.say(text)
    calls, patched = _model_calls()
    with patched:
        c.say("Gal galit skambint į aštuoni šeši, nu, kitą")
    assert ("post_registration_phone", "Gal galit skambint į aštuoni šeši, nu, kitą") in calls
    assert c.state.ticket.contact_phone != NEW
