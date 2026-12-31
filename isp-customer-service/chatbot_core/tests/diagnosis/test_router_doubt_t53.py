"""The line is touched only on a clear yes (T53): „nežinau, kažką keičiau" is asked about."""

import pytest
from agent.understanding.guard import fact_held

from tests.replay import model_heard, part, reopened_at

FUNCTION = "Abejonė prieš veiksmą (T53)"
PART_OF_AREA = ("solution",)

ON_THE_LINE = {"update_mac", "reset_port"}
DOUBT = "Nežinau, kažką keičiau"
ASKED = "Ar gerai supratau, kad pasikeitėte routerį?"


@pytest.mark.parametrize(
    ("words", "why"),
    [
        (DOUBT, "hedged"),
        ("Kažką keičiau", "hedged"),
        ("Nu, nežinau, kažką keičiau liuktis.", "hedged"),
        ("Kaip keičiau?", "asks"),
        ("Taip, keičiau", None),
        ("Taip", None),
        ("Keičiau, o ką?", None),
        ("Pakeičiau routerį?", None),
        ("Prieš 3 dienas keičiau, naujas routeris", None),
        ("Nežinau, bet routerį pakeičiau", None),
        ("Nežinau, routerio nekeičiau, tik kažką prijungiau", "hedged"),
        ("Routerio nekeičiau, tik televizorių prijungiau", "hedged"),
        ("Nežinau, koks routeris, kažką keičiau", "hedged"),
        ("Seno routerio neprijungiau, pajungiau naują routerį", "hedged"),
    ],
)
def test_which_words_stand(words, why):
    assert fact_held("changed_device", "yes", words, asked=True) == why


def test_a_no_is_not_guarded():
    assert fact_held("changed_device", "no", "Nežinau, nieko nekeičiau", asked=True) is None


@pytest.fixture
def asked(diagnosing):
    c = diagnosing("foreign_mac")
    c.say("Gerai")
    assert c.state.case.awaiting == "changed_device", c.rules
    return c


@pytest.fixture
def doubted(asked):
    asked.say(DOUBT)
    assert asked.replies[-1] == ASKED
    assert _untouched(asked)
    return asked


def _untouched(c):
    return not ON_THE_LINE & set(c.tools) and "changed_device" not in c.state.case.facts


@pytest.mark.parametrize("words", ["Taip, keičiau", "Prieš 3 dienas keičiau, naujas routeris"])
def test_clear_words_bind_at_once(asked, words):
    asked.say(words)
    assert set(asked.tools) >= ON_THE_LINE


def test_nothing_changed_goes_the_other_way(asked):
    asked.say("Nieko nekeičiau")
    assert asked.state.case.facts["changed_device"] == "no"
    assert not ON_THE_LINE & set(asked.tools)


def test_a_question_back_is_no_yes(asked):
    asked.say("Kaip keičiau?")
    assert _untouched(asked)
    asked.say("Taip, keičiau")
    assert set(asked.tools) >= ON_THE_LINE


def test_a_router_not_changed_is_asked_about(asked):
    asked.say("Nežinau, routerio nekeičiau, tik kažką prijungiau")
    assert asked.replies[-1] == ASKED and _untouched(asked)


@pytest.mark.parametrize("words", ["Taip", "Taip, routerį", "Taip, routerį, teisingai"])
def test_yes_to_the_check_binds(doubted, words):
    doubted.say(words)
    assert set(doubted.tools) >= ON_THE_LINE
    assert doubted.state.case.facts["changed_device"] == "yes"


@pytest.mark.parametrize(
    "words",
    [
        "Ne",
        "Palaukit",
        "O kam to reikia?",
        "Žodžiai",
        DOUBT,
        "Viso gero",
        "Taip, bet tik laidą",
        "Taip, ne routerį",
        "Routerį",
    ],
)
def test_no_other_answer_touches_the_line(doubted, words):
    doubted.say(words)
    assert not ON_THE_LINE & set(doubted.tools), doubted.rules


