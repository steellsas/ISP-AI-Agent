"""Identifikacijos fazė: visas adresas dar kartą ir sąžininga pabaiga (D-23, `PHASE_OWNED=identify`).

When the address parts the caller gives lead nowhere, the phase asks the whole address once
more. The same address again is said back („Išgirdau tą patį — tokio adreso neradau") and the
account code is asked; with no code found either, the call ends saying what was not found and
the contact record asks for a callback (variant A). Every answer kind to `address_again` and
the turn after it.
"""

import pytest
from agent.contract.locale import phrase

FUNCTION = "Identifikacijos fazė"

UNKNOWN = "+37000000000"
CODE = "AB-10104"  # CUST104: S. Dariaus ir S. Girėno g. 25, butas 45
OFFER = phrase(
    "identification.account_code_echo_offer",
    code="A B 1 0 1 0 4",
    address="S. Dariaus ir S. Girėno g. 25, butas 45",
)
AGAIN = phrase("identification.phase.address_again")
AGAIN_2 = phrase("identification.phase.address_again_2")
SAME = phrase("identification.phase.address_same", ask=phrase("identification.account_code_ask"))
NOTHING = phrase("identification.phase.give_up_nothing_found")


@pytest.fixture(autouse=True)
def _phase_owned(monkeypatch):
    monkeypatch.setenv("PHASE_OWNED", "identify")


def _at_again(call, phone=UNKNOWN):
    """A house the registry does not have, said three times: the whole address is asked."""
    c = call(phone)
    c.say("Neveikia internetas")
    c.say("Dainų gatvė 99")
    assert c.rule == "identify.house_again"
    c.say("99")
    assert c.rule == "identify.house_again"
    assert c.say("99") == AGAIN
    assert c.rule == "identify.address_again"
    return c


def _ends_with_callback(c):
    assert c.rule == "identify.give_up.nothing_found"
    assert c.replies[-1] == NOTHING
    assert c.state.identify.gave_up
    assert c.state.closing.is_complete
    c.session.end_session("hangup")
    assert c.record()["unidentified_reason"] == "callback_requested"


# --- when it is asked ----------------------------------------------------------------------


def test_parts_said_again_and_again_ask_the_whole_address(call):
    _at_again(call)


