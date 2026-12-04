"""Identifikacijos fazė: abonento kodas ir neaptarnaujamas miestas (D-23, `PHASE_OWNED=identify`).

Eval I4 and I5 failed with the flag on: the phase had no account-code path („AB-10104" became
house 10104 and the registry was asked for the city "None") and no served-area check
(„Vilnius" became Šiauliai's Vilniaus g. and the house was asked again and again). Every answer
kind to the new questions (`ask_code`, `code_miss`, `code_offer`, `city_not_served`) and the
turn after it.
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


@pytest.fixture(autouse=True)
def _phase_owned(monkeypatch):
    monkeypatch.setenv("PHASE_OWNED", "identify")


def _resolve_args(c) -> list[dict]:
    return [e.get("args") or {} for e in c.of("tool_call") if e.get("name") == "resolve_address"]


def _at_code_question(call):
    """Three answers with nothing new: the phase asks for the account code (I4)."""
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Nežinau adreso, aš ne namie")
    c.say("Negaliu dabar pasakyti")
    assert c.rule == "identify.ask_address"
    reply = c.say("Na tikrai neprisimenu")
    assert c.rule == "identify.ask_code"
    assert reply == phrase("identification.account_code_ask")
    return c


# --- the account code ------------------------------------------------------------------------


def test_i4_code_after_three_empty_answers_offers_its_address_and_commits(call):
    c = _at_code_question(call)
    assert c.say(f"Mano abonento kodas {CODE}") == OFFER
    assert c.rule == "identify.code_offer"
    assert c.identity.profile.house.value != "10104"
    c.say("Taip")
    assert c.identity.customer_id == "CUST104"
    assert c.rule == "identification.caller_name"
    c.say("Vilma")
    assert c.rule == "identification.name_confirm"


def test_code_said_before_it_is_asked_is_taken(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    assert c.say(f"Turiu kodą {CODE}") == OFFER
    c.say("Taip")
    assert c.identity.customer_id == "CUST104"


def test_code_digits_are_never_a_house_number_nor_progress(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Dainų gatvė")
    assert c.rule == "identify.ask_house"
    stale = c.state.identify.stale_turns
    c.say("AB 99999")  # a code not in the database
    assert c.rule == "identify.code_miss"
    assert c.identity.profile.house.value is None
    assert c.state.identify.stale_turns == stale  # not progress; the miss has its own limit


def test_bare_number_is_a_code_only_when_the_code_was_asked(call):
    c = _at_code_question(call)
    assert c.say("10104") == OFFER


def test_bare_number_without_street_or_city_asks_no_registry_for_none(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Penkiolika")
    assert all(a.get("city") != "None" for a in _resolve_args(c))
    assert c.rule == "identify.ask_address"


def test_code_not_found_is_said_back_then_ends_after_the_limit(call):
    c = _at_code_question(call)
    assert c.say("AB-99999") == phrase("identification.account_code_miss", code="A B 9 9 9 9 9")
    assert c.rule == "identify.code_miss"
    c.say("AB-99998")
    assert c.rule == "identify.code_miss"
    reply = c.say("AB-99997")
    assert c.rule == "identify.give_up.not_client"
    assert reply == phrase("identification.not_client_goodbye")
    assert c.state.closing.is_complete


def test_code_miss_then_right_code_offers_the_address(call):
    c = _at_code_question(call)
    c.say("AB-99999")
    assert c.say(CODE) == OFFER


def test_no_code_and_no_address_ends_without_a_ticket(call):
    c = _at_code_question(call)
    reply = c.say("Neturiu jokio kodo")
    assert c.rule == "identify.give_up.not_client"
    assert reply == phrase("identification.not_client_goodbye")
    assert not c.state.identify.gave_up  # no callback request: nothing to find
    c.session.end_session("hangup")
    assert c.record()["unidentified_reason"] != "callback_requested"


def test_plain_no_to_the_code_question_is_no_code(call):
    c = _at_code_question(call)
    c.say("Ne")
    assert c.rule == "identify.give_up.not_client"


def test_no_code_while_the_address_is_being_built_asks_its_next_part(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Šiauliuose")
    assert c.rule == "identify.ask_street"
    for _ in range(3):
        c.say("Nežinau")
    assert c.rule == "identify.ask_code"
    c.say("Neturiu kodo")
    assert c.rule == "identify.ask_street"
    c.say("Nežinau")
    assert c.rule == "identify.ask_street"  # no code: it is not asked again


def test_found_street_keeps_its_path_instead_of_the_code(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Dainų gatvė")
    for _ in range(4):
        c.say("Nežinau")
    assert c.rule == "identify.ask_house"


def test_yes_or_talk_about_the_code_asks_it_again_in_other_words(call):
    c = _at_code_question(call)
    assert c.say("Taip") == phrase("identification.account_code_retry")
    assert c.rule == "identify.ask_code"
    c.say("Kodas kažkur sąskaitoje, palaukit")
    assert c.rule == "identify.ask_code"
    assert c.say(CODE) == OFFER


def test_address_instead_of_the_code_goes_the_address_way(call):
    c = _at_code_question(call)
    c.say("Dainų gatvė 5")
    assert c.rule == "identify.ask_apartment"


def test_question_to_the_code_question_answers_and_asks_it_again(call):
    c = _at_code_question(call)
    reply = c.say("O kur aš jį rasiu?")
    assert c.rule == "identify.ask_code"
    assert reply == phrase(
        "identification.phase.answer_question", ask=phrase("identification.account_code_retry")
    )


def test_farewell_to_the_code_question_ends(call):
    c = _at_code_question(call)
    c.say("Ačiū, viso gero")
    assert c.rule.startswith("identify.give_up.farewell")


def test_no_to_the_code_offer_asks_the_address(call):
    c = _at_code_question(call)
    c.say(CODE)
    c.say("Ne, ne tas")
    assert c.identity.customer_id is None
    assert c.identity.phone_candidate is None
    assert c.rule == "identify.ask_address"


def test_other_address_to_the_code_offer_goes_the_address_way(call):
    c = _at_code_question(call)
    c.say(CODE)
    c.say("Ne, Dainų gatvė 5")
    assert c.identity.profile.street.value == "Dainų g."
    assert c.rule == "identify.ask_apartment"


def test_wait_for_the_code_asks_it_again_never_ends(call):
    c = _at_code_question(call)
    c.say("Neturiu dabar, palaukit")
    assert c.rule == "identify.ask_code"
    assert c.say(CODE) == OFFER


def test_yes_again_and_again_to_the_code_question_meets_the_safety_cap(call):
    from agent.contract import limits

    c = _at_code_question(call)
    for _ in range(limits.get("ident_no_progress_max") + 1):
        c.say("Taip")
        if c.rule.startswith("identify.give_up"):
            break
    assert c.rule == "identify.give_up.no_progress"


def test_code_of_a_customer_without_a_street_asks_the_address(call, monkeypatch):
    from agent.decide.rules import identification

    def no_street(state, rt, code):
        state.identity.phone_candidate = {"customer_id": "CUST999", "street": None}
        return state.identity.phone_candidate

    monkeypatch.setattr(identification, "find_by_code", no_street)
    c = _at_code_question(call)
    c.say(CODE)
    assert c.rule == "identify.ask_address"
    assert c.identity.phone_candidate is None
    assert c.state.identify.code_misses == 0


def test_no_code_after_a_miss_ends(call):
    c = _at_code_question(call)
    c.say("AB-99999")
    c.say("Neturiu kito kodo")
    assert c.rule == "identify.give_up.not_client"


def test_question_after_a_miss_asks_the_code_again(call):
    c = _at_code_question(call)
    c.say("AB-99999")
    c.say("O kur jį rasti?")
    assert c.rule == "identify.ask_code"


def test_question_to_the_code_offer_offers_it_again(call):
    c = _at_code_question(call)
    c.say(CODE)
    c.say("O kas čia per adresas?")
    assert c.identity.customer_id is None
    assert c.rule == "identify.offer"
    c.say("Taip")
    assert c.identity.customer_id == "CUST104"


# --- a city we do not serve --------------------------------------------------------------------


def test_i5_city_not_served_at_once_then_code_then_honest_end(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    reply = c.say("Vilnius, Gedimino prospektas 1")
    assert c.rule == "identify.city_not_served"
    assert reply == phrase("identification.phase.city_not_served", city="Vilniuje")
    assert reply.startswith("Vilniuje paslaugų neteikiame")
    p = c.identity.profile
    assert (p.city.value, p.street.value, p.house.value) == (None, None, None)
    assert "Vilniaus g." not in c.heard_everything()
    assert c.say("Tikrai Vilnius, ten gyvenu") == phrase("identification.account_code_ask")
    assert c.rule == "identify.ask_code"
    c.say("Kito adreso neturiu")
    assert c.rule == "identify.give_up.not_client"
    assert "registruoj" not in c.heard_everything()


def test_unserved_city_is_named_in_any_form(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    assert c.say("Gyvenu Kaune").startswith("Kaune paslaugų neteikiame")


def test_every_unserved_city_stem_has_its_name():
    from agent.contract.locale import vocab, vocab_map

    assert set(vocab("big_city_stems")) == set(vocab_map("big_city_names"))


def test_vilniaus_street_is_a_street_in_siauliai(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Vilniaus gatvė 5")
    assert c.rule != "identify.city_not_served"
    assert c.identity.profile.street.value == "Vilniaus g."


def test_served_address_after_city_not_served_goes_the_address_way(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Kaunas")
    assert c.rule == "identify.city_not_served"
    c.say("Šiauliai, Dainų gatvė 5")
    assert c.rule == "identify.ask_apartment"


def test_yes_to_city_not_served_asks_the_address(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Kaunas")
    c.say("Taip")
    assert c.rule == "identify.ask_address"


def test_no_to_city_not_served_asks_the_code(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Klaipėda")
    c.say("Ne")
    assert c.rule == "identify.ask_code"


def test_question_to_city_not_served_is_answered_with_the_next_step(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Kaunas")
    c.say("O kodėl tik Šiauliuose?")
    # „Šiauliuose" is read as the locality: the street is asked, not the code.
    assert c.rule == "identify.ask_street"
    assert c.replies[-1].startswith(phrase("identification.phase.answer_question", ask="")[:20])


def test_unserved_city_again_after_the_code_was_asked_enough_ends(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Vilnius")
    assert c.rule == "identify.city_not_served"
    c.say("Vilnius")
    assert c.rule == "identify.ask_code"
    c.say("Vilnius")
    assert c.rule == "identify.ask_code"
    c.say("Vilnius")
    assert c.rule == "identify.give_up.not_client"


def test_unserved_city_after_no_code_is_not_asked_the_code_again(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Kaunas")
    c.say("Ne")
    assert c.rule == "identify.ask_code"
    c.say("Šiauliuose, neturiu kodo")
    assert c.rule == "identify.ask_street"
    c.say("Kaunas")
    assert c.rule != "identify.ask_code"


def test_refusal_to_city_not_served_is_explained(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Kaunas")
    c.say("Nesakysiu adreso")
    assert c.state.identify.refusals == 1
    assert not c.rule.startswith("identify.give_up")


def test_farewell_to_city_not_served_ends(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Kaunas")
    c.say("Gerai, ačiū, viso gero")
    assert c.rule.startswith("identify.give_up.farewell")


# --- the old ladder is unchanged with the flag off ---------------------------------------------


def test_flag_off_city_not_served_still_from_the_old_ladder(call, monkeypatch):
    monkeypatch.delenv("PHASE_OWNED")
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    reply = c.say("Vilnius, Gedimino prospektas 1")
    assert reply == phrase("identification.city_not_served")
    assert not c.rule.startswith("identify.")
