"""Closing rules — the turns after the case is closed (§5 row 2).

A ticket demand or a "still not working" at the goodbye reopens the case and starts
the registration; a number correction after the registration lands on the ticket;
otherwise the call ends on one short goodbye — only the first closing reply (or a real
question) is the LLM's.

The caller's words are read through the understanding layer (D-29, question `closing_turn`,
`understanding/rules/free.py`).
"""

from __future__ import annotations

from typing import Any

from ...closing import close_call, hang_up, reopen_call
from ...contract import limits
from ...faults import verdict_flag
from ...understanding import guard
from ...understanding.contracts import AnswerKind, Expectation, Reading
from ...understanding.questions import Question
from ..plan import Action, Say, TurnPlan

STAGE = "closing"

_K = AnswerKind


def plan(state: Any, rt: Any) -> TurnPlan | None:
    s = state
    if not s.closing.case_closed:
        return None
    from .person_request import after_solved

    handed_over = after_solved(state, rt)
    if handed_over is not None:
        return handed_over
    user_input = s.turn.user_input
    reading = _reading(state, rt, user_input)
    if reading is not None:
        reopened = _reopen(state, rt, reading)
        if reopened is not None:
            return reopened
    # A POST-registration contact correction ("skambinkite kitu numeriu 868…") must land on
    # the ticket, not vanish into the goodbye — read back first, before the goodbye logic can
    # hang up on it.
    from .ticket_amend import plan as amend_plan

    amend = amend_plan(state, rt, user_input)
    if amend is not None:
        return amend
    if reading is None:
        _finish(state, rt, False)
        return _trailing(state, False)
    from ..dispatch import dispatch

    return dispatch("closing_turn", reading, state, rt)


def _reading(state: Any, rt: Any, user_input: str | None) -> Reading | None:
    if not user_input:
        return None
    from ..dispatch import may_read, read_free

    if not may_read(state, "closing_turn"):
        return None  # the asked question (the read-back) reads this answer
    return read_free(state, rt, "closing_turn", user_input)


def _handed_on(s: Any) -> bool:
    """Registered, or left for a colleague's review because the registration failed: either way
    nothing more is registered in this call."""
    return bool(s.ticket.ticket_id or s.ticket.failed)


def _reopen(state: Any, rt: Any, reading: Reading) -> TurnPlan | None:
    s = state
    if _handed_on(s) or not _was_a_fault(s):
        return None
    if reading.has("ticket_demand"):
        # A ticket demand at the goodbye („Dar prašau, registruokit gedimą") reopens the case:
        # the registration dialogue starts instead of the farewell.
        reopen_call(state, rt, "ticket_demand")
        return _escalate(state, rt, "closing.ticket_demand_reopen", "klientas_praso")
    if s.closing.closed_reason == "resolved" and reading.has("still_down"):
        # A "still not working" at the goodbye contradicts a resolved close — never wave it off.
        reopen_call(state, rt, "still_down")
        return _escalate(state, rt, "closing.still_down_reopen", "vel_neveikia")
    return None


