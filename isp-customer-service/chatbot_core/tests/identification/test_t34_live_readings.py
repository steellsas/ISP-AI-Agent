"""The T27 live calls' local readings (T34, contract 3.2): a name taken from the wrong word
(#127 „Net", #132 „Pau", #122 „Koks") and a spelling taken as a city (#129)."""

import pytest

FUNCTION = "Identifikacijos skaitymai (T34)"

UNKNOWN = "+37000000000"
PAULIUS = "+37060020112"  # CUST112, Paulius Vasiliauskas — the T27 calls …0007, …0009
KESTUTIS = "+37060020110"  # CUST110, Kęstutis Balčiūnas — the T27 call …0001


def _at_the_name(call, phone):
    """The phone's address offered and taken; the name is asked."""
    c = call(phone)
    c.say("Neveikia internetas")
    assert c.rule == "identify.offer"
    c.say("Taip")
    assert c.rule == "identification.caller_name", c.rule
    return c


# --- the name ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("phone", "said", "name"),
    [
        # #127: the name after its marker, not the first capitalised word.
        (PAULIUS, "Net įsingai, man atsipa… Aš vardu esu Paulius.", "Paulius"),
        # #132: ASR capitalised the middle of the name.
        (PAULIUS, "PauLius.", "Paulius"),
        # #122: a question word after „vardas" is no name.
        (KESTUTIS, "Mano vardas koks? Kęstutis.", "Kęstutis"),
    ],
    ids=["127-vardu-esu", "132-PauLius", "122-koks"],
)
def test_live_the_name_and_the_turn_after(call, phone, said, name):
    c = _at_the_name(call, phone)
    c.say(said)
    assert c.identity.caller_name == name
    # K8: the holder's exact name brings the result, whatever stands around it.
    assert c.rule == "identification.result_to_procedure" or c.rule.startswith("case."), c.rule
    assert not c.identity.holder_clarify_open  # the holder's own name: no „another name"
    c.say("Taip")
    assert c.identity.caller_name == name
    assert c.rule not in ("identification.holder_clarify", "identification.name_confirm")


def test_live_0009_a_beginning_of_the_holders_name_is_no_mismatch(call):
    """„Pau" heard for „Paulius": said back as heard, never „the contract is in another name"."""
    c = _at_the_name(call, PAULIUS)
    c.say("Pau")
    assert c.identity.caller_name == "Pau"
    c.say("Taip")
    assert not c.identity.holder_clarify_open
    assert c.rule != "identification.holder_clarify"


def test_another_name_is_still_a_mismatch(call):
    c = _at_the_name(call, PAULIUS)
    c.say("Tomas")
    c.say("Taip")
    assert c.rule == "identification.holder_clarify"


# --- #129: a spelling is no city ---------------------------------------------------------------


LIVE_0008 = "V kaip Vilnius, I kaip Ignas, L kaip Linas"