def test_a_street_the_registry_does_not_know_asks_the_whole_address(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Šiauliai")
    c.say("Saulės gatvė 5")  # the house is new
    c.say("Saulės gatvė 5")
    assert c.say("Saulės gatvė 5") == AGAIN


def test_not_knowing_the_street_is_no_reason_to_ask_it_again(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Šiauliuose")
    for _ in range(3):
        c.say("Nežinau")
    assert c.rule == "identify.ask_code"
    assert "address_again" not in c.rules


# --- the same address: said back, then the code, then the honest end ---------------------------


def test_same_address_is_said_back_and_the_code_asked(call):
    c = _at_again(call)
    assert c.say("Dainų gatvė 99") == SAME
    assert c.rule == "identify.ask_code"


def test_same_in_words_is_the_same_address(call):
    c = _at_again(call)
    assert c.say("Tas pats, jau sakiau") == SAME


def test_yes_it_is_the_same_is_the_same_address(call):
    c = _at_again(call)
    assert c.say("Taip, tas pats") == SAME


def test_no_code_after_the_same_address_ends_saying_what_was_not_found(call):
    c = _at_again(call)
    c.say("Dainų gatvė 99")
    c.say("Neturiu kodo")
    _ends_with_callback(c)
    assert "registruoj" not in c.heard_everything()


def test_plain_no_to_the_code_after_the_same_address_ends(call):
    c = _at_again(call)
    c.say("Dainų gatvė 99")
    c.say("Ne")
    _ends_with_callback(c)


def test_code_not_found_after_the_same_address_ends_with_a_callback(call):
    c = _at_again(call)
    c.say("Dainų gatvė 99")
    for code in ("AB-99999", "AB-99998"):
        c.say(code)
        assert c.rule == "identify.code_miss"
    c.say("AB-99997")
    _ends_with_callback(c)


def test_right_code_after_the_same_address_offers_its_address(call):
    c = _at_again(call)
    c.say("Dainų gatvė 99")
    assert c.say(CODE) == OFFER
    c.say("Taip")
    assert c.identity.customer_id == "CUST104"


def test_not_knowing_the_code_after_the_retry_asks_it_once_more_then_ends(call):
    c = _at_again(call)
    c.say("Dainų gatvė 99")
    assert c.say("Nežinau") == phrase("identification.account_code_retry")
    assert c.rule == "identify.ask_code"
    c.say("Nežinau")
    _ends_with_callback(c)


def test_without_a_number_the_end_says_no_callback_is_possible(call):
    c = _at_again(call, phone="unknown")
    c.say("Dainų gatvė 99")
    c.say("Neturiu kodo")
    assert c.rule == "identify.give_up.nothing_found"
    assert c.replies[-1] == phrase("identification.phase.give_up_nothing_found_no_number")
    assert not c.state.identify.gave_up
    c.session.end_session("hangup")
    assert c.record()["unidentified_reason"] != "callback_requested"


# --- another address: the registry again ----------------------------------------------------------


def test_another_address_is_looked_up_and_committed(call):
    c = _at_again(call)
    c.say("Tilžės gatvė 60, butas 7")
    assert c.rule == "identify.address_confirm"
    c.say("Taip")
    assert c.identity.customer_id == "CUST105"


def test_whole_address_is_asked_again_only_once(call):
    c = _at_again(call)
    c.say("Dainų gatvė 98")  # another house, not found either
    assert c.rule == "identify.house_again"
    c.say("98")
    c.say("98")
    assert c.rule == "identify.ask_code"
    assert c.state.identify.asks["address_again"] == 1
    c.say("Neturiu kodo")
    _ends_with_callback(c)


# --- the other answer kinds -------------------------------------------------------------------------


def test_no_to_the_whole_address_asks_the_code(call):
    c = _at_again(call)
    assert c.say("Ne") == phrase("identification.account_code_ask")
    assert c.rule == "identify.ask_code"


def test_bare_yes_asks_the_address_in_other_words(call):
    c = _at_again(call)
    assert c.say("Taip") == AGAIN_2
    assert c.say("Dainų gatvė 99") == SAME


def test_question_is_answered_and_the_address_asked_again(call):
    c = _at_again(call)
    reply = c.say("O kam jums viso adreso?")
    assert c.rule == "identify.address_again"
    assert reply == phrase("identification.phase.answer_question", ask=AGAIN_2)
    assert c.say("Dainų gatvė 99") == SAME


def test_refusal_is_explained_and_counted(call):
    c = _at_again(call)
    reply = c.say("Nesakysiu adreso")
    assert c.rule == "identify.address_again"
    assert reply == phrase("identification.phase.why_address", ask=AGAIN_2)
    assert c.state.identify.refusals == 1
    c.say("Nesakysiu adreso")
    assert c.rule == "identify.give_up.refused"


def test_farewell_ends(call):
    c = _at_again(call)
    c.say("Gerai, ačiū, viso gero")
    assert c.rule.startswith("identify.give_up.farewell")


def test_hang_up_leaves_the_heard_address_on_the_record(call):
    c = _at_again(call)
    c.session.end_session("hangup")
    record = c.record()
    assert record["customer_id"] is None
    assert record["outcome"] == "unidentified"


def test_fact_out_of_turn_asks_the_address_again_then_the_code(call):
    c = _at_again(call)
    assert c.say("Neveikia nuo vakar vakaro") == AGAIN_2
    assert c.rule == "identify.address_again"
    c.say("Neveikia ir tiek")
    assert c.rule == "identify.ask_code"


def test_name_instead_of_the_address_is_noted_and_the_address_asked(call):
    c = _at_again(call)
    assert c.say("Mano vardas Andrius") == AGAIN_2
    assert any(n.kind == "name" for n in c.state.notes.items)


def test_code_instead_of_the_address_offers_its_address(call):
    c = _at_again(call)
    assert c.say(f"Turiu kodą {CODE}") == OFFER
    c.say("Taip")
    assert c.identity.customer_id == "CUST104"


def test_unserved_city_instead_of_the_address_is_said_at_once(call):
    c = _at_again(call)
    assert c.say("Vilnius").startswith("Vilniuje paslaugų neteikiame")
    assert c.rule == "identify.city_not_served"
