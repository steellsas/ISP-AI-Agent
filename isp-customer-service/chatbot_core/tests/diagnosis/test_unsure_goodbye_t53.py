"""A goodbye only the model hears (T53): a greeting is none, and in the middle of a fix our
question is said once more before „Ar tikrai norite baigti?"."""

import pytest
from agent.contract.locale import phrase

from tests.replay import model_heard, part, reopened_at

FUNCTION = "Neaiškus atsisveikinimas (T53)"
PART_OF_AREA = ("solution",)

BYE = "Likiu šau."
CLEAR = "Viso gero"
THANKS = "Labai ačiū, likiu šau"
LOST = phrase("identification.asr_lost", question="").strip()
GREETINGS = ["Labadienas.", "Labas vakaras.", "Labas."]


def _bye(words):
    return [part("goodbye", "atsisveikinimas", "iki", words)]


@pytest.fixture
def at_cable(diagnosing, monkeypatch):
    monkeypatch.setenv("CLASSIFIER", "on")
    with model_heard({w: _bye(w) for w in [BYE, THANKS, *GREETINGS]}):
        c = diagnosing("no_mac_observed")
        for text in ["Gerai", "Taip, galiu.", "Nedega nė viena"]:
            c.say(text)
        assert c.rule == "case.check_power"
        yield c


@pytest.fixture
def unsure(at_cable):
    before = dict(at_cable.state.case.clarify or {})
    at_cable.say(BYE)
    assert at_cable.rule == "dialog.not_heard" and at_cable.replies[-1].startswith(LOST)
    assert dict(at_cable.state.case.clarify or {}) == before  # no rung of the ladder is spent
    return at_cable


@pytest.mark.parametrize("words", GREETINGS)
def test_a_greeting_in_a_fix_is_no_goodbye(at_cable, words):
    at_cable.say(words)
    assert at_cable.rule not in ("dialog.confirm_end", "dialog.not_heard")


def test_thanks_are_no_greeting(at_cable):
    from agent.perceive.detectors import is_greeting

    assert not is_greeting(THANKS) and is_greeting("Laba diena") and is_greeting("Labadienas")
    at_cable.say(THANKS)
    assert at_cable.rule == "dialog.not_heard"
    at_cable.say(THANKS)
    assert at_cable.rule == "dialog.confirm_end"


@pytest.mark.parametrize("words", ["Labadien, viso gero", "Labas, iki", "Ne, ačiū, viso gero"])
def test_a_goodbye_in_words_is_asked_about_at_once(at_cable, words):
    at_cable.say(words)
    assert at_cable.rule == "dialog.confirm_end"


def test_the_question_said_again_reads_its_answer(unsure):
    unsure.say("Tvirtai įkištas")
    assert unsure.state.case.facts["power_cable"] == "plugged"


def test_a_plain_no_to_the_question_said_again(unsure):
    unsure.say("Ne")
    assert unsure.state.case.facts["power_cable"] == "unplugged"


def test_the_second_in_a_row_asks_whether_to_end(unsure):
    unsure.say(BYE)
    assert unsure.rule == "dialog.confirm_end"
    unsure.say("Ne")
    assert not unsure.state.closing.case_closed


def test_a_clear_goodbye_after_it(unsure):
    unsure.say(CLEAR)
    assert unsure.rule == "dialog.confirm_end"


def test_another_turn_between_starts_afresh(unsure):
    unsure.say("O kas tas routeris?")
    unsure.say(BYE)
    assert unsure.rule == "dialog.not_heard"


def test_it_works_and_a_goodbye_is_the_result_first(diagnosing):
    c = diagnosing("router_hung")
    c.say("Gerai")
    c.say("Veikia, ačiū, viso gero")
    assert c.rule != "dialog.not_heard"


def test_after_an_address_change_it_is_the_first_again(unsure):
    c = reopened_at(unsure, "Ne, skambinu dėl Dainų gatvės 9")
    assert c.rule not in ("dialog.not_heard", "dialog.confirm_end")
