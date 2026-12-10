"""Identifikacijos fazė: abonento kodas balsu ir namo klausimo ratas (D-23).

Live calls ID-6 and ID-7 failed with the flag on. Speech writes the code „A, B, 1, 0, 1, 0,
3." — it was not read, and „1, 0" became house 10; „Aš diktuoju abonento kodą" to the house
question asked the house again; the same house that is not there was asked four or five
times; „3 kartą jau sakiau" became house 3 and „A 0." house 0. Every answer kind to the
changed questions (`house_again`, the house not there, `code_go`) and the turn after it; the
two calls replayed from their own transcripts.
"""

import pytest
from agent.contract.locale import phrase

FUNCTION = "Identifikacijos fazė"

UNKNOWN = "+37069900001"  # a number that is no customer's (ID-6)
CODE_103 = "A, B, 1, 0, 1, 0, 3."  # CUST103: Žemaitės g. 14, butas 2
OFFER_103 = phrase(
    "identification.account_code_echo_offer",
    code="A B 1 0 1 0 3",
    address="Žemaitės g. 14, butas 2",
)
HOUSE_40 = phrase("identification.phase.house_again", house="40", street="Žemaitės g.")
AGAIN = phrase("identification.phase.address_again")
AGAIN_2 = phrase("identification.phase.address_again_2")
CODE_ASK = phrase("identification.account_code_ask")
CODE_RETRY = phrase("identification.account_code_retry")
SAME = phrase("identification.phase.address_same", ask=CODE_ASK)
CODE_GO = phrase("identification.phase.code_go")
CODE_GO_2 = phrase("identification.phase.code_go_2")


def _none(house, ask):
    return phrase("identification.phase.house_none", house=house, street="Žemaitės g.", ask=ask)


def _at_house(call, phone=UNKNOWN):
    """Žemaitės g. has no house 40: the house is asked again."""
    c = call(phone)
    c.say("Neveikia internetas")
    assert c.say("Žemaitės gatvė, 40.") == HOUSE_40
    assert c.rule == "identify.house_again"
    return c


# --- the live calls, replayed ---------------------------------------------------------------


def test_id7_code_by_voice_after_the_house_is_not_there(call):
    """ID-7 (20261207-102739-365644-0004), the caller's words as speech wrote them."""
    c = call("unknown")
    c.say("Nevyk internetas.")
    c.say("Žemaitės gatvė, 40.")
    assert c.rule == "identify.house_again"
    assert c.say("4 0.") == _none("40", AGAIN)
    assert c.rule == "identify.address_again"
    assert c.say("Mhm.") == AGAIN_2
    assert c.say("Mhm. Žemaitės gatvė, 40, būtas 2.") == SAME
    assert c.rule == "identify.ask_code"
    assert c.say("Aha, palaukit, oi. jei nesaskaitos, paieškosiu.") == CODE_RETRY
    assert c.state.intake.problem_type == "internet_down"
    assert c.say(f"A. A. Radau, tuoj, tik tuoj. {CODE_103}") == OFFER_103
    assert c.rule == "identify.code_offer"
    c.say("Taip.")
    assert c.identity.customer_id == "CUST103"
    assert "identify.give_up.no_progress" not in c.rules


def test_id6_same_house_twice_then_no_code_ends_honestly(call):
    """ID-6 (20261207-102359-760309-0003): the house said twice, „A", „A 0.", no code."""
    c = call(UNKNOWN)
    c.say("Nevykia internetos.")
    c.say("Žemaitės gatvė, 40.")
    assert c.rule == "identify.house_again"
    assert c.say("4040") == _none("40", AGAIN)
    c.say("A")
    assert c.rule == "identify.address_again"
    c.say("A 0.")
    assert c.identity.profile.house.value == "40"
    assert c.rule == "identify.ask_code"
    c.say("Neabonento kodą neturiu.")
    assert c.rule == "identify.more_info"
    c.say("Ne")
    assert c.rule == "identify.give_up.nothing_found"
    assert c.rules.count("identify.house_again") == 1
    assert c.state.identify.gave_up


# --- the house that is not there: every answer to `house_again` -------------------------------


def test_same_number_again_says_the_house_is_not_there(call):
    c = _at_house(call)
    assert c.say("40") == _none("40", AGAIN)
    assert c.rule == "identify.address_again"


