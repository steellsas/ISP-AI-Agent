"""A FAQ answer is for a question about the topic, not for a word that was only said, such as
what the caller calls themselves („Nežinau, aš nesu technikė")."""

import pytest

from tests.diagnosis.test_technician_choice import _offered, _turn, dead_router  # noqa: F401

FUNCTION = "FAQ raktažodžiai"
PART_OF_AREA = ("solution",)


def _topics(said):
    from agent.faq import match

    return [e["topic"] for e in match(said)]


@pytest.mark.parametrize(
    "said",
    [
        "Nežinau, aš nesu technikė",
        "Nesu technikas",
        "Aš ne technikas",
        "As ne technikas",
        "Nesu joks technikas",
        "Aš joks technikas",
        "Aš technikas nesu",
        "Aš nesu meistras",
        "Nesu aš meistrė, nežinau",
        "Aš ne technikė",
        "Aš tai ne technikas",
        "Aš gi ne meistras",
        "Aš juk ne technikas",
        "Aš pats ne technikas",
        "Nesu koks nors technikas",
        "Aš nesu kompiuterių meistras",
        "Technikas aš nesu",
        "Aš meistras tai nesu",
        "Aš esu technikas",
        "Buitinė technika veikia",
        "Sumaišiau laidus",
        "Paskolinau routerį kaimynui",
        "Neturiu jokio sumanymo",
    ],
)
def test_a_mention_is_not_a_question(said):
    assert _topics(said) == []


@pytest.mark.parametrize(
    ("said", "topic"),
    [
        ("Ar atvažiuos technikas?", "technician"),
        ("Kada ateis technikas", "technician"),
        ("Atsiųskit techniką", "technician"),
        ("Aš nesu namie, kada atvažiuos meistras?", "technician"),
        ("Nesu technikė, ar atvažiuos meistras?", "technician"),
        ("Kodėl neatvažiuoja?", "technician"),
        ("Ar atvažiuos meistras, esu namie", "technician"),
        ("Kai namie esu meistras gali ateiti", "technician"),
        ("Ar aš nesu vizito sąraše?", "technician"),
        ("Kada atvyks technikė?", "technician"),
        ("Ar skambinsit technikams?", "technician"),
        ("Kiek sukainuos?", "price"),
        ("Ar nieko nekainuos?", "price"),
        ("Ar reikės užmokėti?", "price"),
        ("Ar galiu nemokėti?", "price"),
        ("Ar aš neskolingas?", "debt_amount"),
        ("Kiek užsiskolinau?", "debt_amount"),
        ("Ar neilgai?", "duration"),
        ("Kiek aš esu skolingas?", "debt_amount"),
        ("Kokia suma?", "debt_amount"),
        ("Koks įsiskolinimas?", "debt_amount"),
        ("Aš nesumokėjau?", "price"),
        ("Kiek pakainuos?", "price"),
        ("Ar reikės primokėti?", "price"),
        ("Ar ilgai užtruks?", "duration"),
        ("Kada dirbate, koks darbo laikas?", "working_hours"),
    ],
)
def test_a_question_about_the_topic_is_matched(said, topic):
    assert topic in _topics(said)


def test_the_self_description_is_no_side_topic_and_the_next_question_is(make_state, make_runtime):
    from agent.perceive.side_topic import classify_side_topic

    state, rt = make_state("+37060020112"), make_runtime()
    state.identity.customer_id = "CUST112"

    def heard(text):
        state.turn.understanding = {"type": "deviation", "facts": {}}
        return classify_side_topic(state, rt, text)

    assert heard("Nežinau, aš nesu technikė") is False
    assert state.dialog.side_topic_streak == 0
    assert heard("O ar atvažiuos technikas?") is True
    assert state.dialog.side_topic_streak == 1


@pytest.mark.parametrize(
    ("said", "choice"),
    [
        ("Aš ne technikas", None),
        ("Nesu joks technikas", None),
        ("Aš meistras nesu", None),
        ("Gerai, pabandom, nors aš ne technikas", "try"),
        ("Buitinė technika veikia", None),
        ("Noriu techniko", "technician"),
        ("Geriau techniką", "technician"),
        ("Tegul ateina technikė", "technician"),
        ("Kai namie esu meistras gali ateiti", "technician"),
        ("Aš tai ne technikas", None),
        ("Aš nesu kompiuterių meistras", None),
        ("Technikas aš nesu", None),
        ("Aš ne technikė", None),
        ("Aš ne technikas, registruokite meistrą", "technician"),
    ],
)
def test_the_choice_skips_what_the_caller_calls_themselves(said, choice):
    from agent.decide.rules.case_rule import technician_choice

    assert technician_choice(said) == choice


def test_not_being_a_technician_is_asked_again_and_the_fix_goes_on(dead_router):  # noqa: F811
    state, rt, _ = dead_router
    _offered(state, rt)

    assert _turn(state, rt, "Aš ne technikas").rule == "case.technician_offer"
    assert state.case.technician_offer == "clarify"

    after = _turn(state, rt, "Pabandome kartu")
    assert state.case.technician_offer == "answered"
    assert after is None or after.rule != "case.technician_offer"
    assert state.ticket.stage is None
