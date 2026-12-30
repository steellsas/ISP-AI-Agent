"""„Gerai" to a step that asks for an action first („Pabandykite… Ar užsidega?") agrees to do it:
no result is heard. And „… — ar teisingai?" that the caller left to go on doing is not asked again
over their news. The model's part („yes" on „Gerai") is what the recorded calls gave."""

import pytest

FUNCTION = "Sutikimas nėra rezultatas"
PART_OF_AREA = ("solution",)

WAIT = "Gerai, palauksiu."
YES = {"kind": "answer", "about": "sutikimas", "value": "yes"}


def _model(monkeypatch, *parts):
    from agent.perceive import parts as P

    def fake(utterance, **kw):
        return P.project(
            P.grounded([P.Part(**p) for p in parts], utterance),
            step_options=kw.get("step_options"),
            step_answers=kw.get("step_answers"),
        )

    monkeypatch.setenv("CLASSIFIER", "on")
    monkeypatch.setattr("agent.perceive.understand.enabled", lambda: True)
    monkeypatch.setattr("agent.perceive.parts.read", fake)


def _case(c):
    return c.session._state.case


@pytest.fixture
def at_socket(diagnosing, monkeypatch):
    c = diagnosing("no_mac_observed")
    monkeypatch.setattr("agent.perceive.understand.enabled", lambda: False)
    for text in ["Gerai", "Taip, galiu", "Nedega nė viena", "Laidas tvirtai įkištas"]:
        c.say(text)
    assert c.rule == "case.power_other_socket"
    return c


@pytest.mark.parametrize("said", ["Gerai", "Gerai.", "Nu gerai, pabandysiu", "Sutariam", "Ok"])
def test_an_agreement_waits_for_the_result(at_socket, monkeypatch, said):
    _model(monkeypatch, {**YES, "quote": said.strip(".")})
    assert at_socket.say(said) == WAIT
    assert _case(at_socket).confirming is None
    assert "other_socket_lit" not in _case(at_socket).facts


def test_an_agreement_waits_without_the_model(at_socket):
    assert at_socket.say("Gerai") == WAIT


@pytest.mark.parametrize(
    ("said", "value"),
    [("Taip, užsidegė", "yes"), ("Gerai, užsidegė", "yes"), ("Gerai, bet nedega", "no")],
)
def test_a_result_with_the_agreement_is_still_the_result(at_socket, said, value):
    at_socket.say(said)
    assert _case(at_socket).facts.get("other_socket_lit") == value


def test_a_plain_yes_is_asked_about_as_before(at_socket, monkeypatch):
    before = at_socket.rule
    _model(monkeypatch, {**YES, "quote": "Taip"})
    at_socket.say("Taip")
    assert at_socket.rule != "case.wait_doing" and before == "case.power_other_socket"


@pytest.mark.parametrize("said", ["Gerai, o kuri rozetė?", "Gerai, nenoriu", "Gerai, viso gero"])
def test_an_agreement_with_more_said_is_not_a_wait(at_socket, monkeypatch, said):
    _model(monkeypatch, {**YES, "quote": "Gerai"})
    assert at_socket.say(said) != WAIT
    assert "other_socket_lit" not in _case(at_socket).facts


def test_a_goodbye_with_an_agreement_holds_no_result(at_socket, monkeypatch):
    _model(
        monkeypatch,
        {**YES, "quote": "Sutariam"},
        {"kind": "goodbye", "about": "", "value": "", "quote": "viskas ačiū"},
    )
    at_socket.say("Sutariam, viskas ačiū.")
    assert _case(at_socket).confirming is None


def test_an_agreement_to_an_instruction_is_not_done(diagnosing, monkeypatch):
    c = diagnosing("router_hung")
    for text in ["Gerai", "Taip, galiu prieiti"]:
        c.say(text)
    rule, step = c.rule, _case(c).step
    _model(monkeypatch, {**YES, "quote": "Gerai"})
    assert c.say("Gerai") == WAIT, rule
    assert _case(c).step == step


def test_an_agreement_to_a_question_with_no_action_reads_as_before(diagnosing):
    """„Ar galite prieiti?" — „Gerai" is an answer there, not a wait."""
    c = diagnosing("router_hung")
    c.say("Gerai")
    assert c.say("Gerai") != WAIT


# --- the confirmation the caller left -------------------------------------------------------------


@pytest.fixture
def left_open(at_socket, monkeypatch):
    _model(monkeypatch, {"kind": "answer", "about": "", "value": "yes", "quote": "Ant lempučių"})
    at_socket.say("Ant lempučių kažkas matosi")
    assert at_socket.rule == "case.confirm"
    monkeypatch.setattr("agent.perceive.understand.enabled", lambda: False)
    assert at_socket.say("Palaukit") == WAIT and _case(at_socket).confirming
    return at_socket


def test_the_news_after_the_wait_is_heard(left_open):
    left_open.say("Įkišau į kompiuterį")
    assert left_open.rule != "case.confirm"
    assert _case(left_open).confirming is None
    assert any(
        e.get("move") == "jumped" and e.get("to") == "connect_direct" for e in left_open.of("case")
    )


@pytest.mark.parametrize(("said", "value"), [("Taip", "yes"), ("Taip, teisingai", "yes")])
def test_a_bare_yes_after_the_wait_still_answers_it(left_open, said, value):
    left_open.say(said)
    assert _case(left_open).facts.get("other_socket_lit") == value


def test_a_bare_no_after_the_wait_still_denies_it(left_open):
    left_open.say("Ne")
    assert _case(left_open).confirming is None
    assert _case(left_open).facts.get("other_socket_lit") != "yes"


def test_another_wait_keeps_it(left_open):
    left_open.say("Dar palaukit")
    assert _case(left_open).confirming


def test_a_question_after_the_wait_takes_no_value(left_open):
    left_open.say("O kaip tai padaryti?")
    assert "other_socket_lit" not in _case(left_open).facts


def test_without_a_wait_the_question_is_asked_as_a_choice(at_socket, monkeypatch):
    _model(monkeypatch, {"kind": "answer", "about": "", "value": "yes", "quote": "Ant lempučių"})
    at_socket.say("Ant lempučių kažkas matosi")
    monkeypatch.setattr("agent.perceive.understand.enabled", lambda: False)
    at_socket.say("Mano vardas Jonas")
    assert at_socket.rule == "case.clarify" and _case(at_socket).confirming is None
