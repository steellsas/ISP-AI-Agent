"""Whose contract the call is about, said unasked (T53): „skambinu dėl tėvo" is remembered and the
holder question is not asked; and the result waits until the identification is closed."""

import pytest
from agent.contract.locale import phrase
from agent.perceive.caller import contract_is_mine, detect_caller_relation, stated_relation

from tests.replay import reopened_at

FUNCTION = "Pokalbio eilė (T28)"

GIEDRIUS = "+37060012353"  # CUST009, a silent line
HOLDER = "identification.holder_clarify"
TOLD = "Patikrinau"


@pytest.mark.parametrize(
    ("text", "relation"),
    [
        ("Labą dieną, skamina dėl tėvo, jam internetas nevykia.", "family"),
        ("Labai diena, skamina dėl tėvų.", "family"),
        ("Aš sakiau, kad tėvo vardu.", "family"),
        ("Skambinu dėl savo mamos", "family"),
        ("Dėl mamos, jai neveikia internetas", "family"),
        ("Skambinu dėl mamos Tilžės 60", "family"),
        ("Sutartis šeimos nario vardu", "family"),
        ("Skambinu dėl kaimyno", "helper"),
        ("Labą dieną. Tėvas prašė paskambinti, pas jį nėra interneto.", "family"),
        ("Mama paprašė, kad paskambinčiau", "family"),
        ("Kaimynas prašė paskambinti", "helper"),
        ("Tėvas prašė, kad jums paskambinčiau", "family"),
        ("Mama liepė jums paskambint", "family"),
        # told to do something else; the call is the caller's own
        ("Kaimynas liepė išjungti, paskambinau jums", None),
        ("Kaimynas liepė išjungti paskambinau jums", None),
        ("Vyras liepė perkrauti, dabar skambinu jums", None),
        ("Meistras prašė paskambinti", None),
        ("Tėvas neprašė paskambinti", None),
        ("Tėvas prašė sutvarkyti kompiuterį", None),
        ("Mama prastai girdi, skambinu dėl interneto", None),
        # a relative merely mentioned, a thing of theirs, a denial, no relative at all
        ("Mama sakė, kad neveikia", None),
        ("Vaikas negali mokytis", None),
        ("Brolis atjungė laidą", None),
        ("Draugas patarė paskambinti", None),
        ("Žmonai telefone neveikia", None),
        ("Tėvynės gatvė 5", None),
        ("Reikia padėti", None),
        ("Skambinu dėl interneto", None),
        ("Sutartis mano, žmona namie", None),
        ("Skambinu dėl vaiko pamokų, reikia interneto", None),
        ("Neveikia dėl kaimyno remonto", None),
        ("Ne tėvo vardu, mano", None),
        ("Skambinu ne dėl tėvo", None),
        ("Taip", None),
        ("", None),
    ],
)
def test_a_relation_is_heard_only_about_the_call(text, relation):
    assert stated_relation(text) == relation


@pytest.mark.parametrize(
    ("text", "mine"),
    [
        ("Ne, sutartis mano", True),
        ("Mano vardu sutartis", True),
        ("Mano vardas Jonas", False),
        ("Taip, sutartis ne mano vardu", False),
        ("Sutartis mano mamos", False),
        ("Sutartis mano vyro vardu", False),
        ("Ne mano sutartis", False),
        ("Skambinu dėl brolio, bet sutartis mano", True),
    ],
)
def test_the_caller_takes_the_relation_back(text, mine):
    assert contract_is_mine(text) is mine


@pytest.mark.parametrize(
    ("text", "holder_asked", "relation"),
    [
        ("Taip", True, "holder"),
        ("Taip, aš", True, "holder"),
        ("As", True, "holder"),
        ("Tai pėvo, vardu.", True, "unknown"),
        ("Mano vardas yra Lukas.", True, "unknown"),
        ("Mano vardas yra Lukas.", False, "unknown"),
        ("Aš Lukas", False, "unknown"),
        ("Aš savininkas", False, "holder"),
        ("Sutartis mano vardu", False, "holder"),
    ],
)
def test_a_name_does_not_make_the_caller_the_holder(text, holder_asked, relation):
    assert detect_caller_relation(text, holder_asked=holder_asked) == relation


def test_an_unreadable_answer_leaves_the_relation_unknown(call):
    c = _at_the_name(call, "Neveikia internetas")
    c.say("Mano vardas yra Lukas.")
    c.say("Taip")
    assert c.rule == HOLDER
    c.say("Tai pėvo, vardu.")
    assert c.identity.caller_relation == "unknown"


def test_a_father_who_asked_to_call_is_remembered(call):
    c = _at_the_name(call, "Tėvas prašė paskambinti, pas jį neveikia internetas")
    c.say("Mano vardas yra Lukas.")
    c.say("Taip")
    assert HOLDER not in c.rules and c.identity.caller_relation == "family"


def _at_the_name(call, problem="Skambinu dėl tėvo, neveikia internetas"):
    c = call(GIEDRIUS)
    c.say(problem)
    c.say("Taip")
    assert c.rule == "identification.caller_name"
    return c


# --- the note is used, taken back, dropped ----------------------------------------------------


@pytest.mark.parametrize("answer", ["Taip", "Ne, mano vardas Tomas"])
def test_a_stated_relation_replaces_the_holder_question(call, answer):
    c = _at_the_name(call)
    c.say("Lukas")
    assert c.rule == "identification.name_confirm" and TOLD not in c.replies[-1]
    c.say(answer)
    assert HOLDER not in c.rules
    assert c.identity.caller_relation == "family" and c.identity.stated_relation is None
    assert TOLD in c.replies[-1]


