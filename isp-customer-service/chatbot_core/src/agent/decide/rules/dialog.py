"""Dialog rules that belong to no stage (§5 rows 1, 4, 6, 7, 11, 18, 19, 20)."""

from __future__ import annotations

from typing import Any

from ..plan import Action, Say, TurnPlan


def stuck_backstop(state: Any) -> tuple[str, bool] | None:
    """Deterministic escalation (text, should_close) once the prompt-level nudge has
    failed (§5 row 18): at 3 offer the account code, at 4 close — with the
    registration an identified caller was promised (F-5). None below that."""
    from ...contract.locale import phrase

    n = state.dialog.stuck_count
    asking = state.case.awaiting and not state.ticket.stage  # a Case question, capped there
    if state.identity.customer_id and (getattr(state.case, "in_progress", False) or asking):
        # Ši kopėčia yra IDENTIFIKACIJOS taktika: abonento kodas identifikuotam klientui vedimo
        # viduryje yra nesąmonė, o „užregistruosiu ir geros dienos" praleidžia išvadą. Pasimetusį
        # klientą sprendimo viduryje perima Case: jis pasako, ką padarėm, ir registruoja (7f banga,
        # gyvai 2026-10-02 DHCP skambutis baigėsi kaip tik taip).
        return None
    if not state.identity.customer_id and not state.intake.problem_type:
        # The problem gate leads: no address was asked yet, so an account code goes nowhere and
        # „nepavyksta rasti sutarties" is untrue. The gate ends the call on its own limit
        # (`problem_gate_max_turns` → `no_problem_goodbye`).
        return None
    if n >= 4:
        if state.identity.customer_id:
            from ...closing import stuck_reason
            from ...ticket_types import cause_of, for_call, group

            kind = state.ticket.request_type or for_call(cause_of(state), stuck_reason(state))
            review = group(kind) == "perziura"
            return (
                phrase("system.stuck_register" if review else "system.stuck_register_decided"),
                True,
            )
        return (phrase("system.stuck_unidentified_close"), True)
    if n >= 3:
        return (phrase("system.stuck_offer_code"), False)
    return None


def greeting(state: Any, rt: Any) -> TurnPlan | None:
    """The first turn has no caller words: the fixed opening line, with the caller's
    number looked up while it plays."""
    from ...contract.locale import phrase

    if state.turn.user_input is not None or state.dialog.turn_count != 0:
        return None
    state.dialog.turn_count += 1  # the opening line is the call's first turn
    return TurnPlan(
        owner="intake",
        rule="dialog.greeting",
        action=Action(type="tool", name="preflight_phone"),
        say=Say(
            kind="phrase",
            key="system.greeting",
            vars={"company_name": rt.config.company_name},
            stage="intake",
            remember_question=False,
            required=phrase("system.ai_disclosure"),
        ),
    )


def unheard(state: Any, rt: Any) -> TurnPlan | None:
    """„Taip" over a reply cut before its question: the words the caller did not hear are said, the
    question stays out and its own limits are not spent."""
    from ..asked import keep_asking

    if not state.turn.unheard_answer:
        return None
    asked = state.dialog.asked
    keep_asking(state)
    state.voice.unheard_question = state.voice.undelivered_tail = None  # said now
    rt.tracer.emit("decision", intent="unheard", action="ask_again", question=asked.id)
    return TurnPlan(
        owner="ticket" if asked.owner == "ticket" else "identification",
        rule="dialog.unheard",
        say=Say(
            kind="phrase",
            text=asked.again,
            stage="diagnosis" if state.identity.customer_id else "intake",
        ),
    )


# Whose questions wait here; the end, the wrap-up and the Case have their own waiting.
_WAITS = ("ticket", "identify", "person")


def wait(state: Any, rt: Any) -> TurnPlan | None:
    """„Palaukit, paieškosiu numerio" to a contact or identification question: „Gerai,
    palauksiu.", and the question stays out unanswered. Past `step_doing_max` such turns in a row
    the question's own rule takes the turn (asked again, up to its limit)."""
    from ...contract import limits
    from ...contract.locale import phrase
    from ...understanding import guard
    from ...understanding.contracts import AnswerKind, Reading
    from ..asked import layer_out
    from ..dispatch import may_read, read_quiet

    asked = layer_out(state)
    heard = (state.turn.user_input or "").strip()
    if asked is None or asked.owner not in _WAITS or state.closing.case_closed:
        return None
    if not guard.waits(heard) or not may_read(state, asked.id):
        return None
    raw = state.turn.reading or {}
    if raw.get("question_id") == asked.id and raw.get("utterance") == heard:
        reading = Reading.model_validate({k: v for k, v in raw.items() if k != "consumed"})
    else:
        reading = read_quiet(state, rt, asked.id, heard)
    if reading.has("code_wait"):
        return None  # the code question has its own „palaukit, ieškau"
    # „Palaukit" is nobody's name
    as_value = reading.kind == AnswerKind.VALUE and guard.waits(reading.value)
    if reading.kind != AnswerKind.UNCLEAR and not as_value:
        return None  # the reading found an answer in the same words
    if state.case.doing_turns >= limits.get("step_doing_max"):
        rt.tracer.emit("decision", intent="wait", action="cap", question=asked.id)
        return None
    state.case.doing_turns += 1
    state.turn.step_doing = True  # the reply said again is no loop
    rt.tracer.emit("decision", intent="wait", action="wait", question=asked.id)
    first = state.case.doing_turns == 1
    return TurnPlan(
        owner="ticket" if asked.owner == "ticket" else "identification",
        rule="dialog.wait",
        say=Say(
            kind="phrase",
            text=phrase("case.wait_doing" if first else "case.wait_still"),
            stage="intake",
            remember_question=False,
        ),
    )