def _on_goodbye(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    _finish(state, rt, True)
    return _trailing(state, False)


def _on_question(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    _finish(state, rt, reading.has("goodbye"))
    return _trailing(state, True)


def _on_unclear(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    """„Viso gero… palaukit": they are not done; the closing turns still count to the cap."""
    if guard.held(reading):
        return _on_more(state, rt, reading)
    return _on_other(state, rt, reading)


def _on_other(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    _finish(state, rt, False)
    return _trailing(state, False)


def _on_no(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    """„Ne, ačiū" to „anything else?" is the goodbye; „Ne" to „ar televizija dabar veikia?" is
    about the service and ends nothing (D-32)."""
    if reading.has("still_down") and not _handed_on(state):
        return _on_more(state, rt, reading)
    return _on_other(state, rt, reading)


def _on_more(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    """The caller has more to say: a yes or a no with more in it („Taip, turiu dar klausimą",
    „Ne, Tomas"), or words the rules could not read („Kadėl tai buvo?"). Answered like a
    question, never the goodbye (#124, #130); the closing turns still count to the cap."""
    _finish(state, rt, False)
    return _trailing(state, True)


def _on_mixed(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    """A yes or a no with more in it: more to say, unless a ticket was registered (its goodbye
    stays scripted, `_trailing`)."""
    if _handed_on(state):
        return _on_other(state, rt, reading)
    return _on_more(state, rt, reading)


def _on_unread(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    """Words the rules could not place: more to say (#130), unless a ticket was registered —
    then the goodbye stays scripted (the model must not re-ask what the ticket holds)."""
    if reading.has("content") and not _handed_on(state):
        return _on_more(state, rt, reading)
    return _on_other(state, rt, reading)


def free_reply() -> TurnPlan:
    return TurnPlan(
        owner="closing", rule="closing.free_reply", say=Say(kind="directive", stage=STAGE)
    )


def _trailing(state: Any, question: bool) -> TurnPlan:
    """After the registration the goodbye is scripted (the closing model must not re-ask what the
    ticket already holds); the FIRST closing reply may be the model's warm close, every trailing
    non-question turn gets the short goodbye."""
    s = state
    if _handed_on(s) and not question:
        complaints = [x for x in s.intake.secondary_problems if not x.get("note_only")]
        if complaints and not s.closing.secondary_problems_asked:
            s.closing.secondary_problems_asked = True  # the facts directive carries the list
        else:
            return _goodbye("closing.goodbye_after_ticket")
    if not question and (
        s.closing.is_complete or s.closing.closing_turns >= limits.get("closing_llm_replies_max")
    ):
        return _goodbye("closing.goodbye")
    return free_reply()


def note_unconfirmed_phone(state: Any, rt: Any) -> None:
    """The call ended while a post-registration number waited for its read-back answer (a
    goodbye, a hang-up): the ticket gets it as an unconfirmed note, its contact stays. A
    number the ticket already carries (the hang-up net registered with it) needs no note."""
    from ...contract.locale import phrase
    from ...execute.ticket import append_ticket_note
    from ...understanding.rules.ticket import same_phone

    ctx = state.ticket.context
    if not state.ticket.ticket_id or ctx is None or not ctx.phone_pending:
        return
    pending, ctx.phone_pending = ctx.phone_pending, None
    if state.ticket.contact_phone and same_phone(pending, state.ticket.contact_phone):
        return
    noted = append_ticket_note(
        state,
        rt,
        phrase("ticket.details.phone_amend_unconfirmed", phone=pending),
        kind="unconfirmed",
    )
    rt.tracer.emit(
        "decision",
        intent="ticket_amend",
        action="phone_noted_unconfirmed" if noted else "note_failed",
    )


def _was_a_fault(s: Any) -> bool:
    """The call worked on a fault (the v2 Case), not news — a technician fits."""
    return bool(s.case.fault)


def _escalate(state: Any, rt: Any, rule: str, why: str) -> TurnPlan:
    """Reopen into the contact dialogue and ask its first question in this reply.

    It used to plan `Action(procedure_step, escalate)`, which nothing executes (execute
    raised „no executor"), and both reopen rules were gated on v1's `resolution.procedure`,
    so on a Case call „vis tiek neveikia" at the goodbye got „Geros dienos!" (wave 10, S3/S4).
    """
    from ...execute.ticket import request_ticket
    from .ticket import ticket_question_turn

    request_ticket(state, rt, why)
    _rule, words = ticket_question_turn(state, rt)
    say = (
        Say(kind="phrase", text=words, stage="ticket")
        if words
        else Say(kind="directive", stage="ticket")
    )
    return TurnPlan(owner="closing", rule=rule, say=say)


def _goodbye(rule: str) -> TurnPlan:
    """The farewell ENDS the call: the words and the hang-up are one plan (wave 1 —
    before, a goodbye-sounding reply was detected afterwards by the narrator)."""
    return TurnPlan(
        owner="closing",
        rule=rule,
        action=Action(type="close", name="keep", args={"complete": True}),
        say=Say(kind="phrase", key="identification.goodbye", stage=STAGE),
    )


def maybe_finish(state: Any, rt: Any, user_input: str | None) -> None:
    """In the closing stage, decide whether to end the call. The case is already
    closed; the agent offered "ar dar kuo nors padėti?". If the caller says a
    goodbye / "no", or we have lingered a second closing turn, set is_complete so
    the transport hangs up — no endless goodbyes."""
    if not state.closing.case_closed or state.closing.is_complete:
        return
    reading = _reading(state, rt, user_input)
    goodbye = reading is not None and (reading.kind == _K.FAREWELL or reading.has("goodbye"))
    _finish(state, rt, goodbye)


def _finish(state: Any, rt: Any, goodbye: bool) -> None:
    s = state
    if not s.closing.case_closed or s.closing.is_complete:
        return
    s.closing.closing_turns += 1
    if goodbye or s.closing.closing_turns >= limits.get("closing_max_turns"):
        hang_up(state, rt)


def maybe_close_inform(state: Any, rt: Any, user_input: str | None) -> None:
    """Deterministic close for INFORM mode (mass outage, billing, or any verdict with
    NO troubleshooting strategy to walk). Once the caller has been informed and
    signals they are done — a goodbye or a plain 'no more questions' — the engine
    closes the call ITSELF and ends it on one farewell.

    Without this, closing depended on the model calling close_case, which it did not:
    the caller said goodbye repeatedly, the call stayed open, and the diagnosis node
    re-narrated the outage every turn (observed: 'repeats the fault')."""
    if not user_input or not _inform_close_due(state):
        return
    from .head import free_reading

    if free_reading(state, rt, user_input).kind == _K.FAREWELL:
        _close_inform(state, rt)


def _inform_close_due(state: Any) -> bool:
    """The business is done and the call informs: a goodbye may close it."""
    s = state
    if s.closing.case_closed or not s.identity.customer_id:
        return False
    # Farewell may close the INFORM call only after the BUSINESS is done: the identification
    # ladder finished AND the news actually delivered (a garbled mid-ladder "Ne, mano vardas
    # Tomas…" must not hang up before the caller hears the news). An OUTAGE report counts as
    # the news told.
    if (
        state.identity.result_pending
        or state.ticket.stage
        or not (state.diagnosis.news_delivered or s.diagnosis.outage_reported)
        # A fault the Case is still fixing — or has summed up for a technician — is not news
        # (this close must not beat the registration the Case starts in the same turn).
        or s.case.in_progress
        or s.case.summarised
    ):
        return False
    # INFORM mode: an outage was flagged, OR identified + diagnosed with no resolution strategy
    # to walk (active_outage, billing_suspended, generic inform).
    return bool(s.diagnosis.outage_reported or s.diagnosis.verdicts)


def _close_inform(state: Any, rt: Any) -> None:
    s = state
    reason = (s.diagnosis.verdicts.get("network") or {}).get("reason")
    why = (
        "outage"
        if (s.diagnosis.outage_reported or verdict_flag(reason, "inform") == "outage")
        else "inform"
    )
    close_call(state, rt, why, complete=True)  # they said goodbye — end on ONE farewell
    rt.tracer.emit("decision", intent="inform_close", action="close", to=s.closing.closed_reason)


def _expectation(state: Any, rt: Any) -> Expectation:
    return Expectation(
        question_id="closing_turn",
        expects="open",
        # „Ar dar kuo galiu padėti?" — the readers tell a „ne" to it from a broken line.
        anchor=state.dialog.last_question or "",
        irreversible=[_K.FAREWELL],
        use_llm=False,
    )


QUESTIONS = [
    Question(
        id="closing_turn",
        owner="closing",
        mixed=_on_mixed,
        standing=True,
        is_open=lambda s: bool(s.closing.case_closed),
        expectation=_expectation,
        handlers={
            _K.YES: _on_other,
            _K.NO: _on_no,
            _K.VALUE: _on_other,
            _K.QUESTION: _on_question,
            _K.REFUSAL: _on_other,
            _K.FAREWELL: _on_goodbye,
            _K.OTHER_ANSWER: _on_unread,
            _K.UNCLEAR: _on_unclear,
        },
        replaces_perception=False,
        lazy=True,
    )
]