def test_number_said_twice_in_one_word_is_one_number(call):
    c = _at_house(call)
    c.say("4040")
    assert c.identity.profile.house.value == "40"
    assert c.rule == "identify.address_again"


def test_number_said_twice_with_a_space_is_one_number(call):
    c = _at_house(call)
    c.say("40 40")
    assert c.identity.profile.house.value == "40"
    assert c.rule == "identify.address_again"


def test_complaint_with_a_count_is_no_house_number(call):
    c = _at_house(call)
    reply = c.say("Ne, nebesakysiu, 3 kartą jau tau sakytų numerį.")
    assert c.identity.profile.house.value == "40"
    assert reply == _none("40", AGAIN)
    assert c.rule == "identify.address_again"


def test_already_said_with_the_number_is_the_same_house(call):
    c = _at_house(call)
    assert c.say("Taip sakiau, 40.") == _none("40", AGAIN)


def test_zero_is_no_house_number(call):
    c = _at_house(call)
    c.say("A 0.")
    assert c.identity.profile.house.value == "40"
    assert c.rule == "identify.house_again"


def test_another_number_not_found_is_asked_again(call):
    c = _at_house(call)
    c.say("38")
    assert c.rule == "identify.house_again"
    assert c.say("38") == _none("38", AGAIN)


def test_another_number_found_goes_on(call):
    c = _at_house(call)
    c.say("14")
    assert c.rule == "identify.ask_apartment"
    c.say("2")
    assert c.rule == "identify.address_confirm"


def test_house_is_asked_again_at_most_the_limit(call):
    from agent.contract import limits

    c = _at_house(call)
    for _ in range(limits.get("ident_house_again_asks_max") - 1):
        c.say("Nesupratau")
        assert c.rule == "identify.house_again"
    assert c.say("Nesupratau") == _none("40", AGAIN)
    assert c.rule == "identify.address_again"


def test_numbers_that_lead_nowhere_say_the_last_is_not_there(call):
    c = _at_house(call)
    c.say("38")
    assert c.rule == "identify.house_again"
    assert c.say("36") == _none("36", AGAIN)


def test_question_to_the_house_question_asks_the_house_again(call):
    c = _at_house(call)
    c.say("O kam jums namo numeris?")
    assert c.rule == "identify.house_again"
    assert c.say("40") == _none("40", AGAIN)


def test_no_to_the_house_question_asks_the_house_again(call):
    c = _at_house(call)
    c.say("Ne")
    assert c.rule == "identify.house_again"


def test_farewell_to_the_house_question_ends(call):
    c = _at_house(call)
    c.say("Gerai, viso gero")
    assert c.rule.startswith("identify.give_up.farewell")


def test_code_to_the_house_question_offers_its_address(call):
    c = _at_house(call)
    assert c.say(CODE_103) == OFFER_103
    assert c.identity.profile.house.value != "10"
    c.say("Taip")
    assert c.identity.customer_id == "CUST103"


def test_after_the_house_is_not_there_the_same_address_asks_the_code(call):
    c = _at_house(call)
    c.say("40")
    assert c.say("Žemaitės gatvė 40, butas 2") == SAME
    assert c.rule == "identify.ask_code"


def test_after_the_house_is_not_there_another_address_is_looked_up(call):
    c = _at_house(call)
    c.say("40")
    c.say("Tilžės gatvė 60, butas 7")
    assert c.rule == "identify.address_confirm"


def test_after_the_whole_address_the_house_not_there_asks_the_code(call):
    c = _at_house(call)
    c.say("40")
    c.say("Žemaitės gatvė 38")  # another house, not there either
    assert c.rule == "identify.house_again"
    assert c.say("38") == _none("38", CODE_ASK)
    assert c.rule == "identify.ask_code"
    c.say("Neturiu kodo")
    assert c.rule == "identify.more_info"
    c.say("Ne")
    assert c.rule == "identify.give_up.nothing_found"


# --- the code offered while another part is asked: `code_go` ----------------------------------


def _at_code_go(call):
    c = _at_house(call, phone="unknown")
    assert c.say("Aš diktuoju abonento kodą.") == CODE_GO
    assert c.rule == "identify.code_go"
    return c


def test_offer_to_dictate_the_code_asks_for_it(call):
    _at_code_go(call)


def test_question_naming_the_code_asks_for_it(call):
    c = _at_house(call)
    c.say("Tai abonento kodą gali diktuoti?")
    assert c.rule == "identify.code_go"


