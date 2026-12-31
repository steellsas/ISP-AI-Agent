"""The number and the hours to call, said before anyone asked (contract 6.7, 6.8).

„Skambinkite kitu numeriu 868…" in the middle of a fix is kept in `state.ticket.noted` and the
registration starts from it: the number is read back instead of asked for, the hours are not asked
again. The latest value stands.

Closers of the noted values: the registration takes them (`begin`), another address or a call
reopened after "solved" drops what was said before it (`forget`), a finished registration drops
the rest (`execute/ticket.py`), a hang-up puts them on its ticket (`call_record/finalizer.py`).
A registration given up for the fix hands its number back (`keep_pending`).
"""

from __future__ import annotations

from typing import Any

from ...understanding import aside
from ..asked import caller_turn


def takes(state: Any) -> tuple[str, ...]:
    """A number is an aside until the contact questions are asked: they read it themselves."""
    s = state
    if s.ticket.stage or s.ticket.ticket_id or s.closing.is_complete:
        return ()
    if s.closing.case_closed and s.closing.closed_reason != "resolved":
        return ()
    return (aside.NUMBER,)


def note(state: Any, rt: Any) -> None:
    """This turn's number, and the hours said with it."""
    from ...understanding.rules.ticket import clear_hours

    said = next((a for a in state.turn.asides if a["kind"] == aside.NUMBER), None)
    if said is None:
        return
    noted, turn = state.ticket.noted, caller_turn(state)
    noted.phone, noted.other = said["value"] or None, not said["value"]
    noted.phone_turn = turn
    note_hours(state, rt, clear_hours(said["quote"]))
    rt.tracer.emit("decision", intent="contact_note", action="noted", other=noted.other)


def note_hours(state: Any, rt: Any, hours: str) -> None:
    if not hours:
        return
    state.ticket.noted.hours = hours
    state.ticket.noted.hours_turn = caller_turn(state)
    rt.tracer.emit("decision", intent="contact_note", action="hours_noted")


def words(state: Any) -> str | None:
    """„Užsirašiau numerį." — unless the registration that starts now reads it back."""
    from ...contract.locale import phrase

    if state.ticket.stage or not any(a["kind"] == aside.NUMBER for a in state.turn.asides):
        return None
    return phrase("react.other_number" if state.ticket.noted.other else "react.number")


def begin(state: Any) -> None:
    """The contact dialogue opens: the noted number is the one read back."""
    from ...execute.ticket import caller_id
    from ...understanding.rules.ticket import same_phone

    noted, ctx = state.ticket.noted, state.ticket.context
    if noted.phone:
        ctx.phone_pending, ctx.ask_phone_confirm = noted.phone, True
        ctx.phone_offer = same_phone(noted.phone, caller_id(state))
    ctx.ask_other_phone = noted.other and not noted.phone
    noted.phone, noted.other = None, False


def keep_pending(state: Any) -> None:
    """Back to the fix: the number they gave is not asked for a second time."""
    from ...execute.ticket import NO_NUMBER, caller_id
    from ...understanding.rules.ticket import same_phone

    t = state.ticket
    ctx = t.context
    given = (ctx.phone_pending if ctx else None) or t.contact_phone
    if given and given != NO_NUMBER and not same_phone(given, caller_id(state)):
        t.noted.phone, t.noted.other = given, False
        t.noted.phone_turn = caller_turn(state)
    t.contact_phone = None


def forget(state: Any, before: int | None = None) -> None:
    """What was said before is about the call as it was; the same sentence's stays. `before`: how
    many of the caller's sentences came before the one that changed it (this one)."""
    noted = state.ticket.noted
    before = caller_turn(state) - 1 if before is None else before
    if noted.phone_turn <= before:
        noted.phone, noted.other, noted.phone_turn = None, False, -1
    if noted.hours_turn <= before:
        noted.hours, noted.hours_turn = None, -1