def _at_the_choice(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    assert c.rule == "identify.ask_address"
    reply = c.say(LIVE_0008)
    assert c.rule == "identify.choose_street", c.rule
    assert "Vilniaus g." in reply and "Vilties g." in reply
    return c


def test_live_0008_a_spelling_to_the_address_question_is_no_city(call):
    """The letters fit two streets: offered as a choice, no city named, no street guessed."""
    c = _at_the_choice(call)
    assert "identify.city_not_served" not in c.rules
    assert not c.identity.profile.street.value


@pytest.mark.parametrize(
    ("said", "street", "rule"),
    [
        ("Vilniaus", "Vilniaus g.", "identify.ask_house"),  # a choice is no city
        ("Antrą", "Vilniaus g.", "identify.ask_house"),
        ("Ne, Vilniaus gatvė 29", "Vilniaus g.", "identify.address_confirm"),
        ("Ne", None, "identify.ask_address"),
        ("O kokių dar yra?", None, "identify.choose_street"),
        ("Hmm", None, "identify.choose_street"),
    ],
    ids=str,
)
def test_the_spelled_choice_and_the_turn_after(call, said, street, rule):
    c = _at_the_choice(call)
    c.say(said)
    assert c.identity.profile.street.value == street
    assert c.rule == rule
    if street:
        c.say("29")
        assert c.rule == "identify.address_confirm"
        assert c.identity.profile.street.value == "Vilniaus g."


def test_a_no_to_the_spelled_choice_does_not_offer_it_again(call):
    c = _at_the_choice(call)
    c.say("Ne")
    c.say("Hmm")
    assert c.rule != "identify.choose_street"


def test_a_goodbye_at_the_spelled_choice_ends(call):
    c = _at_the_choice(call)
    c.say("Viso gero")
    assert c.rule.startswith("identify.give_up")


def test_the_spelled_choice_is_offered_twice_then_the_street_is_asked(call):
    c = _at_the_choice(call)
    offers = 1
    for _ in range(5):
        c.say("Hmm")
        offers += c.rule == "identify.choose_street"
    assert offers == 2


def test_a_spelled_street_then_the_house(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("V kaip Vilnius, I kaip Ignas, L kaip Linas, N kaip Nida")
    assert c.identity.profile.street.value == "Vilniaus g."
    c.say("29")
    assert c.rule == "identify.address_confirm"


def test_a_street_said_before_the_spelling_stands(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Vilniaus gatvė, V kaip Vilnius, I kaip Ignas")
    assert c.identity.profile.street.value == "Vilniaus g."
    assert c.rule == "identify.ask_house"


def test_vilnius_said_as_a_city_is_still_not_served(call):
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Vilnius")
    assert c.rule == "identify.city_not_served"


def test_speech_with_kaip_is_no_spelling(call):
    """„Kaip ir sakiau, kaip visada" is speech: the street said with it is read."""
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Kaip ir sakiau, kaip visada, Vilniaus gatvė 29")
    assert c.rule == "identify.address_confirm"


# --- the caller-name reader: every answer kind with the changed name rules --------------------


@pytest.mark.parametrize(
    ("said", "kind", "name"),
    [
        ("Net įsingai, man atsipa… Aš vardu esu Paulius.", "value", "Paulius"),
        ("PauLius.", "value", "Paulius"),
        ("Mano vardas koks? Kęstutis.", "value", "Kęstutis"),
        ("Ne, mano vardas Jonas, internetas neveikia", "value", "Jonas"),
        ("Aš esu Ona", "value", "Ona"),
        ("Taip", "other_answer", None),
        ("Koks jūsų vardas?", "question", None),
        ("Kaip jums atrodo?", "question", None),
        ("Nesvarbu, koks mano vardas", "refusal", None),
        ("Viso gero", "farewell", None),
        ("Aš esu darbe", "unclear", None),
        # The name said first stays the caller's; the one after „aš esu" is a relation.
        ("Tomas, aš esu Jono sūnus", "value", "Tomas"),
        # An all-caps word is no name.
        ("Aš sakau, WIFI neveikia", "unclear", None),
    ],
    ids=str,
)
def test_the_caller_name_reader_kinds(said, kind, name):
    from tests.understanding_layer.test_free_turns import _rules

    r = _rules("caller_name", said)
    assert r.kind.value == kind
    assert r.part("name") == name


def test_a_beginning_of_the_holders_name_matches_only_from_three_letters(make_state):
    from agent.perceive.caller import holder_name_matches, holder_spelling

    state = make_state()
    state.identity.customer_name = "Paulius Vasiliauskas"
    assert holder_name_matches(state, None, "Pau")
    assert holder_spelling(state, "Pau") is None  # never said back as the holder's name
    assert not holder_name_matches(state, None, "Tomas")


def test_speech_with_two_kaip_pairs_still_names_the_city(call):
    """„Ne taip kaip Vilniuje, o kaip Kaune" is speech, not letters: the city is read."""
    c = call(UNKNOWN)
    c.say("Neveikia internetas")
    c.say("Ne taip kaip Vilniuje, o kaip Kaune")
    assert c.rule == "identify.city_not_served"


def test_a_locality_said_with_a_spelling_is_kept():
    from agent.understanding.contracts import Expectation
    from agent.understanding.rules.identify import read_ident

    exp = Expectation(
        question_id="ident_choice",
        expects="value",
        anchor="",
        use_llm=False,
        context={"step": "ask_village", "localities": ["Ginkūnai", "Šiauliai"]},
    )
    reading, _ = read_ident(exp, "Ginkūnai, G kaip Gediminas, I kaip Ignas")
    assert reading.part("place") == "Ginkūnai"
    assert reading.part("city_outside") is None