def test_code_go_keeps_the_phase_own_code_asks(call):
    c = _at_code_go(call)
    assert c.state.identify.asks.get("ask_code", 0) == 0


def test_code_go_then_the_code_with_letters_offers_its_address(call):
    c = _at_code_go(call)
    assert c.say(CODE_103) == OFFER_103
    c.say("Taip")
    assert c.identity.customer_id == "CUST103"


def test_code_go_then_bare_digits_are_the_code(call):
    c = _at_code_go(call)
    assert c.say("1, 0, 1, 0, 3") == OFFER_103


def test_code_go_then_a_code_not_found_is_said_back(call):
    c = _at_code_go(call)
    c.say("A, B, 9, 9, 9, 9, 9")
    assert c.rule == "identify.code_miss"
    assert c.identity.profile.house.value == "40"


def test_code_go_then_waiting_asks_it_again(call):
    c = _at_code_go(call)
    assert c.say("Palaukit, ieškau") == CODE_GO_2
    assert c.rule == "identify.code_go"


def test_code_go_then_a_yes_asks_it_again(call):
    c = _at_code_go(call)
    c.say("Taip")
    assert c.rule == "identify.code_go"


def test_code_go_then_a_question_asks_it_again(call):
    c = _at_code_go(call)
    c.say("Kur tą kodą rasti?")
    assert c.rule == "identify.code_go"


def test_code_go_then_no_code_goes_on_with_the_address(call):
    c = _at_code_go(call)
    c.say("Neturiu kodo")
    assert c.rule == "identify.house_again"


def test_code_go_then_an_address_is_looked_up(call):
    c = _at_code_go(call)
    c.say("Tilžės gatvė 60, butas 7")
    assert c.rule == "identify.address_confirm"


def test_code_go_then_farewell_ends(call):
    c = _at_code_go(call)
    c.say("Ačiū, viso gero")
    assert c.rule.startswith("identify.give_up.farewell")


def test_code_go_then_a_name_is_noted(call):
    c = _at_code_go(call)
    c.say("Mano vardas Andrius")
    assert any(n.kind == "name" for n in c.state.notes.items)
    assert not c.rule.startswith("identify.give_up")


# --- the code said without a question ----------------------------------------------------------


def test_code_with_letters_at_the_start_offers_its_address(call):
    c = call("unknown")
    said_back = phrase("problem.internet_down.said_back")
    assert c.say(f"Neveikia internetas, mano kodas {CODE_103}") == f"{said_back} {OFFER_103}"


def test_code_digits_leave_no_other_reading(call):
    c = _at_house(call)
    c.say("A, B, 9, 9, 1, 0, 1")
    assert c.rule == "identify.code_miss"
    assert c.state.identity.address_readings == []


def test_house_and_flat_with_a_dash_to_the_code_question_is_no_code(call):
    c = _at_house(call)
    c.say("40")
    c.say("40")
    assert c.rule == "identify.ask_code"
    c.say("25-45")
    assert c.rule != "identify.code_miss"
    assert "identify.code_miss" not in c.rules


def test_yes_to_the_read_back_that_mentions_the_code_commits(call):
    c = call("unknown")
    c.say("Neveikia internetas")
    c.say("Žemaitės gatvė 14, butas 2")
    assert c.rule == "identify.address_confirm"
    c.say("Taip, galiu ir abonento kodą pasakyti")
    assert c.identity.customer_id == "CUST103"


def test_another_street_asks_its_own_house_again(call):
    c = _at_house(call)
    c.say("40")
    assert c.rule == "identify.address_again"
    c.say("Tilžės gatvė 40")
    assert c.rule == "identify.house_again"
    assert c.replies[-1] == phrase(
        "identification.phase.house_again", house="40", street="Tilžės g."
    )


def test_code_digits_never_become_the_house(call):
    c = _at_house(call)
    c.say("Ieškau kodo... A, B, 9, 9, 9, 9, 9")
    assert c.rule == "identify.code_miss"
    assert c.identity.profile.house.value == "40"
    assert c.identity.profile.apartment.value is None


def test_street_with_digits_to_the_code_question_is_an_address(call):
    c = _at_house(call)
    c.say("40")
    c.say("40")  # the same: the code is asked
    assert c.rule == "identify.ask_code"
    c.say("Tilžės 60, butas 7")
    assert c.rule == "identify.address_confirm"


# --- the honest end and the problem while looking for the code ----------------------------------


