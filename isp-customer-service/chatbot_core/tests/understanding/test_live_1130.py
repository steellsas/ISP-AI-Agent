"""Supratimo taisymai iš 2026-11-30 skambučių (#107–#110): lemputės, skaičiai, „Mhm",
„Lėpos" ir vardas, pasakytas praeinant."""

import pytest
from agent.contract.locale import lang
from agent.evidence import extract_client_facts
from agent.perceive.caller import name_in_passing
from agent.perceive.detectors import detect_address_confirm, detect_lights
from agent.perceive.payment_claim import read_payment_claim

FUNCTION = "Supratimas"


@pytest.mark.parametrize(
    "said", ["Nėra lemputės šviečiai.", "Lempučių nėra, nešviečia", "Nėra lemputės"]
)
def test_no_lights_is_off(said):
    assert extract_client_facts(said).get("lights") == "off"
    assert detect_lights(said) == "no"


def test_lights_on_with_no_internet_stays_on():
    assert extract_client_facts("Interneto nėra, bet lemputės šviečia").get("lights") == "on"


@pytest.mark.parametrize("said", ["Pink.", "Tenki.", "pink"])
def test_misheard_five(said):
    assert "5" in lang().normalize_numbers(said)


def test_number_words_still_read():
    assert lang().normalize_numbers("šešiasdešimt") == "60"


@pytest.mark.parametrize("said", ["Mhm", "Mhm.", "Mhmm, taip"])
def test_mhm_confirms_the_address(said):
    assert detect_address_confirm(said) == "yes"


@pytest.mark.parametrize("said", ["Lėpos mėnesį", "lepos pradžioj", "liepos 5"])
def test_july_forms(said):
    assert read_payment_claim(f"Mokėjau {said}").get("when", "").startswith("liepos")


@pytest.mark.parametrize(
    "said,name",
    [
        ("Tomas, manau, varnas.", "Tomas"),
        ("Bet aš jums pasakysiu rasa, manau vardas.", "Rasa"),
        ("Labą dieną, esu Paulius, neveikia internetas", "Paulius"),
        ("Rasa vardas", "Rasa"),
    ],
)
def test_name_in_passing(said, name):
    assert name_in_passing(said) == name


@pytest.mark.parametrize(
    "said", ["Mano vardas, koks?", "dega.", "Gerai, Džiauliu.", "Ne iki internetos Dainų gatvė."]
)
def test_no_name_in_passing(said):
    assert name_in_passing(said) is None


@pytest.mark.parametrize(
    "said", ["O koks jūsų vardas?", "Koks tavo vardas", "Sakiau jau, manau vardas nesvarbus"]
)
def test_no_name_from_questions_or_pronouns(said):
    assert name_in_passing(said) is None


def test_no_name_from_a_registry_street():
    assert name_in_passing("Tilžės, manau, varnas", ["Tilžės", "Dainų"]) is None
    assert name_in_passing("Tomas, manau, varnas", ["Tilžės", "Dainų"]) == "Tomas"
