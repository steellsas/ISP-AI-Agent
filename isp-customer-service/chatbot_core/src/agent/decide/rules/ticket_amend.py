"""A contact number after the registration (§5 row 2, D-29).

„Skambinkite kitu numeriu 868…" after the ticket exists lands on it only once read back
(„Užrašiau … — ar teisingai?") and confirmed. Two questions: the open one (any closing turn
after a registration — a number said, also as a question) and the read-back. Both arrive as a
`Reading`; this module reads no caller text.
"""

from __future__ import annotations

from typing import Any

from ...understanding.contracts import AnswerKind, Expectation, Reading
from ...understanding.questions import BY_KIND, Question
from ...understanding.rules.ticket import same_phone
from ..plan import Action, Say, TurnPlan

STAGE = "closing"


def plan(state: Any, rt: Any, user_input: str | None) -> TurnPlan | None:
    """The number after the registration, or None (not this rule's turn — the closing goes on)."""
    if not after_registration(state) or not user_input:
        return None
    from ..dispatch import dispatch, read_turn, reading_for

    if state.turn.reading is None:  # perceive did not read this turn
        read_turn(state, rt, user_input)
    question = "post_registration_readback" if readback_out(state) else "post_registration_phone"
    ctx = state.ticket.context
    if question == "post_registration_readback":
        ctx.phone_confirm_out = False
    reading = reading_for(state, question)
    if question == "post_registration_readback" and ctx is not None:
        ctx.phone_confirm_after_question = False
    if reading is None:
        return None
    return dispatch(question, reading, state, rt)


def after_registration(state: Any) -> bool:
    """Also after a registration that failed: a colleague calls the number the call carries."""
    from .closing import handed_on

    return bool(state.closing.case_closed and handed_on(state) and not state.closing.is_complete)


def readback_out(state: Any) -> bool:
    ctx = state.ticket.context
    return bool(ctx is not None and ctx.phone_confirm_out and ctx.phone_pending)


def _reask_out(state: Any) -> bool:
    ctx = state.ticket.context
    return bool(ctx is not None and ctx.last_kind == "phone_reask")


def _offer_number(state: Any, rt: Any, number: str) -> TurnPlan:
    """A said number: the one already on the ticket (or the caller ID) changes nothing; any
    other is read back and waits for the answer."""
    from ...execute.ticket import caller_id
    from ...graph_v2.state import TicketContext

    s = state
    known = [p for p in (s.ticket.contact_phone, caller_id(state)) if p]
    if any(same_phone(number, p) for p in known):
        s.ticket.context = None
        rt.tracer.emit("decision", intent="ticket_amend", action="phone_already_on_ticket")
        return _phone_fixed("closing.ticket_phone_kept", s.ticket.contact_phone or known[0])
    s.ticket.context = TicketContext(phone_pending=number)
    rt.tracer.emit("decision", intent="ticket_amend", action="phone_confirm")
    return _read_back(state, s.ticket.context)


def _read_back(state: Any, ctx: Any) -> TurnPlan:
    """„Užrašiau {phone} — ar teisingai?" — the next answer is read against it."""
    from ..asked import ask

    ctx.phone_confirm_out = True
    ask(state, "post_registration_readback")
    return _phone_say("closing.ticket_phone_confirm", "ticket_phone_confirm", ctx.phone_pending)


def _phone_fixed(rule: str, phone: str) -> TurnPlan:
    return _phone_say(rule, "ticket_phone_fixed", phone)


def _phone_say(rule: str, key: str, phone: str) -> TurnPlan:
    from ...execute.ticket import fmt_phone

    return TurnPlan(
        owner="closing",
        rule=rule,
        say=Say(
            kind="phrase",
            key=f"identification.{key}",
            vars={"phone": fmt_phone(phone)},
            stage=STAGE,
        ),
    )


def _amend(state: Any, rt: Any, ctx: Any) -> TurnPlan:
    """The read-back confirmed: the number goes on the ticket as a note and as its contact."""
    from ...contract.locale import phrase

    confirmed = ctx.phone_pending
    state.ticket.contact_phone = confirmed
    state.ticket.context = None
    plan = _phone_fixed("closing.ticket_phone_amend", confirmed)
    if state.ticket.ticket_id:  # with no ticket the call's record carries the number
        plan.action = Action(
            type="append_ticket",
            args={"note": phrase("ticket.details.phone_amend", phone=confirmed)},
        )
    return plan


def _reask(state: Any, rt: Any, ctx: Any) -> TurnPlan:
    ctx.phone_pending = None
    ctx.phone_confirm_unclear = False
    ctx.last_kind = "phone_reask"
    rt.tracer.emit("decision", intent="ticket_amend", action="phone_reask")
    return TurnPlan(
        owner="closing",
        rule="closing.ticket_phone_reask",
        say=Say(kind="phrase", key="identification.ticket_phone_reask", stage=STAGE),
    )


