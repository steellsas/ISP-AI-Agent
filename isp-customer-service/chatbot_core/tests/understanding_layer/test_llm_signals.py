"""The model's reading at the contact dialogue is a signal the validator checks (T11 through the
layer): „the number I call from" only from the caller's words, hours made of the caller's words,
a refusal only asks."""

from unittest.mock import patch

import pytest
from agent.decide.rules import ticket
from agent.graph_v2.state import TicketContext, TicketState, TurnScratch
from agent.understanding.contracts import AnswerKind, Reading

from tests.asked_state import new_turn

FUNCTION = "Validatorius"

CALLER = "+37060012353"


class _Tracer:
    session_id = "t20"

    def __init__(self):
        self.events = []

    def emit(self, event_type, **fields):
        self.events.append({"type": event_type, **fields})


@pytest.fixture
def turn(make_state, make_runtime):
    def _start(stage="phone", **ctx):
        context = TicketContext(phone_asked=True, hours_asked=True, intro_done=True, **ctx)
        state = make_state(
            CALLER,
            ticket=TicketState(stage=stage, context=context, reason="sprendimas_baigtas"),
        )
        state.identity.customer_id = "CUST009"
        return state, make_runtime(tracer=_Tracer())

    def _say(state, rt, text, kind=None, value=None, quote=None):
        new_turn(state, text)
        model = None
        if kind is not None:
            model = Reading(
                question_id="?",
                kind=AnswerKind(kind),
                value=value,
                quote=text if quote is None else quote,
                source="llm",
                confidence=0.9,
            )

        def _llm(exp, said, _model):
            return model.model_copy(update={"question_id": exp.question_id}) if model else None

        with (
            patch("agent.understanding.reader.llm_enabled", return_value=model is not None),
            patch("agent.understanding.reader._llm_read", side_effect=_llm),
        ):
            return ticket.plan(state, rt)

    _say.start = _start
    return _say


def _actions(rt):
    return [e.get("action") for e in rt.tracer.events if e.get("intent") == "ticket_dialogue"]


def _reading(rt):
    return [e for e in rt.tracer.events if e["type"] == "understanding_reading"][-1]


def test_a_model_yes_without_the_callers_words_is_not_taken(turn):
    state, rt = turn.start()
    plan = turn(state, rt, "Kažkas kita", "yes", quote="Kažkas kita")
    assert state.ticket.contact_phone is None and plan.rule == "ticket.retry_phone"
    assert "yes_not_grounded" in _reading(rt)["notes"]


def test_a_question_about_the_number_is_answered_not_taken(turn):
    state, rt = turn.start()
    plan = turn(state, rt, "Kada skambinsit, į tą patį?", "question")
    assert state.ticket.contact_phone is None
    assert plan.rule == "ticket.offscript_question"


def test_a_model_refusal_asks_first(turn):
    state, rt = turn.start()
    turn(state, rt, "Na žinot, kažkaip ne visai", "refusal", quote="ne visai")
    assert state.ticket.stage == "phone" and "cancel_confirm" in _actions(rt)


def test_a_model_refusal_after_a_resumed_confirm_asks_again(turn):
    state, rt = turn.start(cancel_confirm_asked=True)
    turn(state, rt, "Na žinot, kažkaip ne visai", "refusal", quote="ne visai")
    assert state.ticket.stage == "phone", "the model alone never drops the registration"
    assert "cancelled" not in _actions(rt)
    assert state.ticket.context.cancel_confirm_out
    plan = turn(state, rt, "Nereikia, neregistruokit")
    assert plan.rule == "ticket.cancelled"


def test_hours_narrowed_with_the_callers_words(turn):
    state, rt = turn.start(stage="hours")
    turn(state, rt, "Bet kada galima per pietus iš ryto", "value", "per pietus arba ryte")
    assert state.ticket.contact_hours == "per pietus arba ryte"


def test_hours_the_caller_did_not_say_are_not_taken(turn):
    state, rt = turn.start(stage="hours")
    turn(state, rt, "Bet kada", "value", "vakare")
    assert state.ticket.contact_hours == "bet kada"


def test_hours_without_numbers_are_kept(turn):
    state, rt = turn.start(stage="hours")
    turn(state, rt, "na, geriau vėliau kažkada", "value", "vėliau")
    assert state.ticket.contact_hours == "vėliau"
