"""A question the caller never heard (T53): „Taip" over a reply cut before its question answers
nothing. The words they did not hear are said once, whoever asks, and no limit is spent."""

import pytest

from tests.phases import CUSTOMERS
from tests.replay import reopened_at

FUNCTION = "Neišgirstas klausimas (T53)"
AGAIN = "dialog.unheard"
HOME = CUSTOMERS["CUST105"]
TO_CABLE = ["Gerai", "Taip, galiu.", "Nedega nė viena"]


def cut(c, lead="Klausykite."):
    """The caller spoke over the first sentence of the last reply."""
    c.session.apply_delivery([lead, c.replies[-1]], 0)
    assert c.state.dialog.asked.unheard == "cut"
    return c.replies[-1]


def _at_address(call):
    c = call(HOME["phone"])
    c.say("Laba diena, neveikia internetas")
    assert c.rule == "identify.offer"
    return c


def _at_name_confirm(call):
    c = _at_address(call)
    for text in ["Taip", "Ona"]:
        c.say(text)
    assert c.rule == "identification.name_confirm"
    return c


@pytest.mark.parametrize("start", [_at_address, _at_name_confirm])
@pytest.mark.parametrize("words", ["Taip.", "Ne.", "Gerai"])
def test_the_question_is_said_again_and_read(call, start, words):
    c = start(call)
    asked = c.state.dialog.asked.id
    question = cut(c)
    c.say(words)
    assert c.rule == AGAIN and question in c.replies[-1]
    assert c.state.dialog.asked.id == asked and c.state.dialog.asked.unheard is None
    c.say("Taip")
    assert c.rule != AGAIN and (c.state.dialog.asked is None or c.state.dialog.asked.id != asked)


def test_it_is_said_again_once(call):
    c = _at_address(call)
    cut(c)
    c.say("Taip")
    cut(c)
    c.say("Taip")
    assert c.rule == "identification.caller_name" and c.identity.customer_id == "CUST105"


def test_a_question_heard_the_turn_before_takes_an_early_yes(call):
    c = _at_address(call)
    c.say("O kam to reikia?", llm="Kad rasčiau sutartį. Ar skambinate dėl Tilžės 60?")
    cut(c)
    c.say("Taip")
    assert c.identity.customer_id == "CUST105"


def test_the_same_question_about_another_address_is_not_known():
    from agent.decide.asked import _heard_before
    from agent.graph_v2.state import AskedQuestion

    prev = AskedQuestion(id="ident_confirm", owner="identify", text="Ar dėl Tilžės g. 60?")
    now = AskedQuestion(id="ident_confirm", owner="identify")
    assert _heard_before(prev, now, "Sakykite, ar dėl Tilžės 60?")
    assert not _heard_before(prev, now, "Ar dėl Dainų g. 5?")
    assert not _heard_before(prev.model_copy(update={"unheard": "cut"}), now, "Ar dėl Tilžės 60?")


@pytest.mark.parametrize(
    "words", ["Ne, Dainų gatvė 9", "Palaukit", "O kam to reikia?", "Viso gero"]
)
def test_more_than_a_bare_answer_is_read_as_before(call, words):
    c = _at_address(call)
    cut(c)
    c.say(words)
    assert c.rule != AGAIN


# --- the end of the call ----------------------------------------------------------------------


@pytest.fixture
def leaving(diagnosing):
    c = diagnosing("no_mac_observed")
    for text in [*TO_CABLE, "Viso gero"]:
        c.say(text)
    assert c.rule == "dialog.confirm_end"
    return c


@pytest.mark.parametrize("words", ["Taip", "Ne"])
def test_the_end_is_not_confirmed_unheard(leaving, words):
    cut(leaving)
    leaving.say(words)
    assert leaving.rule == AGAIN and leaving.state.dialog.end_confirm_pending
    leaving.say("Taip")
    assert leaving.rule == "dialog.end_offer_ticket"


@pytest.mark.parametrize("words", ["Taip", "Ne"])
def test_the_ticket_offer_is_neither_taken_nor_refused_unheard(leaving, words):
    leaving.say("Taip")
    cut(leaving)
    leaving.say(words)
    assert leaving.rule == AGAIN and not leaving.state.ticket.stage
    assert not leaving.state.closing.case_closed
    leaving.say("Taip")
    assert leaving.state.ticket.stage


def test_a_goodbye_over_the_question_said_again(leaving):
    cut(leaving)
    leaving.say("Taip")
    leaving.say("Viso gero")
    assert leaving.rule == "dialog.end_offer_ticket"


def test_another_address_is_not_opened_unheard(leaving):
    leaving.say("Ne")
    leaving.say("Ne, skambinu dėl Dainų gatvės 9")
    assert leaving.state.dialog.asked.id == "reopen_confirm"
    before = leaving.identity.customer_id
    cut(leaving)
    leaving.say("Taip")
    assert leaving.rule == AGAIN and leaving.identity.customer_id == before
    leaving.say("Taip")
    assert leaving.identity.customer_id != before


def test_an_address_change_leaves_nothing_to_say_again(leaving):
    cut(leaving)
    leaving.say("Taip")
    leaving.say("Ne")
    c = reopened_at(leaving, "Ne, skambinu dėl Dainų gatvės 9")
    assert c.rule != AGAIN and not c.state.turn.unheard_answer
