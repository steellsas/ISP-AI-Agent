"""Kur fazė perima ėjimą — the real graph (T19, U3).

(a) Before a problem or an address part is known, the problem gate (intake) asks; the phase
takes over the turn the problem is known. (b) When the gate itself commits the problem (the
classifier's label, or a yes to its guess), the phase asks its first step in that very turn,
and every answer kind to that step is read by the phase. (c) A yes to „another address?"
reopens identification and the phase asks ONE confirmation in that very turn.
"""

import pytest
from agent.perceive import nlu

FUNCTION = "Identifikacijos fazė"

OFFERED = "+37060020112"  # CUST112, Vilniaus g. 33-2
UNKNOWN = "+37000000000"


def _classifier(monkeypatch, confidence):
    monkeypatch.setenv("CLASSIFIER", "on")
    monkeypatch.setattr(
        nlu, "classify_problem_llm", lambda t, model=None: ("internet_down", confidence)
    )


# --- (a) before the phase: the problem gate asks ---------------------------------------------


def test_a_greeting_is_asked_the_problem_not_the_address(call):
    c = call(OFFERED)
    c.say("Laba diena")
    assert c.rule == "identification.ask_problem"
    assert not c.state.identify.active and c.identity.phone_candidate  # nothing offered yet
    c.say("Neveikia internetas")
    assert c.rule == "identify.offer"


def test_a_name_before_the_problem_is_noted(call):
    c = call(UNKNOWN)
    c.say("Laba diena, čia Rasa, manau vardas")
    assert c.rule.startswith("identification.")  # the gate, not the phase
    assert [n.value for n in c.state.notes.items if n.kind == "name"] == ["Rasa"]
    c.say("Neveikia internetas")
    assert c.rule == "identify.ask_address"


# --- (b) the gate commits the problem: the phase asks in the same turn ----------------------


def _gate_committed(call, monkeypatch, phone=OFFERED):
    _classifier(monkeypatch, 0.9)
    c = call(phone)
    c.say("Laba diena")
    c.say("Niekas man nekrauna nuo pat ryto")
    assert c.state.intake.problem_type == "internet_down"
    assert c.rule == "identify.offer"  # the phase's own step, not the old ladder
    assert c.state.identify.asked["step"] == "offer"
    return c


def test_the_gate_label_hands_the_turn_to_the_phase(call, monkeypatch):
    _gate_committed(call, monkeypatch)


def test_a_yes_to_the_gates_guess_hands_the_turn_to_the_phase(call, monkeypatch):
    _classifier(monkeypatch, 0.6)
    c = call(UNKNOWN)
    c.say("Kažkas namuose nebeveikia gerai")
    assert c.rule == "identification.problem_gate"  # „Ar gerai suprantu — …?"
    c.say("Taip")
    assert c.state.intake.problem_type == "internet_down"
    assert c.rule == "identify.ask_address"
    c.say("Dainų gatvė 5 butas 5")
    assert c.rule == "identify.address_confirm"
    c.say("Taip")
    assert c.identity.customer_id == "CUST102"


def test_after_the_gate_a_yes_takes_the_offer_at_once(call, monkeypatch):
    c = _gate_committed(call, monkeypatch)
    c.say("Taip")
    assert c.identity.customer_id == "CUST112"
    assert c.rule == "identification.caller_name"
    assert c.state.identify.asks.get("offer") == 1  # offered once, never twice


def test_after_the_gate_a_no_asks_the_address(call, monkeypatch):
    c = _gate_committed(call, monkeypatch)
    c.say("Ne")
    assert c.identity.customer_id is None and c.identity.phone_candidate is None
    assert c.rule == "identify.ask_address"


def test_after_the_gate_another_address_is_confirmed(call, monkeypatch):
    c = _gate_committed(call, monkeypatch)
    c.say("Tilžės gatvė 60 butas 7")
    assert c.rule == "identify.address_confirm"
    c.say("Taip")
    assert c.identity.customer_id == "CUST105"


