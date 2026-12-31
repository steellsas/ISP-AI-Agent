"""The caller moved, or is going to (contract 2.1): noted for the ticket, no request of its own.

„Persikraustėme" is what the fault came after (the anamnesis); „kraustysiuos" is another thing the
ticket carries. A move with no fault named stays in the turn: it may be why they call, and then it
is a request (`rules/requests.py`)."""

from __future__ import annotations

from typing import Any

from ...understanding import aside


def takes(state: Any, text: str) -> tuple[str, ...]:
    from ...intents import problem_policy
    from ...perceive.detectors import names_a_fault

    s = state
    if s.dialog.person.stage or s.closing.case_closed or s.ticket.ticket_id:
        return ()
    problem = s.intake.problem_type
    fault = problem_policy(problem) == "solve" if problem else names_a_fault(text)
    return (aside.MOVED, aside.MOVING) if fault else ()


def note(state: Any, rt: Any) -> None:
    intake = state.intake
    for said in state.turn.asides:
        if said["kind"] == aside.MOVED:
            intake.anamnesis_trigger = "moving"
        elif said["kind"] == aside.MOVING:
            if any(x.get("type") == "relocation" for x in intake.secondary_problems):
                continue
            intake.secondary_problems.append(
                {
                    "type": "relocation",
                    "text": said["quote"].strip(" ,.!")[:120],
                    "turn": state.dialog.turn_count,
                }
            )
        else:
            continue
        rt.tracer.emit("decision", intent="moving_note", action=said["kind"])
