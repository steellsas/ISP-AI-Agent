"""The problem gate through the understanding layer (T25, D-29): what the call is about before
the identification (`problem`) and the answer to „Ar gerai suprantu – …?" (`problem_confirm`).

The readers are tested on words, hidden words and mixed turns; the model's confidence becomes a
kind in the validator (D1); the turn's perception label is the model's word without a call of
its own (D2). The engine is tested through the real graph, every kind with the turn after it.
"""

import pytest
from agent.perceive import nlu
from agent.understanding.contracts import AnswerKind, Expectation, Reading

FUNCTION = "Problemos vartai (T25)"

CONFIRM_Q = "Ar gerai suprantu"


def _model(monkeypatch, label, confidence, seen=None):
    """The classifier answers `label`; the merged perception call reads nothing (no label)."""

    def _classify(text, model=None):
        if seen is not None:
            seen.append(text)
        return label, confidence

    def _no_llm(*a, **k):
        raise RuntimeError("no model in tests")

    monkeypatch.setenv("CLASSIFIER", "on")
    monkeypatch.setattr(nlu, "classify_problem_llm", _classify)
    monkeypatch.setattr("src.services.llm.client.llm_json_completion", _no_llm)


def _exp(question_id, **context):
    return Expectation(
        question_id=question_id,
        expects="value" if question_id == "problem" else "yes_no_or_value",
        value_type="problem",
        refusals=["stop"],
        use_llm=False,
        context=context,
    )


def _rules(question_id, text, **context):
    from agent.understanding.rules import readers

    return readers()[question_id](_exp(question_id, **context), text)


def _actions(c):
    return [e.get("action") for e in c.of("decision") if e.get("intent") == "problem_gate"]


# --- the rule readers ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("said", "kind", "value", "final", "signals"),
    [
        ("Neveikia internetas nuo ryto", "value", "internet_down", True, []),
        ("Taip, neveikia internetas, ar ilgai užtruks?", "value", "internet_down", True, ["asked"]),
        ("Problemų neturiu, viskas gerai", "no", None, False, []),
        # A denied problem with another one in the same breath: the model reads past the no.
        ("Ne, interneto bėdų neturiu, tik dėl sąskaitos", "no", None, False, []),
        ("Kas jūs tokie, kokia čia įmonė?", "question", None, False, ["asked"]),
        ("Viso gero", "farewell", None, True, []),
        ("Nebenoriu kalbėti", "refusal", "stop", True, []),
        ("Mendulija?", "unclear", None, False, ["asked"]),
    ],
)
def test_the_problem_rules(said, kind, value, final, signals):
    reading, strong = _rules("problem", said)
    assert (reading.kind.value, reading.value, strong) == (kind, value, final)
    assert reading.signals == signals


def test_no_rule_reading_leaves_it_to_the_model():
    assert _rules("problem", "Mendulija kadulija") is None


@pytest.mark.parametrize(
    ("said", "kind", "value"),
    [
        ("Taip", "yes", None),
        ("Taip, teisingai", "yes", None),
        ("Taip, neveikia internetas", "yes", None),  # the guess said back
        ("Ar gerai užrašėte? Taip, teisingai", "yes", None),
        ("Ne", "no", None),
        ("Ne, ne dėl to skambinu", "no", None),
        ("Ne, televizija neveikia", "value", "tv"),
        ("Ne, internetas lėtas", "value", "internet_slow"),
        ("Ne, internetas neveikia", "unclear", None),  # a no and the guess at once
        ("Mhm nu", "unclear", None),
        ("Nežinau", "unclear", None),
        ("O kiek tai kainuos?", "question", None),
        ("Viso gero", "farewell", None),
        ("Nebenoriu", "refusal", "stop"),
        ("Nuo ryto neveikia, niekas nenutiko", "yes", None),  # the fault said again
        ("Neveikia", "yes", None),
        ("Vis dar neveikia pas mane", "yes", None),
        ("Televizorius neveikia", "value", "tv"),
        ("Dėžutė neveikia", "unclear", None),
        ("Telefonas neveikia", "unclear", None),
        ("Neveikia pas kaimyną", "unclear", None),
        ("Gal neveikia", "unclear", None),
        ("Neveikia, bet tik televizorius", "value", "tv"),
        ("Neveikia, bet lemputė dega", "unclear", None),
        ("Viskas veikia", "unclear", None),
        ("Ne, neveikia", "no", None),
        ("Neveikia?", "unclear", None),
    ],
)
def test_the_confirm_rules(said, kind, value):
    reading, strong = _rules("problem_confirm", said, guess="internet_down")
    assert (reading.kind.value, reading.value, strong) == (kind, value, True)


