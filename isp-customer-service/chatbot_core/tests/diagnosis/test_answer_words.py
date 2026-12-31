"""What an answer in the fix means: „galėčiau", „neturiu to telefono", „mygtukų nematau", „niekas
nedega" — each with the neighbouring words that must not be read the same way."""

import pytest
from agent.decide.rules import case_rule
from agent.perceive import detectors

FUNCTION = "Atsakymų žodžiai sprendime"
PART_OF_AREA = ("solution",)

ANDROID_AT_OPEN = ["Tik telefone", "Kitur veikia", "Samsung"]
OPEN = "Nubraukite pirštu nuo ekrano viršaus žemyn. Ar matote mygtukus?"
OPEN_PLAIN = "Atidarykite telefono nustatymus. Ar matote „Wi-Fi“?"
WHEN_PHONE = "Supratau. Kada turėsite tą telefoną — šiandien ar vėliau?"
WHEN_ROUTER = "Kada galėsite prieiti prie routerio"


def _case(c):
    return c.session._state.case


@pytest.fixture
def at_open(diagnosing):
    c = diagnosing("healthy_to_router")
    for text in ANDROID_AT_OPEN:
        c.say(text)
    assert c.rule == "case.wifi_open"
    return c


@pytest.fixture
def at_reach(diagnosing):
    c = diagnosing("no_mac_observed")
    c.say("Gerai")
    assert c.rule == "case.reach"
    return c


# --- „galėčiau" is a yes ------------------------------------------------------------------------


@pytest.mark.parametrize("said", ["Galėčiau", "Galėčiau prieiti", "Galeciau.", "Taip, galėčiau"])
def test_i_could_is_a_yes(at_reach, said):
    assert detectors.detect_reach(said) == "yes"
    at_reach.say(said)
    assert at_reach.rule == "case.check_lights"


@pytest.mark.parametrize(
    "said",
    [
        "Negalėčiau",
        "Galėčiau vėliau",
        "Galėčiau rytoj",
        "Ar galėčiau paklausti?",
        "Galėčiau, bet nesu namie",
        "Nesu prie routerio",
    ],
)
def test_words_near_i_could_are_no_yes(at_reach, said):
    assert detectors.detect_reach(said) != "yes"
    at_reach.say(said)
    assert at_reach.rule != "case.check_lights"
    assert _case(at_reach).facts.get("reachable") != "yes"


# --- „neturiu to telefono" is about the phone ---------------------------------------------------


@pytest.mark.parametrize(
    "said",
    [
        "Neturiu to telefono",
        "Neturiu to telefono dabar prie savęs",
        "Telefono dabar neturiu",
        "Tas telefonas ne prie manęs",
    ],
)
def test_the_phone_is_not_here_asks_when_it_will_be(at_open, said):
    assert at_open.say(said) == WHEN_PHONE


@pytest.mark.parametrize(
    "said",
    [
        "Neturiu telefono numerio",
        "Neturiu kito telefono",
        "Telefone neturiu tokio meniu",
        "Telefono nustatymų neturiu",
        "Neturiu laiko",
        "Neturiu supratimo",
        "Neturiu kompiuterio",
    ],
)
def test_words_near_it_are_not_about_this_phone(said):
    assert not detectors.device_not_here(said, "phone")


def test_not_at_home_still_asks_about_the_router(at_open):
    assert WHEN_ROUTER in at_open.say("Nesu namie")


def test_at_the_system_question_too(diagnosing):
    c = diagnosing("healthy_to_router")
    for text in ANDROID_AT_OPEN[:2]:
        c.say(text)
    assert c.rule == "case.phone_os"
    assert c.say("Neturiu to telefono dabar") == WHEN_PHONE


def test_the_time_is_agreed_after_it(at_open):
    at_open.say("Neturiu to telefono")
    at_open.say("Vakare turėsiu")
    assert at_open.rule == "case.homework"
    assert _case(at_open).facts["_available_when"] == "vakare"


def test_having_it_after_all_goes_on(at_open):
    at_open.say("Neturiu to telefono")
    assert at_open.say("A, jau turiu").endswith(OPEN)
    assert at_open.rule == "case.wifi_open"
    assert "_device_away" not in _case(at_open).facts


def test_an_unclear_time_climbs_the_ladder_about_the_device(at_open):
    at_open.say("Neturiu to telefono")
    assert at_open.say("Nu tai va žinokit") == "Tą įrenginį turėsite šiandien ar kitą dieną?"
    at_open.say("Šiandien")
    assert at_open.rule == "case.homework"


def test_a_question_and_a_goodbye_after_it(at_open):
    at_open.say("Neturiu to telefono")
    at_open.say("Viso gero")
    assert at_open.rule != "case.wifi_open"
    assert _case(at_open).facts.get("reachable") == "no"


# --- „mygtukų nematau" is a no to „ar matote mygtukus?" -----------------------------------------


@pytest.mark.parametrize("said", ["Mygtukų nematau", "Nematau", "Neatsidarė", "Nieko nerodo"])
def test_not_seeing_it_is_said_another_way(at_open, monkeypatch, said):
    monkeypatch.setattr(case_rule, "_model_reports_done", lambda state: True)
    assert at_open.say(said) == OPEN_PLAIN
    assert _case(at_open).confirming is None and "wifi_open" not in _case(at_open).worked


def test_the_first_words_come_back_after_the_other_ones(at_open):
    assert [at_open.say("Mygtukų nematau") for _ in range(2)] == [OPEN_PLAIN, OPEN]


@pytest.mark.parametrize("said", ["Nematau, kad veiktų", "Nematau problemos", "Jau matau"])
def test_words_near_it_do_not_deny_the_step(at_open, said):
    at_open.session._state.dialog.last_heard = said
    state = at_open.session._state
    assert not case_rule._does_not_see_it(state, case_rule._current(state))


