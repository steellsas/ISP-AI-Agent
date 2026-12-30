"""What the ticket says was checked is what the caller said (T53)."""

import pytest
from agent.evidence import extract_client_facts
from agent.executor_flow import _card_reading, _checked_with_client

FUNCTION = "Tiesa tikete (T53)"

SOCKET = "kitoje rozetėje routeris irgi neįsijungė"
CABLE = "maitinimo laidas įkištas"
TO_CABLE = ["Gerai", "Taip, galiu.", "Nedega nė viena"]


def _ticket(c):
    """The reasons and the „Patikrinta su klientu" entries as the technician reads them."""
    found, because, covered = _card_reading(c.state)
    return because, _checked_with_client(c.state, covered)


def _walk(diagnosing, words):
    c = diagnosing("no_mac_observed")
    for text in [*TO_CABLE, *words]:
        c.say(text)
    return c


@pytest.mark.parametrize(
    ("words", "outlet", "lit"),
    [
        ("Ir kitoje rozetėje nedega nė viena", "tried", "no"),
        ("Bandžiau, neužsidegė kitoje rozetėje, vis tiek.", "tried", "no"),
        ("Bandžiau kitą rozetę", "tried", None),
        ("Kitoje rozetėje kiti prietaisai veikia", "tried", None),
        ("Kitoje rozetėje užsidegė", None, None),
        ("Rozetė veikia", None, None),
    ],
)
def test_what_the_words_about_the_socket_give(words, outlet, lit):
    facts = extract_client_facts(words)
    assert (facts.get("outlet_works"), facts.get("other_socket_lit")) == (outlet, lit)


def test_the_other_socket_did_not_help(diagnosing):
    c = _walk(diagnosing, ["Tvirtai įkištas", "Ir kitoje rozetėje nedega nė viena"])
    because, checked = _ticket(c)
    assert SOCKET in because and CABLE in because
    assert not any("rozetė veikia" in line for line in [*because, *checked])


def test_only_a_try_claims_no_result(diagnosing):
    c = _walk(diagnosing, ["Tvirtai įkištas", "Bandžiau kitą rozetę"])
    because, _ = _ticket(c)
    assert SOCKET not in because


def test_the_other_socket_that_lit_is_the_socket(diagnosing):
    c = _walk(diagnosing, ["Tvirtai įkištas", "Kitoje rozetėje užsidegė"])
    assert c.state.case.facts["other_socket_lit"] == "yes"
    assert SOCKET not in _ticket(c)[0]


@pytest.mark.parametrize(
    "words", ["Ne, aš sakiau televizorius", "Ne, sakiau.", "Nedega nė viena", "Žodžiai kažkokie"]
)
def test_the_cable_nobody_spoke_of_is_not_on_the_ticket(diagnosing, words):
    because, checked = _ticket(_walk(diagnosing, [words]))
    assert not any("laidas" in line for line in [*because, *checked])


def test_a_confirmed_reading_is_on_the_ticket(diagnosing):
    c = diagnosing("foreign_mac")
    for text in ["Gerai", "Nežinau, kažką keičiau"]:
        c.say(text)
    assert not any("routerio keitimas" in line for line in _ticket(c)[1])
    c.say("Taip")
    assert any("routerio keitimas" in line for line in _ticket(c)[1])
