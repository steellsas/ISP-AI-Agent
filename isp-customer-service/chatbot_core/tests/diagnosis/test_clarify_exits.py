"""Every way out of the clarifying ladder, at every fault question that has one: the choice is
open, the caller says something else, and the turn after it still finds the question."""

import pytest
from agent.decide.rules import case_rule, clarify
from agent.evidence import CLIENT, set_fact

from tests.diagnosis.test_clarify_ladder import _steps_with_a_ladder

FUNCTION = "Tikslinimo laiptai"
PART_OF_AREA = ("solution",)

UNCLEAR = "Nu tai va žinokit"
STEPS = _steps_with_a_ladder()
AT = pytest.mark.parametrize(("question", "module", "fault", "solution", "step"), STEPS)


@pytest.fixture
def at_choice(identified, monkeypatch):
    """The step asked, one unclear answer heard, the choice said."""

    def _at(question, module, fault, solution, step):
        # The card is set by hand, so the seeded line must not move it.
        for name, answer in {
            "_branch_changed": False,
            "_ruled_out_now": False,
            "_skip_now": False,
            "_line_shows_it_done": None,
        }.items():
            monkeypatch.setattr(case_rule, name, lambda *a, _r=answer, **k: _r)
        c = identified("CUST112")
        c.say("Gerai")  # hears the findings

        def write(state, _rt):
            case = state.case
            case.fault, case.solution, case.step = fault, solution, step
            case.step_said, case.guide_said = step, case.guide_step
            case.awaiting = None if question.startswith("_") else question
            case.clarify = None
            assert case_rule._current(state).module == module

        c.session._write_between_turns(write)
        c.say(UNCLEAR)
        return c

    return _at


def _rung(c):
    ladder = clarify.open_ladder(c.session._state)
    return ladder["rung"] if ladder else None


def _question(c):
    ladder = clarify.open_ladder(c.session._state)
    return ladder["question"] if ladder else None


def _still_asked(c, question, rung):
    """The question is open on the same rung, and one more unclear answer climbs just one."""
    assert (_question(c), _rung(c)) == (question, rung)
    c.say(UNCLEAR)
    assert _rung(c) in (rung + 1, None)  # None: the card had something to go on with
    if _rung(c) is not None:
        assert c.rule == "case.clarify"


@AT
def test_what_is_no_answer_climbs_nothing(at_choice, question, module, fault, solution, step):
    c = at_choice(question, module, fault, solution, step)
    asked, rung = _question(c), _rung(c)
    if rung is None:
        pytest.skip("the first unclear answer already led the card on")
    for said, rule in [
        ("Palaukit", "case.wait_doing"),
        ("O kam to reikia?", "dialog.question_passthrough"),
        ("", None),
        ("Viso gero", "dialog.confirm_end"),
        ("Ne", "case.clarify"),
    ]:
        c.say(said)
        assert rule is None or c.rule == rule
        assert (_question(c), _rung(c)) == (asked, rung), said
    _still_asked(c, asked, rung)


@AT
def test_something_new_starts_it_over(at_choice, question, module, fault, solution, step):
    c = at_choice(question, module, fault, solution, step)
    if _rung(c) is None:
        pytest.skip("the first unclear answer already led the card on")
    state, asked = c.session._state, _question(c)

    def unclear_again():
        state.dialog.turn_count += 1
        state.dialog.last_heard = UNCLEAR
        clarify.climb(state, c.session._runtime, asked)
        return state.case.clarify["rung"], state.case.clarify["rounds"]

    assert unclear_again() == (clarify.OTHER, 1)
    state.case.said.append("told_now")
    set_fact(state.diagnosis.evidence, "told_now", "1", CLIENT, state.dialog.turn_count + 1)
    assert unclear_again() == (clarify.CHOOSE, 2)
    assert unclear_again() == (clarify.OTHER, 2)


@AT
def test_a_technician_or_a_hang_up_ends_it(at_choice, question, module, fault, solution, step):
    c = at_choice(question, module, fault, solution, step)
    if _rung(c) is None:
        pytest.skip("the first unclear answer already led the card on")
    c.say("Registruokit meistrą")
    assert c.rule != "case.clarify"
    c.session.end_session("hangup")
    assert c.state.ticket.ticket_id
