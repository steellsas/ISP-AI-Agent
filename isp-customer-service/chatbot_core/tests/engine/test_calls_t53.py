"""Two live calls (T53), replayed with the caller's garbled words: one topic is finished before
the next begins, an answer goes to the question it answers, and the line is touched only on a
clear yes."""

import pytest

from tests.replay import model_heard, part

FUNCTION = "Pokalbio tvarka (T53)"

GREETING = "Labadienas."
PROBLEM = "Labą dieną, skamina dėl tėvo, jam internetas nevykia."
SAID_TV = (
    "Ooooj, ne, aš pasakiau televizoriaus, lemputės dega. Ooooj, šitas dažutas nedega.",
    "O, ne, aš pasakiau televizoraus, lemputės dagą.",
    "Ooooj, ne, aš pasakiau televizorius.",
)
LIGHTS_OFF = "Taip, lempu. Antos dažutės maršrutizatorius, lemputės, ne daga."
GARBLED_BYE = "Likiu šau."
UNSURE = "Nu, nežinau, kažką keičiau liuktis."
SURE = "Prieš 3 dienas keičiau. naujos routeris stojo."

READINGS = {
    GREETING: [part("goodbye", "atsisveikinimas", "atsisveikinimas", GREETING)],
    PROBLEM: [part("problem", "internetas", "problem=internet_down", "internetas nevykia")],
    "galėčiau.": [part("answer", "prieitis prie routerio", "reachable=yes", "galėčiau")],
    SAID_TV[0]: [
        part("correction", "televizorius", "televizorius", "ne, aš pasakiau televizoriaus"),
        part("answer", "routerio lemputės", "lights=on", "lemputės dega"),
        part("problem", "nuotolinis valdymas", "neveikia dažtas", "šitas dažutas nedega"),
    ],
    SAID_TV[1]: [
        part("correction", "televizorius", "televizorius", "O, ne, aš pasakiau televizoraus"),
        part("answer", "lemputės", "lights=on", "lemputės dagą"),
    ],
    SAID_TV[2]: [part("correction", "klausa", "klientas taiso savo pasakymą", SAID_TV[2][:-1])],
    LIGHTS_OFF: [part("answer", "routerio lemputės", "lights=off", "lemputės, ne daga")],
    GARBLED_BYE: [part("goodbye", "atsisveikinimas", "iki", "Likiu šau")],
    "3 dieną neveikia internetas. Kiek galima?": [
        part("problem", "internetas", "problem=internet_down", "3 dieną neveikia internetas")
    ],
    UNSURE: [
        part("unclear", "įrenginio keitimas", "nežinau", "Nu, nežinau"),
        part("answer", "įrenginio keitimas", "changed_device=yes", "kažką keičiau liuktis"),
    ],
    SURE: [part("answer", "įrenginio keitimas", "changed_device=yes", SURE)],
}

TOLD = "Patikrinau"
ON_THE_LINE = {"update_mac", "reset_port"}


@pytest.fixture
def live(call, diagnosing, monkeypatch):
    """A call from the start with the recorded readings; the demo line follows the caller, and
    the DB is restored after (`diagnosing`)."""
    monkeypatch.setenv("CLASSIFIER", "on")
    with model_heard(READINGS):
        yield call


def lukas(live, upto=99):
    """Lukas, calling from his father's number (CUST009, `no_mac_observed`)."""
    c = live("+37060012353")
    for text in (GREETING, PROBLEM, "Taip.", "Lukas, mano vardas.", "Taip.")[:upto]:
        c.say(text)
    return c


def mantas(live):
    """Mantas, the holder (CUST105, `foreign_mac`), asked whether he changed the router."""
    c = live("+37060020105")
    for text in ("3 dieną neveikia internetas. Kiek galima?", "Taip.", "Mantas."):
        c.say(text)
    assert c.rule == "case.ask" and c.state.case.awaiting == "changed_device"
    return c


# --- Lukas: the order -------------------------------------------------------------------------


def test_lukas_a_greeting_is_no_goodbye(live):
    c = lukas(live, 1)
    assert c.rule != "dialog.confirm_end"
    c.say(PROBLEM)
    assert c.rule == "identify.offer"


def test_lukas_hears_the_result_only_after_his_name(live):
    c = lukas(live, 4)
    assert c.rule == "identification.name_confirm"
    assert TOLD not in c.replies[-1]
    c.say("Taip.")
    assert TOLD in c.replies[-1]


def test_lukas_is_not_asked_whose_the_contract_is(live):
    c = lukas(live)
    assert "identification.holder_clarify" not in c.rules
    assert c.identity.caller_relation == "family"


# --- Lukas: the answer to the right question --------------------------------------------------


@pytest.fixture
def at_the_power_cable(live, identified):
    """The same call, started where the lights were reported on and the cable is asked about."""
    c = identified("CUST009", caller_name="Lukas")
    for text in ("Gerai.", "galėčiau.", "Degas, vėlia."):
        c.say(text)
    assert c.rule == "case.check_power", c.rules
    return c


@pytest.mark.parametrize("words", SAID_TV)
def test_lukas_did_not_say_the_cable_is_out(at_the_power_cable, words):
    c = at_the_power_cable
    c.say(words)
    assert "power_cable" not in c.state.case.facts
    assert "power_cable" not in c.state.diagnosis.evidence
    assert "case.plug_power" not in c.rules


def test_lukas_is_asked_about_the_cable_again(at_the_power_cable):
    c = at_the_power_cable
    c.say(SAID_TV[0])
    c.say(LIGHTS_OFF)
    assert c.state.case.facts.get("lights") == "off"
    assert "power_cable" not in c.state.case.facts
    assert c.rule == "case.check_power"


def test_lukas_mid_fix_garbled_goodbye_repeats_our_question(at_the_power_cable):
    c = at_the_power_cable
    c.say(GARBLED_BYE)
    assert c.rule == "dialog.not_heard"
    assert c.replies[-1].startswith("Atsiprašau, neišgirdau. ")
    assert "ar routerio laidas tvirtai įkištas" in c.replies[-1]


# --- Mantas: a doubt before the line is touched ------------------------------------------------


def test_mantas_doubt_is_confirmed_before_the_line_is_touched(live):
    c = mantas(live)
    c.say(UNSURE)
    assert not ON_THE_LINE & set(c.tools)
    assert c.replies[-1].endswith("Ar gerai supratau, kad pasikeitėte routerį?")
    c.say("Taip.")
    assert set(c.tools) >= ON_THE_LINE


def test_mantas_clear_words_are_enough(live):
    c = mantas(live)
    c.say(SURE)
    assert set(c.tools) >= ON_THE_LINE