def test_said_with_the_name(call):
    c = _at_the_name(call, "Neveikia internetas")
    c.say("Lukas, skambinu dėl tėvo")
    c.say("Taip")
    assert HOLDER not in c.rules and c.identity.caller_relation == "family"


def test_without_a_relation_the_holder_is_asked_before_the_result(call):
    c = _at_the_name(call, "Neveikia internetas")
    c.say("Lukas")
    c.say("Taip")
    assert c.rule == HOLDER and TOLD not in c.replies[-1]
    c.say("Tėvo vardu")
    assert TOLD in c.replies[-1] and c.identity.caller_relation == "family"


def test_taken_back_the_holder_is_asked(call):
    c = _at_the_name(call)
    c.say("Lukas")
    c.say("Taip, bet sutartis mano")
    assert c.rule == HOLDER


def test_the_holders_exact_name_wins(call):
    c = _at_the_name(call)
    reply = c.say("Giedrius")
    assert c.identity.caller_relation != "family" and c.identity.stated_relation is None
    assert HOLDER not in c.rules and TOLD in reply


@pytest.mark.parametrize("said", [["Lukas", "Ne, Giedrius"], ["Gedrus", "Taip"]])
def test_the_holders_name_read_back_wins_too(call, said):
    c = _at_the_name(call, "Skambinu dėl vaiko, jam neveikia internetas")
    for text in said:
        c.say(text)
    assert c.identity.caller_name == "Giedrius" and c.identity.stated_relation is None
    assert c.identity.caller_relation != "family" and HOLDER not in c.rules


def test_not_my_contract_keeps_the_relation(call):
    c = _at_the_name(call)
    c.say("Lukas, sutartis ne mano vardu")
    c.say("Taip")
    assert HOLDER not in c.rules and c.identity.caller_relation == "family"


def test_a_refused_name_keeps_the_relation(call):
    c = _at_the_name(call)
    reply = c.say("Nesvarbu, koks mano vardas")
    assert c.identity.caller_name == "nenurodyta" and c.identity.caller_relation == "family"
    assert TOLD in reply


# --- the result while the identification is open ------------------------------------------------


def test_a_question_before_the_holder_answer_does_not_let_the_result_out(call):
    c = _at_the_name(call, "Neveikia internetas")
    c.say("Lukas")
    c.say("Taip")
    before = len(c.llm_cards)
    c.say("O kodėl klausiate?")
    said = c.replies[-1] + "".join(c.llm_cards[before:])
    if c.identity.holder_clarify_open:
        assert TOLD not in said and "What it means" not in said
        c.say("Tėvo vardu")
    assert "".join(c.replies).count(TOLD) == 1


def test_a_goodbye_at_the_name_does_not_lose_the_result(call):
    c = _at_the_name(call)
    c.say("Lukas")
    c.say("Viso gero")
    assert c.rule == "dialog.confirm_end"
    c.say("Ne, dar ne")
    assert "".join(c.replies).count(TOLD) == 1


@pytest.mark.parametrize("phone", ["+37060020101", "+37060020102"], ids=["skola", "avarija"])
def test_news_waits_and_is_not_lost(call, phone):
    c = call(phone)
    c.say("Neveikia internetas")
    c.say("Taip")
    c.say("Lukas")
    assert c.rule == "identification.name_confirm"
    c.say("Taip")
    assert c.rule == HOLDER and not c.rules[-1].startswith("inform")
    c.say("Tėvo vardu")
    assert c.rule.startswith("inform."), c.rules


# --- a change of address ------------------------------------------------------------------------


def _relation_known(call):
    c = _at_the_name(call)
    c.say("Lukas")
    c.say("Taip")
    assert c.identity.caller_relation == "family"
    return c


def test_the_relation_does_not_follow_to_another_contract(call):
    c = reopened_at(_relation_known(call), "Ne, skambinu dėl Dainų gatvės 9")
    assert c.identity.customer_id == "CUST007" and c.identity.caller_name == "Lukas"
    assert c.identity.caller_relation == "unknown" and c.identity.stated_relation is None
    assert c.rules.count(HOLDER) == 0


def test_a_relation_said_with_the_new_address_is_about_it(call):
    c = reopened_at(_relation_known(call), "Ne, skambinu dėl kaimyno, Dainų gatvė 9")
    assert c.identity.customer_id == "CUST007" and c.identity.caller_relation == "helper"


def test_there_and_back_the_relation_is_not_brought_back(call):
    c = reopened_at(_relation_known(call), "Ne, skambinu dėl Dainų gatvės 9")
    c = reopened_at(c, "Ne, vis dėlto Vilniaus gatvė 29")
    assert c.identity.customer_id == "CUST009" and c.identity.caller_relation == "unknown"
    assert c.rules.count(HOLDER) == 0


def test_an_open_holder_question_is_not_asked_about_another_contract(call):
    c = _at_the_name(call, "Neveikia internetas")
    c.say("Lukas")
    c.say("Taip")
    assert c.rule == HOLDER
    c = reopened_at(c, "Ne, aš skambinu dėl Dainų gatvės 9")
    assert not c.identity.holder_clarify_open
    assert c.rules.count(HOLDER) == 1
    assert phrase("identification.holder_mismatch_clarify") not in c.replies[-1]