# --- D1: the model's confidence is a kind --------------------------------------------------------


@pytest.mark.parametrize(
    ("label", "confidence", "kind", "confirm"),
    [
        ("internet_down", 0.9, "value", False),
        ("internet_down", 0.8, "value", False),
        ("internet_down", 0.6, "value", True),
        ("internet_down", 0.5, "value", True),
        ("internet_down", 0.3, "unclear", False),
        ("router_on_fire", 0.95, "other_answer", False),
        ("not_ours", 0.6, "value", True),
    ],
)
def test_the_validator_turns_confidence_into_a_kind(label, confidence, kind, confirm):
    from agent.understanding.rules.problem import is_guess
    from agent.understanding.validate import validate

    text = "Kažkas namuose ne taip"
    llm = Reading(
        question_id="problem",
        kind=AnswerKind.VALUE,
        value=label,
        quote=text,
        source="llm",
        confidence=confidence,
    )
    checked = validate(_exp("problem"), text, llm)
    assert checked.kind.value == kind and is_guess(checked) == confirm


def test_a_rule_value_is_taken_as_said():
    from agent.understanding.rules.problem import is_guess
    from agent.understanding.validate import validate

    reading, _ = _rules("problem", "Neveikia internetas")
    checked = validate(_exp("problem"), "Neveikia internetas", reading)
    assert checked.kind == AnswerKind.VALUE and not is_guess(checked)


# --- D2: the turn's perception label, else one classifier call ------------------------------------


def test_the_perception_label_costs_no_call(monkeypatch):
    from agent.understanding.reader import read

    seen = []
    _model(monkeypatch, "internet_slow", 0.9, seen)
    exp = _exp("problem", perceived={"label": "internet_down", "confidence": 0.9}, heard=[])
    exp = exp.model_copy(update={"use_llm": True})
    reading = read(exp, "Niekas man nekrauna")
    assert (reading.kind, reading.value, reading.source) == (
        AnswerKind.VALUE,
        "internet_down",
        "llm",
    )
    assert seen == []


def test_without_a_label_the_classifier_reads_the_recent_turns(monkeypatch):
    from agent.understanding.reader import read

    seen = []
    _model(monkeypatch, "internet_down", 0.9, seen)
    heard = ["Oras kažkoks netoks.", "gal dėl to man niekas nebeatsidaro?"]
    exp = _exp("problem", perceived=None, heard=heard).model_copy(update={"use_llm": True})
    reading = read(exp, "gal dėl to man niekas nebeatsidaro?")
    assert reading.kind == AnswerKind.VALUE and reading.value == "internet_down"
    assert seen == [" ".join(heard)]


def test_a_strong_rule_reading_calls_no_model(monkeypatch):
    from agent.understanding.reader import read

    seen = []
    _model(monkeypatch, "tv", 0.9, seen)
    exp = _exp("problem", heard=["Neveikia internetas"]).model_copy(update={"use_llm": True})
    assert read(exp, "Neveikia internetas").value == "internet_down"
    assert seen == []


def test_the_confirm_answer_calls_no_model(monkeypatch):
    from agent.understanding.reader import read

    seen = []
    _model(monkeypatch, "internet_down", 0.9, seen)
    assert read(_exp("problem_confirm", guess="internet_down"), "Mhm nu").kind == AnswerKind.UNCLEAR
    assert seen == []


# --- the engine: `problem` ------------------------------------------------------------------------


def test_a_clear_model_reading_is_taken(call, monkeypatch):
    _model(monkeypatch, "internet_down", 0.9)
    c = call()
    c.say("Niekas man nekrauna nuo pat ryto")
    assert c.state.intake.problem_type == "internet_down"
    assert "taken" in _actions(c) and c.rule.startswith("identify.")


