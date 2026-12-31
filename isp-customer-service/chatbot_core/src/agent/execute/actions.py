"""Plan actions — each action name maps to the engine code that performs it.

An action may return words (an engine-composed reply, e.g. the ticket dialogue's first
question); the plan's say decides whether they are spoken.
"""

from __future__ import annotations

from typing import Any


def run_action(state: Any, rt: Any, plan: Any) -> str | None:
    action = plan.action
    if action.type == "none":
        return None
    if action.type == "close":
        from ..closing import close_call

        close_call(state, rt, action.name or "declined", **action.args)
        if action.name == "stuck" and state.ticket.failed:
            from ..contract.locale import phrase
            from .ticket import failed_words

            return f"{failed_words(state)} {phrase('identification.goodbye')}"
        return None
    if action.type == "tool" and action.name == "preflight_phone":
        from .identification import preflight_phone

        preflight_phone(state, rt)
        return None
    if action.type == "tool":
        # Wave 3: the Case plans a tool by NAME — a probe to read the line, an engine
        # action (a bind), or the demo's reflection of what the caller just did. It goes
        # through the one gateway like every other call, so the manifest's guards,
        # timeout and failure plan all apply.
        result = rt.tools.run(
            state,
            rt,
            action.name,
            {"customer_id": state.identity.customer_id, **action.args},
            reason=plan.rule,
        )
        ok = not result.gated and not result.data.get("fallback")
        state.turn.tool_ok[action.name] = ok and result.data.get("success") is not False
        return None
    if action.type == "register_ticket" and action.name == "auto":
        from ..contract.registration import mark
        from ..executor_flow import register_ticket_from_state

        mark(state, "musu_tinklo_gedimas")
        register_ticket_from_state(state, rt)  # the inform news promises it
        return None
    if action.type == "register_ticket":
        from .ticket import finish_ticket_dialogue

        return finish_ticket_dialogue(state, rt)
    if action.type == "append_ticket":
        from .ticket import append_ticket_note

        noted = append_ticket_note(state, rt, action.args.get("note", ""))
        rt.tracer.emit(
            "decision", intent="ticket_amend", action="phone_noted" if noted else "note_failed"
        )
        return None
    raise ValueError(f"no executor for action {action.type}:{action.name}")
