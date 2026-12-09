"""Closing rules read from the text — the legacy path (`UNDERSTANDING=legacy`), unchanged in
reading until N4. The layer path and the shared mechanics are in `closing.py`."""

from __future__ import annotations

from typing import Any

from ...closing import reopen_call
from ...perceive.detectors import detect_farewell, detect_refuse_or_ticket, is_real_question
from ...understanding.rules.free import asks_anything_else, still_down
from ..plan import TurnPlan
from .closing import _close_inform, _escalate, _finish, _inform_close_due, _trailing, _was_a_fault


def plan(state: Any, rt: Any) -> TurnPlan | None:
    s = state
    user_input = s.turn.user_input
    # A ticket demand at the goodbye reopens the case (live 2026-08-13).
    if (
        user_input
        and detect_refuse_or_ticket(user_input) == "demand"
        and not s.ticket.ticket_id
        and _was_a_fault(s)
    ):
        reopen_call(state, rt, "ticket_demand")
        return _escalate(state, rt, "closing.ticket_demand_reopen")
    # A "still not working" at the goodbye contradicts a resolved close (live 2026-09-11).
    if (
        user_input
        and s.closing.closed_reason == "resolved"
        and not s.ticket.ticket_id
        and _was_a_fault(s)
        and still_down(user_input, asks_anything_else(s.dialog.last_question))
    ):
        reopen_call(state, rt, "still_down")
        return _escalate(state, rt, "closing.still_down_reopen")
    from .ticket_amend import plan as amend_plan

    amend = amend_plan(state, rt, user_input)
    if amend is not None:
        return amend
    maybe_finish(state, rt, user_input)
    return _trailing(state, is_real_question(user_input))


def maybe_finish(state: Any, rt: Any, user_input: str | None) -> None:
    _finish(state, rt, detect_farewell(user_input))


def maybe_close_inform(state: Any, rt: Any, user_input: str | None) -> None:
    if _inform_close_due(state) and detect_farewell(user_input):
        _close_inform(state, rt)