def test_safety_cap_after_the_code_was_tried_ends_as_nothing_found():
    from types import SimpleNamespace

    from agent.decide.rules.identify_phase import _stale_end

    spent = SimpleNamespace(identify=SimpleNamespace(address_spent=True))
    assert _stale_end(spent) == "nothing_found"
    fresh = SimpleNamespace(identify=SimpleNamespace(address_spent=False))
    assert _stale_end(fresh) == "no_progress"


def test_looking_for_the_bill_keeps_the_problem(call):
    c = _at_house(call)
    c.say("40")
    c.say("40")
    assert c.rule == "identify.ask_code"
    c.say("Palaukit, ieškau sąskaitos")
    assert c.state.intake.problem_type == "internet_down"
    assert c.rule == "identify.ask_code"


def test_problem_corrected_before_the_code_question_as_before(call):
    c = call("unknown")
    c.say("Neveikia televizija")
    assert c.state.intake.problem_type not in (None, "internet_down")
    c.say("Ne, atsiprašau, neveikia internetas")
    assert c.state.intake.problem_type == "internet_down"


# --- the readers, both ways: what was read before and what is read now --------------------------

CODES = [
    # read before and now
    pytest.param("AB-10104", "AB-10104", id="pilnas kodas"),
    pytest.param("ab 10104", "AB-10104", id="mažosios, tarpas"),
    pytest.param("AB 1 0 1 0 4", "AB-10104", id="skaitmenys su tarpais"),
    pytest.param("10104", "AB-10104", id="tik skaičiai"),
    # read now, not before
    pytest.param("A, B, 1, 0, 1, 0, 3.", "AB-10103", id="kableliai (ID-7)"),
    pytest.param("A. A. Radau, tuoj. A, B, 1, 0, 1, 0, 3.", "AB-10103", id="sakinyje (ID-7)"),
    pytest.param("A. B. 10103", "AB-10103", id="taškai po raidžių"),
    pytest.param("ą bė vienas nulis vienas nulis trys", "AB-10103", id="raidės žodžiais"),
    pytest.param("1, 0, 1, 0, 3", "AB-10103", id="skaitmenys su kableliais"),
    # never a code
    pytest.param("25 45", "AB-2545", id="dvi grupės per tarpą (kaip anksčiau)"),
    pytest.param("Tilžės 60, butas 3", None, id="adresas su kableliu"),
    pytest.param("Dariaus ir Girėno 25-45", None, id="namas ir butas per brūkšnelį"),
    pytest.param("25, 45", None, id="namas ir butas per kablelį"),
    pytest.param("Dariaus ir Girėno 25, butas 45", None, id="ilgas adresas"),
    pytest.param("Žemaitės gatvė, 40, būtas 2.", None, id="adresas su butu (ID-7)"),
    pytest.param("AB 1234567", None, id="per daug skaitmenų"),
    pytest.param("Labas, neveikia", None, id="be skaičių"),
]


@pytest.mark.parametrize(("said", "code"), CODES)
def test_the_code_is_read(said, code):
    from agent.decide.rules.identification import _read_account_code

    assert _read_account_code(said)[0] == code


HOUSES = [
    # read before and now
    pytest.param("Tilžės 60 butas 3", ("60", "3"), id="namas ir butas"),
    pytest.param("Žemaitės gatvė 40", ("40", None), id="namas"),
    pytest.param("namas 30", ("30", None), id="namas su žodžiu"),
    pytest.param("Žemaitės 10", ("10", None), id="namas 10"),
    pytest.param("40 40", ("40", None), id="pakartotas skaičius"),
    # read before, no longer
    pytest.param("Ne, nebesakysiu, 3 kartą jau sakiau", (None, None), id="skundas su skaičiumi"),
    pytest.param("Du kartus sakiau, Žemaitės 40", ("40", None), id="skundas ir namas"),
    pytest.param("A 0.", (None, None), id="nulis"),
    pytest.param("Tilžės 60 kartu su mama", ("60", None), id="kartu nėra skaičiavimas"),
    pytest.param("Žemaitės 40, kiek kartų sakiau", ("40", None), id="kiek kartų be skaičiaus"),
]


@pytest.mark.parametrize(("said", "numbers"), HOUSES)
def test_the_house_is_read(said, numbers):
    from .helpers import extract

    reading = extract(said)
    assert (reading.house, reading.apartment) == numbers
