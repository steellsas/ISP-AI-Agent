"""Identifikacijos fazė: visas adresas dar kartą ir sąžininga pabaiga (D-23).

When the address parts the caller gives lead nowhere, the phase asks the whole address once
more. The same address again is said back („Išgirdau tą patį — tokio adreso neradau") and the
account code is asked; with no code found either, the caller hears what was not found and is
asked for anything else (`more_info`); with nothing new the call ends saying so and the contact
record asks for a callback (variant A). Every answer kind to `address_again` and
the turn after it.
"""

import json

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


def _found(key):
    return phrase(f"identification.phase.{key}")


def _nothing(key="found_no_address", tail="give_up_nothing_found"):
    return phrase(f"identification.phase.{tail}", found=_found(key))


def _more_info_then_nothing(c, key="found_no_address"):
    """The paths are spent: what was not found and „anything else?" first; nothing new ends."""
    assert c.rule == "identify.more_info"
    assert c.replies[-1] == phrase("identification.phase.more_info", found=_found(key))
    c.say("Ne, daugiau nieko neturiu")


def _no_house(house, ask):
    return phrase("identification.phase.house_none", house=house, street="Dainų g.", ask=ask)


def _at_again(call, phone=UNKNOWN):
    """A house the registry does not have, said twice: it is not there, the whole address is
    asked."""
    c = call(phone)
    c.say("Neveikia internetas")
    c.say("Dainų gatvė 99")
    assert c.rule == "identify.house_again"
    assert c.say("99") == _no_house("99", AGAIN)
    assert c.rule == "identify.address_again"
    return c


def _ends_with_callback(c, key="found_no_address"):
    _more_info_then_nothing(c, key)
    assert c.rule == "identify.give_up.nothing_found"
    assert c.replies[-1] == _nothing(key)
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
    assert "identify.address_again" not in c.rules


# --- the same address: said back, then the code, then the honest end ---------------------------


def test_same_address_is_said_back_and_the_code_asked(call):
    c = _at_again(call)
    assert c.say("Dainų gatvė 99") == SAME
    assert c.rule == "identify.ask_code"


def test_same_in_words_is_the_same_address(call):
    c = _at_again(call)
    assert c.say("Tas pats, jau sakiau") == SAME


def test_not_the_same_is_never_the_same_address(call):
    c = _at_again(call)
    assert c.say("Ne, ne tas pats") == phrase("identification.account_code_ask")
    assert "tokio adreso neradau" not in c.replies[-1]


def test_same_inside_other_words_is_not_the_same_address(call):
    c = _at_again(call)
    assert c.say("Kita patikra buvo vakar") == AGAIN_2


def test_city_added_to_the_same_street_is_the_same_address():
    from agent.decide.rules.identify_phase import _another_address

    held = [[None, 0], ["Saulės g.", 1], ["5", 1], [None, 0], None]
    same_with_city = (("Šiauliai", 2), ("Saulės g.", 1), ("5", 1), (None, 0), None)
    assert not _another_address(held, same_with_city)
    other_house = (("Šiauliai", 2), ("Saulės g.", 1), ("7", 1), (None, 0), None)
    assert _another_address(held, other_house)
    no_street = [[None, 0], [None, 0], ["5", 1], [None, 0], None]
    assert _another_address(no_street, (("Šiauliai", 2), (None, 0), ("5", 1), (None, 0), None))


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
    _ends_with_callback(c, "found_neither")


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


def test_code_misses_without_the_retry_end_as_before(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Dainų gatvė")
    assert c.rule == "identify.ask_house"
    for code in ("AB-99999", "AB-99998"):
        c.say(code)
        assert c.rule == "identify.code_miss"
    c.say("AB-99997")
    assert c.rule == "identify.give_up.not_client"


def test_no_code_while_a_new_address_is_built_after_the_retry_asks_its_next_part(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Saulės gatvė 5")
    c.say("Saulės gatvė 5")
    assert c.say("Saulės gatvė 5") == AGAIN
    c.say("Šiauliai")  # a locality where none was held: the registry looks in it
    assert c.rule == "identify.ask_street"
    for _ in range(3):
        c.say("Nežinau")
    assert c.rule == "identify.ask_code"
    c.say("Neturiu kodo")
    assert c.rule == "identify.ask_street"


def test_without_a_number_the_end_says_no_callback_is_possible(call):
    c = _at_again(call, phone="unknown")
    c.say("Dainų gatvė 99")
    c.say("Neturiu kodo")
    _more_info_then_nothing(c)
    assert c.rule == "identify.give_up.nothing_found"
    assert c.replies[-1] == _nothing(tail="give_up_nothing_found_no_number")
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
    assert c.say("98") == _no_house("98", phrase("identification.account_code_ask"))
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
    heard = json.loads(record["summary"])["identifikacija_nepavyko"]
    assert (heard["gatve"], heard["namas"]) == ("Dainų g.", "99")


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


# --- more_info: the phase does not give up before the caller does ----------------------------------


def test_new_address_to_more_info_starts_the_search_again(call):
    c = _at_again(call)
    c.say("Dainų gatvė 99")
    c.say("Neturiu kodo")
    assert c.rule == "identify.more_info"
    c.say("Tilžės gatvė 60, butas 7")
    assert c.rule == "identify.address_confirm"
    c.say("Taip")
    assert c.identity.customer_id == "CUST105"


def test_a_code_to_more_info_offers_its_address(call):
    c = _at_again(call)
    c.say("Dainų gatvė 99")
    c.say("Neturiu kodo")
    assert c.rule == "identify.more_info"
    assert c.say(CODE) == OFFER


def test_a_question_to_more_info_asks_it_again_then_ends(call):
    c = _at_again(call)
    c.say("Dainų gatvė 99")
    c.say("Neturiu kodo")
    assert c.rule == "identify.more_info"
    c.say("Kokią informaciją turite omenyje?")
    assert c.rule == "identify.more_info"
    c.say("Nieko neturiu")
    assert c.rule == "identify.give_up.nothing_found"


def test_more_info_is_asked_at_most_twice_a_call(call):
    c = _at_again(call)
    c.say("Dainų gatvė 99")
    c.say("Neturiu kodo")
    assert c.rule == "identify.more_info"
    c.say("Dainų gatvė 97")  # new, and not found either
    for _ in range(6):
        if c.rule.startswith("identify.give_up") or c.rule == "identify.more_info":
            break
        c.say("Nežinau")
    assert c.state.identify.asks.get("more_info", 0) <= 2
