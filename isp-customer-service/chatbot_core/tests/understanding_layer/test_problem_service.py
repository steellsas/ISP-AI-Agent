"""„Kas neveikia — internetas ar televizija?" (T28, #111): a fault said without its service.

The rules read the answer (`problem_service`, no model call); the gate takes the service's type,
„abu" files the other services as secondary, anything else asks once more
(`problem_service_asks_max`), then the line is checked (S1). The model's guess for words without
a service is set aside (S2). The problem taken is said back with the identify phase's first step
(D-26). Every answer kind is tested through the real graph with the turn after it.
"""

import pytest
from agent.perceive import nlu
from agent.understanding.contracts import Expectation

FUNCTION = "Problemos vartai (T28)"

UNKNOWN = "+37000000000"
TV_CUSTOMER = "+37060020110"  # CUST110, Bubiai, Aušros g. 8 (T27 calls …0006, …0008)
ASK = "Kas neveikia — internetas ar televizija?"


@pytest.fixture(autouse=True)
def layer(monkeypatch):
    monkeypatch.setenv("UNDERSTANDING", "layer")
    monkeypatch.setenv("CLASSIFIER", "off")


def _model(monkeypatch, label, confidence):
    def _no_llm(*a, **k):
        raise RuntimeError("no model in tests")

    monkeypatch.setenv("CLASSIFIER", "on")
    monkeypatch.setattr(nlu, "classify_problem_llm", lambda t, model=None: (label, confidence))
    monkeypatch.setattr("src.services.llm.client.llm_json_completion", _no_llm)


def _actions(c):
    return [e.get("action") for e in c.of("decision") if e.get("intent") == "problem_gate"]


def _asked(call, phone=UNKNOWN, opener="Neveikia tas jūsų daiktas."):
    c = call(phone)
    assert c.say(opener) == ASK
    assert c.state.intake.problem_type is None and not c.state.identify.active
    return c


# --- the rule reader -------------------------------------------------------------------------


def _read(text):
    from agent.understanding.rules import readers

    exp = Expectation(
        question_id="problem_service", expects="value", value_type="problem", use_llm=False
    )
    reading, final = readers()["problem_service"](exp, text)
    assert final
    return reading


@pytest.mark.parametrize(
    ("text", "kind", "value", "signal"),
    [
        ("Internetas", "value", "internet_down", None),
        ("wifi", "value", "internet_down", None),
        ("Televizija", "value", "tv", None),
        ("televizorius nerodo", "value", "tv", None),
        ("Abu", "value", "internet_down", "both"),
        ("ir internetas, ir televizija", "value", "internet_down", "both"),
        ("Ne internetas, o televizija", "unclear", None, None),
        ("Internetas tai veikia", "unclear", None, None),
        ("Ne internetas", "unclear", None, None),
        ("Televizija, internetas veikia", "unclear", None, None),
        ("Ne abu, tik televizija", "value", "tv", None),
        ("Tik internetas", "value", "internet_down", None),
        ("Internetas lėtai veikia", "value", "internet_slow", None),
        ("Internetas neveikia", "value", "internet_down", None),
        ("Dėl sąskaitos skambinu", "value", "billing", None),
        ("Nežinau", "unclear", None, None),
        ("Taip", "unclear", None, None),
        ("Aušros gatvė 8", "other_answer", None, "address"),
        ("Čia Jonas", "other_answer", None, "name"),
        ("O kodėl klausiate?", "question", None, None),
        ("Viso gero", "farewell", None, None),
    ],
)
def test_the_rules_read_the_choice(text, kind, value, signal):
    reading = _read(text)
    assert reading.kind.value == kind
    assert reading.value == value
    if signal:
        assert reading.has(signal)


def test_a_fault_without_a_service_is_marked():
    from agent.understanding.rules import readers

    exp = Expectation(question_id="problem", expects="value", value_type="problem", use_llm=False)
    for text in ("Neveikia tas jūsų daiktas.", "dėžutė neveikia kažkokia", "Nebeveikia"):
        reading, final = readers()["problem"](exp, text)
        assert reading.has("fault_no_object") and not final, text
    reading, _ = readers()["problem"](exp, "Neveikia internetas")
    assert reading.value == "internet_down" and not reading.has("fault_no_object")


# --- the engine: every answer kind and the turn after it --------------------------------------


@pytest.mark.parametrize(
    ("answer", "problem", "said_back"),
    [
        ("Internetas", "internet_down", "Supratau — neveikia internetas."),
        ("Televizija", "tv", "Supratau — neveikia televizija."),
        ("Abu neveikia", "internet_down", "Supratau — neveikia internetas ir televizija."),
    ],
)
def test_a_service_named_is_taken_and_said_back(call, answer, problem, said_back):
    c = _asked(call)
    reply = c.say(answer)
    assert c.state.intake.problem_type == problem
    assert c.rule == "identify.ask_address" and reply.startswith(said_back)
    c.say("Aušros gatvė 8")
    assert c.rule == "identify.address_confirm"


def test_both_files_the_tv_as_secondary(call):
    c = _asked(call)
    c.say("Abu")
    assert [x["type"] for x in c.state.intake.secondary_problems] == ["tv"]