def test_a_denied_problem_with_another_is_read_by_the_model(call, monkeypatch):
    _model(monkeypatch, "billing", 0.9)
    c = call()
    c.say("Ne, interneto bėdų neturiu, tik dėl sąskaitos")
    assert c.state.intake.problem_type == "billing"


def test_a_label_outside_the_catalog_is_asked_again(call, monkeypatch):
    _model(monkeypatch, "router_on_fire", 0.95)
    c = call()
    c.say("Mendulija kadulija")
    assert c.state.intake.problem_type is None
    assert "llm_label_unknown" in _actions(c) and c.rule == "identification.problem_gate"
    _model(monkeypatch, "internet_down", 0.9)
    c.say("Niekas man nekrauna nuo pat ryto")
    assert c.state.intake.problem_type == "internet_down"


def test_a_boundary_type_gets_its_reply(call, monkeypatch):
    _model(monkeypatch, "not_ours", 0.7)
    c = call()
    reply = c.say("Man šiukšlių neišveža jau savaitę")
    assert "nepadėsiu" in reply and c.state.intake.problem_type is None
    assert not c.state.closing.case_closed


def test_the_gate_closes_after_its_limit(call, monkeypatch):
    _model(monkeypatch, None, 0.0)
    c = call()
    for _ in range(3):
        c.say("Mendulija kadulija")
        assert not c.state.closing.case_closed
    c.say("Mendulija kadulija")
    assert c.state.closing.case_closed
    assert c.state.closing.unidentified_reason == "not_a_customer"


# --- the engine: `problem_confirm` ----------------------------------------------------------------


def _guessed(call, monkeypatch):
    _model(monkeypatch, "internet_down", 0.6)
    c = call()
    reply = c.say("Kažkas namuose ne taip")
    assert CONFIRM_Q in reply and c.state.intake.problem_guess == "internet_down"
    return c


def test_yes_takes_the_guess_and_the_phase_asks(call, monkeypatch):
    c = _guessed(call, monkeypatch)
    c.say("Taip")
    assert c.state.intake.problem_type == "internet_down"
    assert c.state.intake.problem_guess is None and c.rule.startswith("identify.")


def test_the_fault_said_again_takes_the_guess(call, monkeypatch):
    c = _guessed(call, monkeypatch)
    reply = c.say("Nuo ryto neveikia, niekas nenutiko")
    assert c.state.intake.problem_type == "internet_down" and CONFIRM_Q not in reply
    c.say("Taip")
    assert c.state.intake.problem_type == "internet_down"


def test_the_fault_said_again_is_no_yes_to_another_guess():
    reading, _ = _rules("problem_confirm", "Neveikia", guess="internet_slow")
    assert reading.kind == AnswerKind.UNCLEAR


def test_no_lets_the_guess_go_and_it_is_not_asked_again(call, monkeypatch):
    c = _guessed(call, monkeypatch)
    reply = c.say("Ne")
    assert c.state.intake.problem_type is None and c.state.intake.problem_guess is None
    assert c.state.intake.problem_denied == "internet_down"
    assert CONFIRM_Q not in reply and "guess_not_asked" in _actions(c)
    # A clear reading of the same type is taken (the gate allows four turns).
    _model(monkeypatch, "internet_down", 0.9)
    c.say("Niekas man nekrauna nuo pat ryto")
    assert c.state.intake.problem_type == "internet_down"


def test_no_with_another_type_takes_that_type(call, monkeypatch):
    c = _guessed(call, monkeypatch)
    c.say("Ne, televizija neveikia")
    assert c.state.intake.problem_type == "tv"
    assert c.state.intake.problem_guess is None


def test_an_unclear_answer_is_asked_once_more(call, monkeypatch):
    c = _guessed(call, monkeypatch)
    reply = c.say("Mhm nu")
    assert CONFIRM_Q in reply and c.state.intake.problem_guess == "internet_down"
    assert "guess_reasked" in _actions(c)
    c.say("Taip")
    assert c.state.intake.problem_type == "internet_down"