def _goodbye() -> TurnPlan:
    from .closing import _goodbye as goodbye

    return goodbye("closing.goodbye_after_ticket")


# post_registration_readback — „Užrašiau {numeris} — ar teisingai?"


def _rb_yes(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    """A yes writes the number on the ticket — also a yes that carries a fact („Taip, routeris
    jau dega", E6 (1)); the fact is kept in the trace, the case stays closed."""
    if reading.side_facts:
        rt.tracer.emit(
            "decision", intent="ticket_amend", action="side_facts", facts=reading.facts()
        )
    return _amend(state, rt, state.ticket.context)


def _rb_value(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    ctx = state.ticket.context
    if same_phone(reading.value, ctx.phone_pending):
        return _amend(state, rt, ctx)
    return _offer_number(state, rt, reading.value or "")


def _rb_no(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    return _reask(state, rt, state.ticket.context)


def _rb_question(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    ctx = state.ticket.context
    ctx.phone_confirm_out = True  # the next answer is still read against the read-back
    ctx.phone_confirm_after_question = True
    return TurnPlan(
        owner="closing", rule="closing.free_reply", say=Say(kind="directive", stage=STAGE)
    )


def _rb_refusal(state: Any, rt: Any, reading: Reading) -> None:
    state.ticket.context = None
    rt.tracer.emit("decision", intent="ticket_amend", action="phone_dropped")
    return None


def _rb_farewell(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    """The call ends with the number unconfirmed — the finalizer notes it on the ticket."""
    rt.tracer.emit("decision", intent="ticket_amend", action="phone_unconfirmed")
    return _goodbye()


def _rb_unclear(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    ctx = state.ticket.context
    if "readback_not_repeated" in reading.notes or not ctx.phone_confirm_unclear:
        if "readback_not_repeated" not in reading.notes:
            ctx.phone_confirm_unclear = True
        rt.tracer.emit("decision", intent="ticket_amend", action="phone_confirm_repeat")
        return _read_back(state, ctx)
    return _reask(state, rt, ctx)


# post_registration_phone — no read-back out: a number said after the registration


def _ph_value(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    """A number said — as a statement or as a question („Ar galite skambinti 868…?", E6 (4))."""
    return _offer_number(state, rt, reading.value or "")


def _ph_question(state: Any, rt: Any, reading: Reading) -> None:
    """A question after „pasakykite numerį dar kartą" keeps the request (E6 (2)): the closing
    answers it and the next number still lands on the ticket."""
    if _reask_out(state):
        rt.tracer.emit("decision", intent="ticket_amend", action="reask_kept")
    return None


def _ph_other(state: Any, rt: Any, reading: Reading) -> None:
    if _reask_out(state):
        state.ticket.context = None  # no number after „pasakykite dar kartą" — the ticket stays
        rt.tracer.emit("decision", intent="ticket_amend", action="phone_dropped")
    return None


def _readback_expectation(state: Any, rt: Any) -> Expectation:
    from .ticket import _last_reply

    ctx = state.ticket.context
    return Expectation(
        question_id="post_registration_readback",
        expects="yes_no_or_value",
        value_type="phone",
        anchor=_last_reply(state),
        refusals=["no_ticket"],
        irreversible=[AnswerKind.FAREWELL],
        context={"pending": ctx.phone_pending, "after_question": ctx.phone_confirm_after_question},
    )


def _phone_expectation(state: Any, rt: Any) -> Expectation:
    return Expectation(
        question_id="post_registration_phone",
        expects="open",
        value_type="phone",
        anchor=state.dialog.last_question or "",
        use_llm=False,
        context={"reask": _reask_out(state)},
    )


_K = AnswerKind

QUESTIONS = [
    Question(
        id="post_registration_readback",
        owner="closing",
        mixed=BY_KIND,
        is_open=lambda s: after_registration(s) and readback_out(s),
        expectation=_readback_expectation,
        handlers={
            _K.YES: _rb_yes,
            _K.NO: _rb_no,
            _K.VALUE: _rb_value,
            _K.QUESTION: _rb_question,
            _K.REFUSAL: _rb_refusal,
            _K.FAREWELL: _rb_farewell,
            _K.OTHER_ANSWER: _rb_unclear,
            _K.UNCLEAR: _rb_unclear,
        },
        replaces_perception=False,
    ),
    Question(
        id="post_registration_phone",
        owner="closing",
        mixed=BY_KIND,
        standing=True,
        is_open=lambda s: after_registration(s) and not readback_out(s),
        expectation=_phone_expectation,
        handlers={
            _K.YES: _ph_other,
            _K.NO: _ph_other,
            _K.VALUE: _ph_value,
            _K.QUESTION: _ph_question,
            _K.REFUSAL: _ph_other,
            _K.FAREWELL: _ph_other,
            _K.OTHER_ANSWER: _ph_other,
            _K.UNCLEAR: _ph_other,
        },
        replaces_perception=False,
    ),
]
