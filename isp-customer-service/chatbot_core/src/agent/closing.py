"""Ending a call — the ONE place the closing flags are written (wave 1b).

Every path that ends a case (the walker's terminals, the identification and ticket
policies, the inform wrap-up, the stuck ladder, the hang-up safety net, and every plan
carrying `Action(type="close")`) comes through `close_call`, so the reason is recorded
once, traced once, and cannot be half-set. Before this, twenty places wrote
`closing.case_closed = True` by hand and one of them could silently overwrite another's
reason (live: a farewell turned a resolved call into "registered").

`reason` is one of gate.CLOSE_REASONS. "keep" ends the CALL without re-deciding why it
ended (a farewell for an already closed case). "stuck" is the backstop's close: it keeps
the registration an identified caller was promised (F-5).
"""

from __future__ import annotations

from typing import Any


def close_call(state: Any, rt: Any, reason: str, complete: bool = False) -> None:
    """Close the case for `reason`; `complete` also hangs up (the words that go out with
    it ARE the goodbye)."""
    s = state
    if reason == "stuck":
        _close_stuck(state, rt)
    elif reason == "keep":
        s.closing.case_closed = True
    else:
        s.closing.case_closed = True
        s.closing.closed_reason = reason
    if complete:
        s.closing.is_complete = True
    rt.tracer.emit(
        "decision",
        intent="close",
        action=s.closing.closed_reason,
        value="complete" if s.closing.is_complete else "open",
    )


def reopen_call(state: Any, rt: Any, why: str) -> None:
    """Take a closed case back (a ticket demand or „vis tiek neveikia" at the goodbye): the
    call goes on, and the reason it had closed for no longer stands (v3 3b — the closing
    rules used to flip these flags themselves)."""
    from .decide import hypothesis
    from .decide.rules import clarify, contact_note

    s = state
    s.closing.case_closed = False
    s.closing.is_complete = False
    s.closing.closed_reason = None
    s.dialog.person.stage = ""
    contact_note.forget(s)  # said about the call as it was before the close
    clarify.close(s)  # the questions of before the close are over
    hypothesis.over(s, rt, "reopened")
    for mark in ("_result_how", "_result_said"):
        s.case.facts.pop(mark, None)
    rt.tracer.emit("decision", intent=why, action="reopen_at_closing")


def reopen_after_silence(state: Any, rt: Any, was_closed: bool) -> None:
    """The silence goodbye was a guess — the caller spoke over it (#82): the call goes on, the
    case as it was before the goodbye; a news call's wrap-up gets one more turn, not a new round."""
    from .decide.rules.wrap_handover import after_silence_goodbye

    s = state
    s.closing.is_complete = False
    s.closing.case_closed = was_closed
    after_silence_goodbye(s)
    rt.tracer.emit("decision", intent="closing_silence", action="reopened")


def hang_up(state: Any, rt: Any) -> None:
    """End the CALL on an already closed case (the transport hangs up)."""
    close_call(state, rt, "keep", complete=True)


def stuck_reason(s: Any) -> str:
    """Why a call the engine ends itself registers: what was already decided stands; else our own
    systems did not answer, or we could not understand each other."""
    from .decide.rules.head import case_owes_ticket

    decided = (
        s.ticket.reason
        if s.ticket.stage
        else s.case.facts.get("_escalate_why")
        if case_owes_ticket(s)
        else None
    )
    if decided:
        return decided
    down = (s.turn.tool_trouble or {}).get("fallback") == "end_call"
    return "sistemos_neatsako" if down else "nesusikalbame"


def _close_stuck(state: Any, rt: Any) -> None:
    """The stuck ladder's close: an identified caller gets the fault registered (it was
    promised), an unidentified one is recorded as stuck."""
    from .executor_flow import register_ticket_from_state

    s = state
    s.closing.case_closed = True
    if not s.identity.customer_id:
        s.closing.closed_reason = "declined"
        s.closing.unidentified_reason = "stuck"
        return
    from .contract.registration import mark

    mark(s, stuck_reason(s))
    register_ticket_from_state(s, rt)
    s.closing.closed_reason = "registered" if s.ticket.ticket_id else "declined"
