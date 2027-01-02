"""The caller's „veikia" stayed unclear after every clarification: the caller and the ticket hear
that, not „it does not work for you"; a colleague calls back. The other unfinished paths keep
their own words."""

import sqlite3

import pytest

FUNCTION = "Neaiškus rezultatas – sava priežastis"
PART_OF_AREA = ("solution",)

NOT_CLEAR = "Nepavyko išsiaiškinti, ar internetas jums dabar veikia. Perduosiu kolegai"
SLOW = "Supratau — internetas veikia, bet lėtai. Užregistruosiu, kad kolega peržiūrėtų"


def _ticket(c):
    from agent.db_path import database_path

    conn = sqlite3.connect(database_path())
    try:
        return conn.execute(
            "SELECT ticket_type, summary || ' ' || coalesce(details, '') FROM tickets"
            " WHERE ticket_id = ?",
            (c.state.ticket.ticket_id,),
        ).fetchone()
    finally:
        conn.close()


@pytest.fixture
def held_out(diagnosing):
    """`held_out(said)`: the same unclear answer to the check until the engine gives up."""

    def go(said):
        c = diagnosing("healthy_to_router")
        for text in ["Tik telefone", "Kitur veikia", "Samsung", "Taip", "Išjungtas", "Įjungiau"]:
            c.say(text)
        for _ in range(10):
            c.say(said)
            if c.state.case.facts.get("_escalate_why"):
                return c
        raise AssertionError(c.rules)

    return go


@pytest.mark.parametrize(
    ("said", "intro", "told_us"),
    [
        ("Lyg ir veikia", NOT_CLEAR, "Lyg ir veikia"),
        ("Taip, veikia, bet lėtai", SLOW, "veikia, bet lėtai"),
    ],
)
def test_the_reason_the_caller_and_the_ticket_hear(held_out, said, intro, told_us):
    c = held_out(said)
    told = c.replies[-1]
    for text in ["Gerai", "Taip", "Po pietų"]:
        if c.state.ticket.ticket_id:
            break
        c.say(text)
        told += " " + c.replies[-1]
    assert c.state.ticket.reason == "neaiskus_rezultatas"
    assert told.count(intro) == 1
    assert "jums neveikia" not in told and "meistr" not in told.lower()
    kind, text = _ticket(c)
    assert kind == "call_unfinished"
    assert "nepavyko išsiaiškinti, ar internetas klientui veikia normaliai" in text
    assert f"ar internetas veikia: „{told_us}“" in text
    assert "nepadėjo" not in text
    assert "srautas iki routerio vaikšto" not in text and "pokalbis nebaigtas" not in text


def test_the_speaker_is_told_the_same(held_out):
    from agent.ticket_types import is_review, review_goal

    c = held_out("Lyg ir veikia")
    assert is_review(c.state)
    goal = review_goal(c.state)
    assert NOT_CLEAR in goal and "do NOT say it does not work" in goal


def test_a_hang_up_after_the_conclusion_keeps_the_reason(held_out):
    c = held_out("Lyg ir veikia")
    assert not c.state.ticket.ticket_id
    c.session.end_session("hangup")
    assert c.state.ticket.reason == "neaiskus_rezultatas"
    assert _ticket(c)[0] == "call_unfinished"


def test_a_working_line_the_caller_says_is_down_keeps_its_words(diagnosing):
    c = diagnosing("healthy_to_router")
    for text in ["Gerai", "Visuose įrenginiuose", "Taip, perkroviau", "Taip", "Po pietų"]:
        c.say(text)
    assert c.state.ticket.reason == "linija_veikia"
    text = _ticket(c)[1]
    assert "linija rodo, kad veikia" in text and "ar internetas veikia: „" not in text
