"""What the readers of T46 take and what they must leave alone: a taken-back light, a denial the
speech recognition lost, how well the internet works, the Wi-Fi switch, a changed value."""

import pytest
from agent.perceive.detectors import (
    correction,
    detect_lights,
    detect_restored,
    detect_switched,
    opens_with_correction,
)
from agent.understanding import guard

FUNCTION = "Nesutapimai ir įrodymas – skaitytuvai"


def _value(outcome):
    return getattr(outcome, "value", outcome) and str(getattr(outcome, "value", outcome)).lower()


@pytest.mark.parametrize(
    ("said", "read"),
    [
        ("Nedega. Ai ne, dega viena", "yes"),
        ("Dega. Ai ne, čia televizorius", None),
        ("Net net dega", None),
        ("Net net dega, neįvena", None),
        ("Net dega", "yes"),
        ("Dega net dvi", "yes"),
        ("Dega, bet interneto nėra", "yes"),
        ("Jokios net dega", "no"),
        ("Dega visos, nė viena nemirksi", "yes"),
        ("Nedega nė viena", "no"),
        ("Nė viena", "no"),
        ("Ne, dega", "yes"),
        ("Ne, nedega", "no"),
        ("Ne dega", "no"),
    ],
)
def test_lights(said, read):
    assert _value(detect_lights(said)) == read


@pytest.mark.parametrize(
    ("said", "read"),
    [
        ("Įjungtas", "yes"),
        ("Išjungtas", "no"),
        ("Wi-Fi neprisijungta", None),
        ("Įjungtas, bet neprisijungta", "yes"),
    ],
)
def test_the_wifi_switch(said, read):
    assert detect_switched(said) == read


@pytest.mark.parametrize(
    ("said", "how"),
    [
        ("Veikia, bet lėtai", guard.SLOW),
        ("Labai lėtai", guard.SLOW),
        ("Kartais veikia", guard.SOMETIMES),
        ("Veikia tik Google", guard.SOME),
        ("Atsidaro tik vienas puslapis", guard.SOME),
        ("Tik dabar pradėjo veikti", None),
        ("Veikia, tik ačiū", None),
        ("Lėtai einu prie routerio", None),
        ("Telefonas lėtas", None),
        ("Televizorius stringa", None),
        ("Nebe lėtai, veikia gerai", None),
        ("Anksčiau buvo lėtai, dabar veikia gerai", None),
        ("Lėtai. Ai ne, gerai veikia", None),
        ("Neveikia", None),
    ],
)
def test_how_the_internet_works(said, how):
    assert guard.how_it_works(said, asked=True) == how


def test_the_device_we_fix_limits_nothing():
    assert guard.limited("Veikia tik telefone", fixing=("telefon",)) is None
    assert guard.limited("Veikia tik telefone") is not None


@pytest.mark.parametrize(
    ("said", "read"),
    [
        ("Tik dabar pradėjo veikti", "yes"),
        ("Vis dar nepradėjo veikti", "no"),
        ("Nepradėjo", "no"),
    ],
)
def test_it_started_to_work(said, read):
    assert _value(detect_restored(said)) == read


@pytest.mark.parametrize(
    ("said", "rest"),
    [
        ("Ai ne, nedega", "nedega"),
        ("Apsirikau, nedega", "nedega"),
        ("Ai ne", None),
        ("Ne, nedega", None),
        ("Nedega", None),
    ],
)
def test_a_sentence_that_opens_with_a_correction(said, rest):
    assert opens_with_correction(said) == rest
    assert correction(said) is None


# --- the kind of a change ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("said", "awaiting", "kind"),
    [
        ("Nedega nė viena", None, "unexplained"),
        ("Dega. Ai ne, nedega", "power_cable", "correction"),
        ("Ai ne, nedega", "power_cable", "correction"),
        ("Apsirikau, nedega", "power_cable", "correction"),
        ("Ne, nedega", None, "correction"),
        ("Ne, nedega", "power_cable", "unexplained"),  # „ne" to another question
        ("Ne, aš sakiau nedega", None, "unexplained"),  # objects to us
        ("Dabar nedega", "power_cable", "state"),
        ("Ar dabar nedega?", "power_cable", "unexplained"),
        ("Nedega", "lights", "answer"),
    ],
)
def test_the_kind_of_a_change(make_state, said, awaiting, kind):
    from agent.understanding import change

    state = make_state("+37060012345")
    state.dialog.last_heard, state.case.awaiting = said, awaiting
    assert change.kind(state, "lights") == kind


def test_a_wish_and_an_empty_answer_are_no_contradiction(make_state):
    from agent.understanding import change

    state = make_state("+37060012345")
    state.dialog.last_heard = "Galiu"
    assert not change.to_ask(state, "reachable", "no", "yes")
    assert not change.to_ask(state, "fail_scope", "unsure", "one")
    assert not change.to_ask(state, "device_present", "found", "not_found")  # no card asks it
    state.dialog.last_heard = "Nedega"
    assert change.to_ask(state, "lights", "on", "off")
    state.diagnosis.conflicts_settled = {"lights": ["on", "off"]}
    assert not change.to_ask(state, "lights", "on", "off")


@pytest.mark.parametrize(
    ("said", "failure"),
    [
        ("Dar nepradėjau", False),
        ("Mes dar nepradėjom", False),
        ("Nepradėjo", True),
        ("Nepradėjo veikti", True),
        ("Dar nepradėjau, vis dar neveikia", True),
    ],
)
def test_who_has_not_begun(said, failure):
    from agent.perceive.detectors import says_it_fails
    from agent.understanding.rules.free import still_down

    assert guard.denies_the_result(said) is failure
    assert says_it_fails(said) is failure
    assert still_down(said) is failure