def test_a_second_unclear_answer_lets_the_guess_go(call, monkeypatch):
    c = _guessed(call, monkeypatch)
    c.say("Mhm nu")
    reply = c.say("Mhm nu")
    assert c.state.intake.problem_guess is None and c.state.intake.problem_type is None
    assert CONFIRM_Q not in reply
    assert _actions(c).count("guess_reasked") == 1 and "guess_denied" in _actions(c)
    c.say("Taip")  # nothing is out to say yes to any more
    assert c.state.intake.problem_type is None


def test_a_question_lets_the_guess_go_without_a_no(call, monkeypatch):
    c = _guessed(call, monkeypatch)
    _model(monkeypatch, None, 0.0)
    c.say("O kiek tai kainuos?")
    assert c.state.intake.problem_guess is None and c.state.intake.problem_denied is None
    assert "guess_passed" in _actions(c)
    assert c.state.intake.problem_type is None and not c.state.closing.case_closed


@pytest.mark.parametrize("said", ["Viso gero", "Nebenoriu kalbėti"])
def test_a_goodbye_to_the_guess_asks_to_confirm_the_end(call, monkeypatch, said):
    c = _guessed(call, monkeypatch)
    c.say(said)
    assert c.rule == "dialog.confirm_end" and c.state.dialog.end_confirm_pending
    assert not c.state.closing.case_closed


def test_a_guess_left_by_the_end_confirm_is_not_answered_later(call, monkeypatch):
    """The goodbye took the turn after the guess: the caller's later „ne" answers the
    end-confirm or the agent's next question, never the guess."""
    c = _guessed(call, monkeypatch)
    c.say("Viso gero")
    _model(monkeypatch, None, 0.0)
    c.say("Ne, tęskime")
    assert not c.state.closing.case_closed
    c.say("Ne, ne tas")
    assert c.state.intake.problem_guess is None
    assert c.state.intake.problem_denied is None
    # The guess asked reads the goodbye and lets the guess go (D-31): nothing is left to go stale.
    assert "guess_passed" in _actions(c) and "guess_denied" not in _actions(c)


def test_a_problem_named_at_intake_closes_the_guess(call, monkeypatch):
    c = _guessed(call, monkeypatch)
    c.say("Ne, internetas lėtas")
    assert c.state.intake.problem_type == "internet_slow"
    assert c.state.intake.problem_guess is None


# --- the engine: every `problem` kind with the turn after --------------------------------------------


def test_a_question_at_the_gate_goes_to_the_narrator_then_a_problem(call, monkeypatch):
    _model(monkeypatch, None, 0.0)
    c = call()
    c.say("Kas jūs tokie, kokia čia įmonė?")
    assert c.rule == "identification.problem_gate" and c.state.intake.problem_type is None
    assert c.state.intake.ask_problem_count == 1
    c.say("Neveikia internetas")
    assert c.state.intake.problem_type == "internet_down" and c.rule.startswith("identify.")


@pytest.mark.parametrize("said", ["Taip", "Problemų neturiu, viskas gerai"])
def test_a_yes_or_a_no_to_the_problem_question_asks_again(call, monkeypatch, said):
    _model(monkeypatch, None, 0.0)
    c = call()
    reply = c.say(said)
    assert c.rule == "identification.problem_gate" and reply
    assert c.state.intake.problem_type is None and not c.state.closing.case_closed
    c.say("Lėtas internetas")
    assert c.state.intake.problem_type == "internet_slow"


@pytest.mark.parametrize("said", ["Viso gero", "Nebenoriu kalbėti"])
def test_a_goodbye_at_the_gate_is_confirmed_then_the_call_goes_on(call, monkeypatch, said):
    _model(monkeypatch, None, 0.0)
    c = call()
    c.say(said)
    assert c.rule == "dialog.confirm_end" and not c.state.closing.case_closed
    c.say("Ne, tęskime")
    assert not c.state.closing.case_closed
    c.say("Neveikia televizija")
    assert c.state.intake.problem_type == "tv"


def test_a_confirmed_goodbye_at_the_gate_ends_the_call(call, monkeypatch):
    _model(monkeypatch, None, 0.0)
    c = call()
    c.say("Viso gero")
    c.say("Taip")
    assert c.state.closing.case_closed
