"""The ticket reader (LLM) at the contact dialogue gives signals, never decisions (T11).

„The number I call from" is taken only from the caller's own words; the reader's refusal asks
whether to drop the registration, it never drops it. Every answer kind, and the turn after.
Both paths: legacy (`understand_ticket`) and the layer (`understanding.reader._llm_read`) get the
same model reading.
"""

from unittest.mock import patch

import pytest
from agent.decide.rules import ticket
from agent.graph_v2.state import TicketContext, TicketState, TurnScratch
from agent.understanding.contracts import AnswerKind, Reading

FUNCTION = "Kontaktų dialogas: LLM signalai"

CALLER = "+37060012353"
SAME = {"value": "same_number", "type": "answer"}
REFUSAL = {"value": None, "type": "refusal"}


@pytest.fixture(autouse=True, params=["legacy", "layer"])
def mode(request, monkeypatch):
    monkeypatch.setenv("UNDERSTANDING", request.param)
    return request.param


# The legacy reader's answer as the layer's model reading.
_KINDS = {"answer": AnswerKind.YES, "refusal": AnswerKind.REFUSAL, "question": AnswerKind.QUESTION}


def _as_reading(understood):
    def _read(exp, text, model):
        return Reading(
            question_id=exp.question_id,
            kind=_KINDS[understood["type"]],
            value="no_ticket" if understood["type"] == "refusal" else None,
            quote=text,
            source="llm",
            confidence=0.9,
            utterance=text,
        )

    return _read


class _Tracer:
    session_id = "t11"

    def __init__(self):
        self.events = []

    def emit(self, event_type, **fields):
        self.events.append({"type": event_type, **fields})


def _state(make_state, text, **ctx):
    context = TicketContext(phone_asked=True, hours_asked=True, intro_done=True, **ctx)
    state = make_state(
        CALLER,
        ticket=TicketState(stage="phone", context=context, reason="sprendimas_baigtas"),
        turn=TurnScratch(user_input=text),
    )
    state.identity.customer_id = "CUST009"
    return state


def _turn(state, rt, text, understood=None):
    state.turn.user_input = text
    state.turn.reading = None
    layer_read = _as_reading(understood) if understood is not None else lambda *a, **k: None
    with (
        patch("agent.perceive.understand.enabled", return_value=understood is not None),
        patch("agent.perceive.understand.understand_ticket", return_value=understood),
        patch("agent.understanding.reader._llm_read", side_effect=layer_read),
    ):
        return ticket.plan(state, rt)


def _actions(rt):
    return [e.get("action") for e in rt.tracer.events if e.get("intent") == "ticket_dialogue"]


# --- „same_number" -----------------------------------------------------------------------


def _notes(rt):
    return [n for e in rt.tracer.events if e["type"] == "understanding_reading" for n in e["notes"]]


def test_reader_same_number_without_the_callers_words_is_not_taken(make_state, make_runtime, mode):
    state, rt = _state(make_state, "Kažkas kita"), make_runtime(tracer=_Tracer())
    plan = _turn(state, rt, "Kažkas kita", SAME)
    assert state.ticket.contact_phone is None and state.ticket.stage == "phone"
    assert plan.rule == "ticket.retry_phone"
    if mode == "legacy":
        assert "phone_same_not_grounded" in _actions(rt)
    else:
        assert "yes_not_grounded" in _notes(rt)
    _turn(state, rt, "Taip, tas pats")  # the caller's own words, the turn after
    assert state.ticket.contact_phone == CALLER and state.ticket.stage == "hours"


def test_reader_same_number_with_the_callers_words_is_taken(make_state, make_runtime):
    state, rt = _state(make_state, "Taip, tas pats"), make_runtime(tracer=_Tracer())
    _turn(state, rt, "Taip, tas pats", SAME)
    assert state.ticket.contact_phone == CALLER and state.ticket.stage == "hours"


def test_a_garbled_from_which_i_call_is_still_the_callers_words(make_state, make_runtime):
    # ASR: „Stengiai tas, iš kurios kambinu" for „tinka tas, iš kurio skambinu".
    state, rt = _state(make_state, ""), make_runtime(tracer=_Tracer())
    _turn(state, rt, "Stengiai tas, iš kurios kambinu", SAME)
    assert state.ticket.contact_phone == CALLER and state.ticket.stage == "hours"


def test_a_question_about_the_number_is_not_consent(make_state, make_runtime, mode):
    # No „?" from STT: the engine's own reader must not take it either. Legacy asks for the
    # number again; the layer may also read a question the narrator answers (the question stays).
    asked = (
        {"ticket.retry_phone"}
        if mode == "legacy"
        else {
            "ticket.retry_phone",
            "ticket.offscript_question",
        }
    )
    for said in ("Iš kurio numerio jūs skambinsit", "Kada skambinsit, į tą patį"):
        for reading in (SAME, None):  # the reader's same_number, and no reader at all
            state, rt = _state(make_state, ""), make_runtime(tracer=_Tracer())
            plan = _turn(state, rt, said, reading)
            assert state.ticket.contact_phone is None and state.ticket.stage == "phone", said
            assert plan.rule in asked, said


def test_reader_same_number_to_a_no_is_not_taken(make_state, make_runtime):
    state, rt = _state(make_state, ""), make_runtime(tracer=_Tracer())
    _turn(state, rt, "Ne, kitu", SAME)
    assert state.ticket.contact_phone is None and state.ticket.stage == "phone"


def test_a_question_goes_to_the_narrator(make_state, make_runtime):
    state, rt = _state(make_state, ""), make_runtime(tracer=_Tracer())
    plan = _turn(state, rt, "O kas skambins?", {"value": None, "type": "question"})
    assert state.ticket.contact_phone is None
    assert plan.rule == "ticket.offscript_question"


# --- the reader's refusal ----------------------------------------------------------------


def test_reader_refusal_asks_first(make_state, make_runtime):
    state, rt = _state(make_state, ""), make_runtime(tracer=_Tracer())
    _turn(state, rt, "Na žinot, kažkaip ne visai", REFUSAL)
    assert state.ticket.stage == "phone"
    assert "cancel_confirm" in _actions(rt)


def test_reader_refusal_after_a_resumed_confirm_asks_again(make_state, make_runtime):
    state, rt = _state(make_state, "", cancel_confirm_asked=True), make_runtime(tracer=_Tracer())
    _turn(state, rt, "Na žinot, kažkaip ne visai", REFUSAL)
    assert state.ticket.stage == "phone", "the reader alone never drops the registration"
    assert "cancelled" not in _actions(rt)
    assert state.ticket.context.cancel_confirm_out  # „Registruoti, ar tikrai nereikia?"
    # The turn after: the caller's own words drop it.
    plan = _turn(state, rt, "Nereikia, neregistruokit")
    assert plan.rule == "ticket.cancelled"


def test_callers_own_refusal_after_a_resumed_confirm_still_cancels(make_state, make_runtime):
    state, rt = _state(make_state, "", cancel_confirm_asked=True), make_runtime(tracer=_Tracer())
    plan = _turn(state, rt, "Neregistruokit")
    assert plan.rule == "ticket.cancelled"
