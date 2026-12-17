"""#125 (T34, contract 2.1 VALUE): a part of the day as speech recognition writes it is a time,
and past the retry the ticket keeps what the caller said, not „bet kada"."""

import pytest

FUNCTION = "Kontaktų dialogas (T34)"


@pytest.mark.parametrize(
    ("said", "hours"),
    [
        ("Vokarė.", "vakare"),
        ("Vakarė, apsakė.", "vakare"),
        ("Vakariam…", "vakare"),
        ("Vakar.", "vakare"),
    ],
    ids=str,
)
def test_live_0001_an_asr_evening_is_a_time(at_contacts, said, hours):
    c = at_contacts()
    c.say("Taip")
    reply = c.say(said)
    assert c.rule == "ticket.register" and c.state.ticket.ticket_id
    assert c.state.ticket.contact_hours == hours and "vakare" in reply


def test_past_the_retry_the_ticket_keeps_the_callers_words(at_contacts):
    c = at_contacts()
    c.say("Taip")
    c.say("Nežinau dar")
    assert c.rule == "ticket.retry_hours"
    reply = c.say("Kai grįšiu iš darbo")
    assert c.rule == "ticket.register" and c.state.ticket.ticket_id
    assert c.state.ticket.contact_hours == "Kai grįšiu iš darbo"
    assert "jūsų nurodytu laiku" in reply and "bet kada" not in reply


def test_a_bare_yes_past_the_retry_is_still_any_time(at_contacts):
    c = at_contacts()
    c.say("Taip")
    c.say("Nežinau dar")
    reply = c.say("Taip")
    assert c.state.ticket.contact_hours == "bet kada" and "bet kada" in reply


@pytest.mark.parametrize(
    ("said", "rule", "hours"),
    [
        ("Ne, vakare", "ticket.register", "Ne, vakare"),
        ("Rytoj", "ticket.register", "Rytoj"),
        ("Rytą", "ticket.register", "ryte"),
        ("Vakarais", "ticket.register", "Vakarais"),
        # „Vakar" in a sentence is yesterday, not a time to call.
        ("Vakar skambinot, niekas neatsiliepė", "ticket.retry_hours", None),
        ("Neregistruokit", None, None),
    ],
    ids=str,
)
def test_the_hours_answer_kinds(at_contacts, said, rule, hours):
    c = at_contacts()
    c.say("Taip")
    c.say(said)
    if rule:
        assert c.rule == rule
    assert c.state.ticket.contact_hours == hours


def test_a_question_with_an_evening_is_answered_first(at_contacts):
    c = at_contacts()
    c.say("Taip")
    c.say("Vokarė, o kada atvažiuos meistras?")
    assert c.state.ticket.contact_hours in (None, "vakare")
    assert "bet kada" != c.state.ticket.contact_hours


def test_the_hours_reader_maps_only_garbled_parts_of_the_day():
    from agent.understanding.rules.ticket import hours_words

    assert hours_words("Vokarė.") == "vakare"
    assert hours_words("Vakar.") == "vakare"
    assert hours_words("Vakar skambinot") == ""
    assert hours_words("Po pietų") == "Po pietų"
    assert hours_words("Popiet") == "po pietų"
    assert hours_words("Nuo 5 iki 6 vokarė") == "nuo 17 iki 18 val."


@pytest.mark.parametrize("said", ["Nežinau", "Lemputės dega"], ids=str)
def test_past_the_retry_words_without_a_time_are_any_time(at_contacts, said):
    c = at_contacts()
    c.say("Taip")
    c.say("Nežinau dar")
    reply = c.say(said)
    assert c.state.ticket.contact_hours == "bet kada"
    assert "jūsų nurodytu laiku" not in reply