# --- „niekas nedega" answers the lights ---------------------------------------------------------


def _at_lights(c):
    c.say("Taip, galiu")
    assert c.rule == "case.check_lights"


def test_nothing_is_lit_is_the_answer_even_when_the_analyst_sees_a_dead_end(at_reach):
    _at_lights(at_reach)

    def stuck(state, rt):
        state.case.dead_end_step = state.case.step

    at_reach.session._write_between_turns(stuck)
    at_reach.say("Niekas nedega")
    assert _case(at_reach).facts.get("lights") == "off"
    assert at_reach.rule == "case.check_power" and _case(at_reach).clarify is None


@pytest.mark.parametrize("said", ["Niekas neveikia", "Niekas nepasikeitė", "Nieko nematau"])
def test_words_near_it_are_not_about_the_lights(at_reach, said):
    _at_lights(at_reach)
    at_reach.say(said)
    assert "lights" not in _case(at_reach).facts


@pytest.mark.parametrize(
    ("said", "label"),
    [
        ("Tik 1 lemputė dega", "yes"),
        ("1 lemputė dega", "yes"),
        ("Nei 1 karto nebandžiau", None),
        ("Nei 10 minučių nepraėjo", None),
        ("Gyvenu 1 aukšte", None),
    ],
)
def test_a_number_beside_the_lights_is_not_none_lit(said, label):
    assert detectors.detect_lights(said) == label


@pytest.mark.parametrize(
    ("said", "facts"),
    [
        ("Nei 1 lemputė", {"lights": "off"}),
        ("Tik 1 lemputė dega", {"lights": "on"}),
        ("Nei 1 karto nebandžiau", {}),
    ],
)
def test_the_digit_form_said_out_of_turn(said, facts):
    from agent.evidence import extract_client_facts

    assert {k: v for k, v in extract_client_facts(said).items() if k == "lights"} == facts


@pytest.mark.parametrize(
    "said",
    [
        "Neužsidegė",
        "Niekas neužsidegė",
        "Niekas nebedega",
        "Niekas nebešviečia",
        # The recogniser's own spelling of „irgi nedega, nei viena lemputė" (Lukas, 2026-12-30).
        "Ai, paukėčiau irgi nedagą, nei 1 lemputė.",
        "Nei 1 lemputė",
        "Nė 1.",
        "Nei 1 nešviečia",
    ],
)
def test_not_lit_any_more_is_unlit(at_reach, said):
    assert detectors.detect_lights(said) == "no"
    _at_lights(at_reach)
    for text in ["Nedega nė viena", "Tvirtai įkištas"]:
        at_reach.say(text)
    assert _case(at_reach).awaiting == "other_socket_lit"
    at_reach.say(said)
    assert _case(at_reach).facts.get("other_socket_lit") == "no"


@pytest.mark.parametrize(
    ("said", "system"),
    [("Neturiu Samsung telefono, turiu iPhone", "iphone"), ("Ne Samsung, o iPhone", "iphone")],
)
def test_the_system_that_is_denied_is_not_theirs(diagnosing, said, system):
    assert not detectors.device_not_here(said, "phone")
    c = diagnosing("healthy_to_router")
    for text in ["Tik telefone", "Kitur veikia", said]:
        c.say(text)
    assert _case(c).facts.get("device_os") == system


def test_on_the_way_to_the_router_is_waited_for(at_reach):
    assert at_reach.say("Dar nesu prie routerio, tuoj prieisiu") == "Gerai, palauksiu."
    assert "reachable" not in (_case(at_reach).said or [])


def test_not_at_the_router_is_asked_about(at_reach):
    at_reach.say("Nesu prie routerio")
    assert at_reach.rule == "case.clarify"


# --- „neturiu" says nothing about the other devices unless they were asked about -----------------


def _dead_router(diagnosing):
    c = diagnosing("no_mac_observed")
    for text in ("Gerai", "Taip, galiu", "Nedega nė viena", "Maitinimo laidas įkištas tvirtai."):
        c.say(text)
    c.say("Ne, ir kitoje rozetėje nedega.")
    assert _case(c).awaiting == "has_computer", c.rules
    return c


@pytest.mark.parametrize("said", ["Ne, neturiu.", "Neturiu kompiuterio."])
def test_no_computer_is_not_the_only_device(diagnosing, said):
    c = _dead_router(diagnosing)
    c.say(said)
    assert "fail_scope" not in _case(c).facts
    assert _case(c).awaiting != "has_computer"
    for text in ("Taip", "Taip", "Bet kada"):
        c.say(text)
    assert c.state.ticket.ticket_id, c.rules
    from agent.tools import get_db

    with get_db().cursor() as cur:
        cur.execute("SELECT details FROM tickets WHERE ticket_id = ?", (c.state.ticket.ticket_id,))
        text = dict(cur.fetchone())["details"]
    assert "lemputės" in text and "vienintelis" not in text


@pytest.mark.parametrize("said", ["Turiu tik vieną, kitų įrenginių neturiu", "Tai vienintelis"])
def test_the_only_device_said_out_of_turn_still_counts(diagnosing, said):
    c = _dead_router(diagnosing)
    c.say(said)
    assert _case(c).facts.get("fail_scope") == "single"


@pytest.mark.parametrize("said", ["Neturiu", "Ne, neturiu.", "Kito neturiu", "Tik vienas"])
def test_asked_about_the_others_neturiu_means_the_only_one(diagnosing, said):
    assert detectors.detect_others(said) == "single"
    c = diagnosing("healthy_to_router")
    c.say("Telefone neveikia")
    assert _case(c).awaiting == "fail_scope", c.rules
    c.say(said)
    assert _case(c).facts["fail_scope"] == "single"
