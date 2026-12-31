"""„Veikia" that is not quite so: slow goes to a colleague at once, „kartais" and „tik…" get one
question; „išspręsta" only when the answer says the internet works."""

import pytest

from tests.diagnosis.test_one_way_guard import at_check, at_wifi  # noqa: F401
from tests.diagnosis.test_unclear_result import _ticket

FUNCTION = "Veikia ne visai"
PART_OF_AREA = ("solution",)

SOMETIMES = "Internetas dabar veikia visą laiką ar kartais dingsta?"
SOME = "Ar kiti puslapiai irgi atsidaro?"
SLOW_TOLD = (
    "Supratau — internetas veikia, bet lėtai. Užregistruosiu, kad kolega peržiūrėtų ir jums "
    "paskambintų."
)
PARTLY_TOLD = (
    "Supratau — internetas veikia ne visada. Užregistruosiu, kad kolega peržiūrėtų ir jums "
    "paskambintų."
)


def _s(c):
    return c.session._state


@pytest.mark.parametrize("said", ["Veikia, bet lėtai", "Taip, veikia, bet labai lėtai"])
def test_slow_goes_to_a_colleague(at_check, said):  # noqa: F811
    assert SLOW_TOLD in at_check.say(said)
    at_check.say("Gerai")
    assert at_check.state.ticket.reason == "neaiskus_rezultatas"
    assert _ticket(at_check)[0] == "call_unfinished"


@pytest.mark.parametrize(
    ("first", "question", "answer"),
    [
        ("Kartais veikia", SOMETIMES, "Visą laiką"),
        ("Kartais veikia", SOMETIMES, "Nebedingsta"),
        ("Veikia tik Google", SOME, "Taip, atsidaro"),
        ("Veikia tik Google", SOME, "Kiti irgi"),
    ],
)
def test_the_question_that_solves(at_check, first, question, answer):  # noqa: F811
    assert at_check.say(first) == question
    assert _s(at_check).closing.closed_reason is None
    at_check.say(answer)
    assert at_check.rule == "case.resolved"


@pytest.mark.parametrize(
    ("first", "answer", "written"),
    [
        ("Kartais veikia", "Dingsta", None),
        ("Kartais veikia", "Taip", "veikia tik kartais"),
        ("Kartais veikia", "Ne", "veikia tik kartais"),
        ("Kartais veikia", "Nu tai va žinokit", "veikia tik kartais"),
        ("Veikia tik Google", "Ne, neatsidaro", "veikia tik dalis puslapių"),
        ("Veikia tik Google", "Nežinau", "veikia tik dalis puslapių"),
    ],
)
def test_any_other_answer_goes_to_a_colleague(at_check, first, answer, written):  # noqa: F811
    at_check.say(first)
    assert PARTLY_TOLD in at_check.say(answer)
    at_check.say("Gerai")
    kind, text = _ticket(at_check)
    assert kind == "call_unfinished" and (written is None or written in text)


@pytest.mark.parametrize("said", ["Palaukit, žiūriu", "O kam to reikia?"])
def test_the_question_stays_open(at_check, said):  # noqa: F811
    at_check.say("Kartais veikia")
    at_check.say(said)
    assert _s(at_check).ticket.stage is None and _s(at_check).closing.closed_reason is None
    at_check.say("Visą laiką")
    assert at_check.rule == "case.resolved"


def test_a_goodbye_is_confirmed(at_check):  # noqa: F811
    at_check.say("Kartais veikia")
    at_check.say("Viso gero")
    assert at_check.rule == "dialog.confirm_end"


def test_a_hang_up_is_unfinished(at_check):  # noqa: F811
    at_check.say("Kartais veikia")
    at_check.session.end_session("hangup")
    assert at_check.state.ticket.reason == "nebaigtas"


def test_a_reopened_call_starts_clean(at_check):  # noqa: F811
    from agent.closing import reopen_call

    at_check.say("Kartais veikia")
    at_check.say("Dingsta")
    reopen_call(_s(at_check), at_check.session._runtime, "still_down")
    assert "_result_how" not in _s(at_check).case.facts


def test_only_now_it_works_is_solved(at_check):  # noqa: F811
    at_check.say("Tik dabar pradėjo veikti")
    assert at_check.rule == "case.resolved"


@pytest.mark.parametrize(
    "said",
    [
        "Buvo lėtas dabar veikia gerai",
        "Anksčiau buvo lėtas internetas dabar jau veikia gerai",
        "Vakar stringa šiandien internetas veikia",
    ],
)
def test_what_was_before_limits_nothing_without_a_comma(at_check, said):  # noqa: F811
    at_check.say(said)
    assert at_check.rule == "case.resolved"


@pytest.mark.parametrize("said", ["Buvo gerai dabar veikia lėtai", "Veikia dabar labai lėtai"])
def test_what_is_slow_now_is_slow(at_check, said):  # noqa: F811
    assert SLOW_TOLD in at_check.say(said)


@pytest.mark.parametrize("said", ["Dar nepradėjau", "Dar nepradėjau perkrauti"])
def test_not_begun_is_no_result(at_check, said):  # noqa: F811
    at_check.say(said)
    assert "restored" not in _s(at_check).case.facts and _s(at_check).case.awaiting == "restored"


def test_it_did_not_begin_to_work(at_check):  # noqa: F811
    at_check.say("Nepradėjo veikti")
    assert _s(at_check).case.facts["restored"] == "no"


@pytest.mark.parametrize("answer", ["Nenutrūksta", "Veikia gerai", "Netrūkinėja"])
def test_all_the_time_in_other_words(at_check, answer):  # noqa: F811
    at_check.say("Kartais veikia")
    at_check.say(answer)
    assert at_check.rule == "case.resolved"


@pytest.mark.parametrize(("answer", "solved"), [("Taip", True), ("Ne", False)])
def test_a_bare_answer_about_the_other_pages(at_check, answer, solved):  # noqa: F811
    at_check.say("Veikia tik Google")
    at_check.say(answer)
    assert (at_check.rule == "case.resolved") is solved


# --- the temporary internet: a technician comes whatever the check says ---------------------------


@pytest.fixture
def at_bridge(diagnosing):
    c = diagnosing("no_mac_observed")
    for text in ["Gerai", "Taip, galiu.", "Nedega nė viena", "Įkištas, tvirtai", "Ne, neužsidegė"]:
        c.say(text)
    for text in ["Taip, turiu kompiuterį", "Taip, sutinku", "Prijungiau"]:
        c.say(text)
    assert c.rule == "case.verify" and "bind" in _s(c).case.did
    return c


@pytest.mark.parametrize(
    ("said", "written"),
    [
        (["Veikia, bet lėtai"], "veikia, bet lėtai"),
        (["Kartais veikia", "Kartais dingsta"], "veikia tik kartais"),
    ],
)
def test_a_dead_router_still_gets_a_technician(at_bridge, said, written):
    for text in said:
        at_bridge.say(text)
    assert at_bridge.rule == "case.summary"
    for text in ["Gerai", "Taip, tinka", "Bet kada"]:
        at_bridge.say(text)
    assert _s(at_bridge).ticket.ticket_type != "call_unfinished"
    kind, text = _ticket(at_bridge)
    assert kind != "call_unfinished" and written in text