@pytest.mark.parametrize(
    ("said", "lead"),
    [
        pytest.param("O kodėl klausiate?", "Adreso reikia", id="klausimas"),
        pytest.param("Nesakysiu adreso", "Be adreso negaliu", id="atsisakymas"),
        pytest.param("Čia Petras, nuomininkas", "Supratau", id="vardas ir rolė"),
        pytest.param("Dingo vakar po audros", "Supratau", id="faktas ne laiku"),
    ],
)
def test_after_the_gate_other_answers_keep_the_offer(call, monkeypatch, said, lead):
    c = _gate_committed(call, monkeypatch)
    reply = c.say(said)
    assert c.rule == "identify.offer" and reply.startswith(lead)
    assert "Vilniaus g. 33, butas 2" in reply
    assert c.identity.customer_id is None
    c.say("Taip")
    assert c.identity.customer_id == "CUST112"


def test_after_the_gate_a_goodbye_ends_the_call(call, monkeypatch):
    c = _gate_committed(call, monkeypatch)
    c.say("Viso gero")
    assert c.rule == "identify.give_up.farewell"
    assert c.state.closing.case_closed


def test_after_the_gate_an_account_code_is_offered_back(call, monkeypatch):
    c = _gate_committed(call, monkeypatch)
    reply = c.say("AB-10104")
    assert c.rule == "identify.code_offer" and "S. Dariaus ir S. Girėno g. 25" in reply
    c.say("Taip")
    assert c.identity.customer_id == "CUST104"


# --- (c) another address after identification: one confirmation ----------------------------


def _reopened(call, said="Atsiprašau, sumaišiau — iš tikrųjų skambinu dėl Tilžės gatvės 60 buto 7"):
    c = call(OFFERED)
    for text in ("Neveikia internetas", "Taip", "Paulius", "Taip"):
        c.say(text)
    assert c.identity.customer_id == "CUST112"
    c.say(said)
    assert c.rule == "identification.reopen_confirm_ask"
    c.say("Taip")
    assert c.identity.customer_id is None
    return c


def test_a_yes_to_another_address_is_confirmed_once(call):
    c = _reopened(call)
    assert c.rule == "identify.address_confirm"  # the phase, in the reopening turn
    assert not any(r == "identification.address_heard_confirm" for r in c.rules)
    c.say("Taip")
    assert c.identity.customer_id == "CUST105"
    assert c.rules.count("identify.address_confirm") == 1


def test_another_address_without_parts_asks_the_address(call):
    c = _reopened(call, "Atsiprašau, sumaišiau — iš tikrųjų skambinu dėl kito adreso")
    assert c.rule == "identify.ask_address"
    c.say("Tilžės gatvė 60 butas 7")
    assert c.rule == "identify.address_confirm"
    c.say("Taip")
    assert c.identity.customer_id == "CUST105"


def test_a_no_to_the_reopened_confirmation_asks_again(call):
    c = _reopened(call)
    c.say("Ne")
    assert c.identity.customer_id is None
    assert c.rule.startswith("identify.ask_")


def test_an_unclear_answer_to_the_reopened_confirmation_keeps_the_address(call):
    c = _reopened(call)
    c.say("Haloo!")
    assert c.rule == "identify.address_confirm"
    assert c.identity.profile.house.value == "60" and c.identity.profile.apartment.value == "7"
    c.say("Teisingai.")
    assert c.identity.customer_id == "CUST105"


def test_a_corrected_flat_after_reopening_is_confirmed(call):
    c = _reopened(call)
    reply = c.say("Ne, Tilžės gatvė 60 butas 3")
    assert c.rule == "identify.address_confirm" and "butas 3" in reply
    c.say("Taip")
    assert c.identity.customer_id == "CUST101"


def test_a_goodbye_after_reopening_ends_with_a_callback(call):
    c = _reopened(call)
    c.say("Viso gero")
    assert c.rule == "identify.give_up.farewell"
    assert c.state.closing.case_closed


def test_a_no_to_another_address_keeps_the_customer(call):
    c = call(OFFERED)
    for text in ("Neveikia internetas", "Taip", "Paulius", "Taip"):
        c.say(text)
    c.say("Atsiprašau, sumaišiau — iš tikrųjų skambinu dėl Tilžės gatvės 60 buto 7")
    c.say("Ne, dėl šito")
    assert c.identity.customer_id == "CUST112"
    assert not c.state.identify.active
