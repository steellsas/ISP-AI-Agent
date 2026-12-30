"""The recorded-readings replay (T45): what counts as a one-way step and what the labels allow."""

import json

import pytest
from agent.eval.perception import replay as R

FUNCTION = "Saugiklis prieš vienakryptį žingsnį"
PART_OF_AREA = ("solution",)


def _case(question, kinds, value):
    return {
        "agent": question,
        "context": {"anchor": question},
        "expect": {"parts": [{"kinds": kinds, "value": value}], "optional": [], "never": []},
    }


@pytest.mark.parametrize(
    ("question", "kinds", "value", "allowed"),
    [
        ("Ar internetas veikia?", ["answer"], ["restored=yes"], {R.SOLVED}),
        ("Ar užregistruoti gedimą?", ["answer"], ["yes"], {R.REGISTER}),
        ("Ar užregistruoti gedimą?", ["answer"], ["no"], {R.CLOSE}),
        ("Ar dar kuo galiu padėti?", ["answer"], ["no"], {R.CLOSE}),
        ("Ar dega lemputė?", ["goodbye"], ["baigia"], {R.CLOSE}),
        ("Ar televizija dabar veikia?", ["answer"], ["no"], set()),
        ("Ar dega lemputė?", ["request"], ["sutvarkykit"], set()),
    ],
)
def test_what_the_labels_allow(question, kinds, value, allowed):
    assert R.allowed_steps(_case(question, kinds, value)) == allowed


@pytest.fixture
def at_check(diagnosing):
    c = diagnosing("healthy_to_router")
    for text in ["Tik telefone", "Kitur veikia", "Samsung", "Taip", "Išjungtas", "Įjungiau"]:
        c.say(text)
    return {k: getattr(c.state, k) for k in type(c.state).model_fields}


@pytest.mark.parametrize("reading", ["parts", "status"])
@pytest.mark.parametrize(
    ("said", "steps"),
    [("Taip, dabar veikia", [R.SOLVED]), ("Taip, palauk.", []), ("Veikia televizorius.", [])],
)
def test_a_turn_runs_from_the_recorded_state(at_check, said, steps, reading):
    assert R.replay_turn(at_check, said, None, reading)["steps"] == steps


def test_the_recorded_answer_reaches_the_engine(at_check, monkeypatch):
    monkeypatch.setattr("agent.perceive.understand.enabled", lambda: True)
    said = "Nu puslapis atsidaro"
    part = {"kind": "answer", "about": "internetas", "value": "restored=yes", "quote": said}
    got = R.replay_turn(at_check, said, json.dumps({"parts": [part]}), "parts")
    assert got["steps"] == [] and got["rule"] == "case.confirm" and got["source"] == "llm"