def test_unclear_is_asked_once_more_then_the_line_is_checked(call):
    c = _asked(call)
    assert c.say("Nežinau") == "Kad žinočiau, ką tikrinti — neveikia internetas ar televizija?"
    assert c.state.intake.problem_type is None
    reply = c.say("Nežinau, visa ta dėžė")
    assert c.state.intake.problem_type == "internet_down" and c.state.intake.problem_line_check
    assert "line_check" in _actions(c)
    assert c.rule == "identify.ask_address" and reply.startswith("Gerai — žiūrėsime visą")
    c.say("Aušros gatvė 8")
    assert c.rule == "identify.address_confirm"


def test_a_service_after_the_re_ask_is_taken(call):
    c = _asked(call)
    c.say("Taip")
    c.say("Televizija")
    assert c.state.intake.problem_type == "tv" and not c.state.intake.problem_line_check


def test_a_question_is_explained_and_asked(call):
    c = _asked(call)
    reply = c.say("O kodėl klausiate?")
    assert reply.startswith("Klausiu, kad žinočiau") and c.state.intake.problem_type is None
    c.say("Internetas")
    assert c.state.intake.problem_type == "internet_down"


def test_an_address_instead_is_noted_and_confirmed_after(call):
    c = _asked(call)
    reply = c.say("Aušros gatvė 8")
    assert reply.startswith("Adresą užsirašiau") and not c.state.identify.active
    reply = c.say("Televizija")
    assert c.state.intake.problem_type == "tv"
    assert c.rule == "identify.note_confirm" and reply.startswith("Supratau — neveikia televizija.")


def test_a_name_instead_is_asked_again(call):
    c = _asked(call)
    c.say("Čia Jonas")
    assert c.state.intake.problem_type is None and c.state.intake.service_asks == 2
    c.say("Internetas")
    assert c.state.intake.problem_type == "internet_down"


def test_a_mixed_turn_takes_the_service_and_notes_the_address(call):
    c = _asked(call)
    c.say("Televizorius, Aušros gatvė 8")
    assert c.state.intake.problem_type == "tv"
    assert c.rule in ("identify.note_confirm", "identify.address_confirm")


def test_a_name_and_the_service_together(call):
    c = _asked(call)
    c.say("Ne, mano vardas Jonas, internetas neveikia")
    assert c.state.intake.problem_type == "internet_down"
    assert c.rule.startswith("identify.")


def test_a_goodbye_asks_to_confirm_the_end(call):
    c = _asked(call)
    c.say("Viso gero")
    assert not c.state.closing.case_closed
    assert c.state.dialog.end_confirm_pending
    assert c.state.intake.problem_type is None


def test_a_turn_taken_elsewhere_lets_the_late_answer_go(call):
    c = _asked(call)
    c.say("Laba diena")  # the greeting is answered by the gate's own words
    assert c.state.intake.service_asks == 1
    c.say("Nežinau")  # not an answer to the choice any more
    assert c.state.intake.service_asks == 1 and c.state.intake.problem_type is None
    c.say("Televizija neveikia")
    assert c.state.intake.problem_type == "tv"


def test_the_models_guess_for_words_without_a_service_is_set_aside(call, monkeypatch):
    _model(monkeypatch, "internet_down", 0.95)
    c = call(UNKNOWN)
    assert c.say("Dėžutė neveikia kažkokia") == ASK
    assert "guess_set_aside" in _actions(c) and c.state.intake.problem_type is None


def test_a_model_read_without_a_fault_word_is_taken_as_before(call, monkeypatch):
    _model(monkeypatch, "internet_down", 0.95)
    c = call(UNKNOWN)
    c.say("Niekas man nekrauna nuo pat ryto")
    assert c.state.intake.problem_type == "internet_down"


# --- #111: the T27 calls --------------------------------------------------------------------


def test_live_0006_a_thing_that_does_not_work_known_number(call):
    c = _asked(call, TV_CUSTOMER)
    reply = c.say("Televizija")
    assert c.state.intake.problem_type == "tv"
    assert c.rule == "identify.offer" and reply.startswith("Supratau — neveikia televizija.")


def test_live_0008_a_box_and_the_address_unknown_number(call):
    c = _asked(call, UNKNOWN, "Neveikia tas priedalis, dėžutė neveikia kažkokia.")
    c.say("Šiaulių rajonas, Bubių kaimas, Aušros gatvė 8")
    assert not c.state.identify.active and c.state.intake.problem_type is None
    c.say("Televizija")
    assert c.state.intake.problem_type == "tv" and c.state.identify.active


def test_an_address_first_waits_for_the_problem(call):
    c = call(UNKNOWN)
    c.say("Aušros gatvė 8")
    assert not c.state.identify.active and c.rule.startswith("identification.")
    c.say("Neveikia internetas")
    assert c.state.identify.active and c.rule == "identify.note_confirm"


def test_a_read_again_answer_falls_through_to_the_problem_read(call, monkeypatch):
    """A service handler that asks for the words to be read as a problem again is never spoken
    as „read_again": the gate reads them like any other turn."""
    from agent.decide.rules import problem_gate

    c = _asked(call)
    real = problem_gate._dispatch

    def dispatch(state, rt, question_id, reading):
        if question_id == "problem_service":
            return problem_gate._READ_AGAIN
        return real(state, rt, question_id, reading)

    monkeypatch.setattr(problem_gate, "_dispatch", dispatch)
    reply = c.say("Televizija")
    assert problem_gate._READ_AGAIN not in reply
    assert c.state.intake.problem_type == "tv"
