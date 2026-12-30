"""The order of a call (T53): address, name, holder, and only then the result, said once —
whoever calls, from any number, whatever the result is."""

import pytest

from tests.phases import CUSTOMERS
from tests.replay import reopened_at

FUNCTION = "Pokalbio eilė (T28)"

ASKED_NAME = "koks jūsų vardas"
HOLDER = "identification.holder_clarify"
TOLD = "Patikrinau"

# customer, the holder's name, what the result is about
RESULTS = {
    "gedimas": ("CUST105", "Mantas", "kitas įrenginys"),
    "skola": ("CUST101", "Tomas", "neapmokėtos sąskaitos"),
    "avarija": ("CUST102", "Rasa", "avarija"),
}
# what the caller says from the name question on; None = the holder's own name
CALLERS = {
    "savininkas": [None],
    "šeimos narys": ["Ona", "Taip", "Žmona"],
    "vardo atsisakymas": ["Nesakysiu"],
    "klausimas prie vardo": ["O kam jums mano vardas?", "Ona", "Taip", "Žmona"],
    "klausimas prie savininko": ["Ona", "Taip", "O kam to reikia?", "Žmona"],
}


@pytest.mark.parametrize("caller", CALLERS)
@pytest.mark.parametrize("known", [True, False], ids=["žinomas", "nežinomas"])
@pytest.mark.parametrize("result", RESULTS)
def test_the_result_comes_after_the_caller_is_known(call, result, known, caller):
    customer, holder, about = RESULTS[result]
    home = CUSTOMERS[customer]
    c = call(home["phone"] if known else "unknown")
    c.say("Laba diena, neveikia internetas")
    if not known:
        c.say(f"Šiauliai, {home['street']} {home['house']}, butas {home['apartment']}")
    c.say("Taip")
    assert ASKED_NAME in c.replies[-1]

    rules = []
    for words in CALLERS[caller]:
        assert not [r for r in c.replies if TOLD in r], c.replies
        c.say(words or holder)
        rules.append(c.rule)
    assert TOLD in c.replies[-1] and about in c.replies[-1], c.replies

    asks_holder = "Žmona" in CALLERS[caller]
    assert (HOLDER in rules) is asks_holder
    c.say("Aišku")
    assert len([r for r in c.replies if TOLD in r]) == 1


@pytest.mark.parametrize("result", ["skola", "avarija"])
@pytest.mark.parametrize("words", ["O kam to reikia?", "Žodžiai", "Žmona", "Aišku"])
def test_the_news_is_told_after_a_question_whatever_comes_next(call, result, words):
    """One question keeps the holder question open; the next turn closes it with the news."""
    c = _asked_back(call, result)
    c.say(words)
    c.say("Aišku")
    assert len([r for r in c.replies if TOLD in r]) == 1, c.replies


def test_a_goodbye_after_the_question_does_not_lose_the_news(call):
    c = _asked_back(call, "skola")
    c.say("Viso gero")
    c.say("Ne, dar ne")
    c.say("Žmona")
    assert len([r for r in c.replies if TOLD in r]) == 1, c.replies


def test_an_address_change_after_the_question_drops_the_old_news(call):
    c = _asked_back(call, "skola")
    c = reopened_at(c, "Ne, skambinu dėl Dainų gatvės 9")
    assert not c.identity.holder_clarify_open and c.identity.holder_clarify_deferred == 0
    assert "liepą" not in "".join(c.replies)  # the new address has its own debt


def _asked_back(call, result):
    c = call(CUSTOMERS[RESULTS[result][0]]["phone"])
    for words in ["Neveikia internetas", "Taip", "Ona", "Taip"]:
        c.say(words)
    assert c.rule == HOLDER
    c.say("O kam to reikia?")
    assert c.identity.holder_clarify_open and c.identity.result_pending
    assert TOLD not in "".join(c.replies)
    return c