@pytest.mark.parametrize("words", ["Palaukit", "O kam to reikia?", "Žodžiai"])
def test_the_turn_after_still_reads_a_clear_answer(doubted, words):
    doubted.say(words)
    doubted.say("Taip, pakeičiau routerį")
    assert set(doubted.tools) >= ON_THE_LINE


def test_no_is_asked_anew_and_answered(doubted):
    doubted.say("Ne")
    assert doubted.replies[-1] != ASKED and "?" in doubted.replies[-1]
    doubted.say("Nieko nekeičiau")
    assert doubted.state.case.facts["changed_device"] == "no"


def test_the_doubt_ends_at_the_ladders_cap(doubted):
    for _ in range(8):
        doubted.say("Žodžiai kažkokie")
        if doubted.rule == "case.summary":
            break
    assert doubted.rule == "case.summary"
    assert not ON_THE_LINE & set(doubted.tools)


def test_a_goodbye_then_a_no_keeps_the_line_untouched(doubted):
    doubted.say("Viso gero")
    assert doubted.rule == "dialog.confirm_end"
    doubted.say("Taip")
    assert _untouched(doubted)


WHERE = "Routerį, tą dažutę kur su antenėle yra, keičiau"


@pytest.mark.parametrize(
    ("words", "asks"),
    [
        ("routeri, ta dėžutė, kur su antenėle yra, keičiau.", False),
        (f"{WHERE} ir prieš 3 dienas.", False),
        ("Dega lemputė, kur stovi routeris", False),
        ("Lemputė kur dega, ta žalia", False),
        ("Kur tas routeris?", True),
        ("Kas tas routeris yra?", True),
        ("Laidą kur kišti", True),
        ("Dėžutė kur stovi?", True),
        (f"{WHERE}. O kur jungti laidą", True),
        ("Nežinau, kur jis yra", True),
        # the thing is named, and then asked about
        ("Lemputė, kur dega raudonai, ką ji reiškia", True),
        ("Ką reiškia lemputė, kur dega raudonai", True),
        ("Dėžutė kur mirksi, ar ją išjungti", True),
        ("Laidas kur turi būti", True),
        ("Routeris kur turi stovėti", True),
        ("Dėžutė, kur turi dvi antenas, keičiau", False),
        ("Dėžutė, kur su antenėle, kažką keičiau", False),
    ],
)
def test_where_that_names_a_thing_is_no_question(words, asks):
    from agent.perceive.detectors import is_real_question

    assert is_real_question(words) is asks


@pytest.mark.parametrize("words", [f"Nu, nežinau, kažką keičiau. {WHERE} prieš 3 dienas."])
def test_a_doubt_with_the_router_described_is_asked_about(asked, words):
    asked.say(words)
    assert asked.replies[-1] == ASKED and _untouched(asked)
    asked.say("Taip")
    assert set(asked.tools) >= ON_THE_LINE


THE_BOX = "prieš tą dažutę su antenelėm"


def test_after_a_doubt_the_models_word_alone_does_not_bind(asked, monkeypatch):
    """The question between them got its answer; the garbled words say no „keičiau"."""
    monkeypatch.setenv("CLASSIFIER", "on")
    with model_heard(
        {THE_BOX: [part("answer", "įrenginio keitimas", "changed_device=yes", THE_BOX)]}
    ):
        asked.say("Kas tas routeris yra? Nu, nežinau, kažką keičiau.")
        assert _untouched(asked)
        asked.say(THE_BOX)
        assert _untouched(asked)
        assert asked.replies[-1] == ASKED
        asked.say("Taip")
    assert set(asked.tools) >= ON_THE_LINE


def test_an_address_change_drops_the_doubt(doubted):
    c = reopened_at(doubted, "Ne, skambinu dėl Dainų gatvės 9")
    assert not c.state.case.hedged and c.state.case.confirming is None
    assert not ON_THE_LINE & set(c.tools)
