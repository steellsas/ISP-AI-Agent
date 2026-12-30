"""Open-ticket rules (D-12) — a repeat call is a note on the ticket, never a duplicate.

When the identified customer's problem already has an open ticket, the call is not
diagnosed again and no new ticket is made: what the caller says goes onto that ticket as
a repeat-call note (just checking, or nobody came), and they hear its status. A different
problem takes the normal path.
"""

from __future__ import annotations

from typing import Any


def told_ticket(state: Any) -> dict[str, Any] | None:
    """The ticket the caller is being told about: the one the call's note went on."""
    tid = state.closing.appended_ticket_id
    for ticket in state.identity.open_tickets or []:
        if ticket.get("ticket_id") == tid:
            return ticket
    return same_problem_ticket(state)


def same_problem_ticket(state: Any) -> dict[str, Any] | None:
    """The open ticket for the problem this caller reports, or None."""
    return next(iter(_same_problem(state)), None)


def _same_problem(state: Any) -> list[dict[str, Any]]:
    problem = state.intake.problem_type
    if not problem:
        return []
    return [t for t in state.identity.open_tickets or [] if t.get("problem_type") == problem]


def _is_review(ticket: dict[str, Any]) -> bool:
    from ...contract.registration import REVIEW
    from ...ticket_types import group

    return group(ticket.get("ticket_type")) == REVIEW


def note_kind(state: Any) -> str:
    """What the repeat call is: nobody came (said in the last three sentences), or the caller is
    checking on it."""
    recent = len(state.intake.heard_utterances) - 3
    if any(i >= recent for i in state.intake.nobody_came_at):
        return "nobody_came"
    return "just_checking"


def add_to_open_ticket(state: Any, rt: Any, text: str, ticket_type: str | None) -> bool:
    """A registration for a problem that already has an open ticket: its text goes onto that
    ticket. True when it did — then nothing new is registered. A technician's registration never
    goes onto a review: nobody would be sent."""
    from ...ticket_types import group

    tickets = _same_problem(state)
    if group(ticket_type) == "meistras":
        tickets = [t for t in tickets if not _is_review(t)]
    if not tickets:
        return False
    ticket = tickets[0]
    tid = ticket.get("ticket_id")
    try:
        result = rt.tools.run(
            state,
            rt,
            "append_ticket_note",
            {"ticket_id": tid, "note": text, "kind": "new_info"},
            reason="register_on_open_ticket",
            apply=False,
        )
    except Exception as e:  # pragma: no cover - then it is registered as a new one
        from ...trace import trace_note

        trace_note(rt.tracer, state, "register_ticket", str(e), level="error")
        return False
    if not result.data.get("success"):
        return False
    state.closing.appended_ticket_id = tid
    # The call has its ticket: a later number or goodbye finds it as after a new registration.
    state.ticket.ticket_id, state.ticket.ticket_type = tid, ticket.get("ticket_type")
    rt.tracer.emit("decision", intent="register_ticket", action="append", key=tid)
    return True


def tell_open_review(state: Any, rt: Any) -> None:
    """A technician's ticket was made while a review of the same problem is open: the colleague
    reads its number there."""
    from ...contract.locale import phrase
    from ...ticket_types import group

    review = next((t for t in _same_problem(state) if _is_review(t)), None)
    if review is None or group(state.ticket.ticket_type) != "meistras":
        return
    note = phrase("ticket.details.technician_ticket", ticket=state.ticket.ticket_id)
    try:
        rt.tools.run(
            state,
            rt,
            "append_ticket_note",
            {"ticket_id": review.get("ticket_id"), "note": note, "kind": "new_info"},
            reason="technician_on_open_review",
            apply=False,
        )
    except Exception as e:  # pragma: no cover - the technician's ticket stands without the note
        from ...trace import trace_note

        trace_note(rt.tracer, state, "register_ticket", str(e), level="warn")


def repeat_call(state: Any, rt: Any, ticket: dict[str, Any] | None = None) -> None:
    """Note the repeat call on the open ticket and answer with its status."""
    ticket = ticket or same_problem_ticket(state) or {}
    tid = ticket.get("ticket_id")
    kind = note_kind(state)
    said = " / ".join(state.intake.heard_utterances[-3:]) or state.intake.problem_type or ""
    try:
        rt.tools.run(
            state,
            rt,
            "append_ticket_note",
            {"ticket_id": tid, "note": said, "kind": kind},
            reason="repeat_call",
            apply=False,
        )
    except Exception as e:  # pragma: no cover - a failed note must not break the answer
        from ...trace import trace_note

        trace_note(rt.tracer, state, "repeat_call", str(e), level="error")
    state.closing.appended_ticket_id = tid
    state.diagnosis.verdicts["network"] = {"reason": "open_ticket_exists", "skipped": True}
    rt.tracer.emit("verdict", reason="open_ticket_exists", source="open_tickets")
    rt.tracer.emit("decision", intent="repeat_call", action="append", key=tid, value=kind)
