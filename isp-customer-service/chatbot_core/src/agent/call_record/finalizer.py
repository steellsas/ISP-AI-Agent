"""The end of a call (D-14): the hang-up safety net and the contact record it leaves.

Every end path — hang-up, disconnect, TTL, shutdown, eval — runs `finalize` once. A call
that ends mid-procedure with a promised-but-missing ticket registers it from state
(nobody would follow up otherwise); then the outcome is derived from the final state
(`outcome.py`), and the record — outcome, review flag, intent, verdict, outage, ticket,
summary, transcript — is written to the conversations table. How the transport ended is
kept apart from the outcome (F-4).
"""

from __future__ import annotations

import contextlib
import logging

from ..contract.locale import phrase
from ..graph_v2.state import GraphState
from ..runtime import AgentRuntime
from ..trace import tools_called_this_session, trace_note

logger = logging.getLogger(__name__)


def finalize(state: GraphState, rt: AgentRuntime, transport_end: str | None = None) -> None:
    """Close the call once (idempotent): the hang-up net, the record, session_end.
    `transport_end` says how the call ended (client_closed, ws_disconnect, expired,
    server_shutdown, eval) — it never becomes the outcome."""
    if rt.ended.is_set():
        return
    rt.ended.set()
    # The call is over: its LLM budget is nobody's business any more (R-16). Kept out of the
    # try/except below on purpose — forgetting a counter cannot fail a call record.
    with contextlib.suppress(Exception):
        from ...services.llm.rate_limiter import forget_conversation

        forget_conversation(rt.session_id)
    settle_cut_call(state, rt)
    from ..decide.rules.closing import note_unconfirmed_phone

    note_unconfirmed_phone(state, rt)
    from .outcome import derive, outage_id

    record = derive(state, technical_error=_technical_error(rt.tracer))
    # Structured summary of the call, built DETERMINISTICALLY from state (Phase 3.10):
    # why they called, the cause + side, what ran, resolved?/ticket, who called.
    summary = build_call_summary(state, rt)
    summary.update(record.as_dict())
    rt.tracer.emit("call_summary", **summary)
    rt.tracer.emit(
        "session_end",
        outcome=record.outcome,
        transport_end=transport_end,
        needs_review=record.needs_review,
        customer_id=state.identity.customer_id,
        ticket_id=state.ticket.ticket_id,
        turn_count=state.dialog.turn_count,
        llm_calls=rt.llm_stats.total_calls,
        total_tokens=rt.llm_stats.total_tokens,
        total_cost=round(rt.llm_stats.total_cost, 5),
    )
    # Best-effort at the seam: a DB failure must never break call teardown.
    _persist_call_record(state, rt, summary, record, transport_end, outage_id(state))
    # Write a human-readable transcript next to the JSONL, if supported.
    export = getattr(rt.tracer, "export_txt", None)
    if callable(export):
        export()


def settle_cut_call(state: GraphState, rt: AgentRuntime, why: str = "hung_up") -> None:
    """The call is cut before its case closed (a hang-up, or the agent can no longer hear the
    caller): an agreed homework becomes a callback; a fault still being solved, or a
    technician already decided, is registered with the interruption on the record. `why` names
    the ticket's note on how it ended (`ticket.details.<why>`)."""
    from ..closing import close_call
    from ..executor_flow import register_ticket_from_state

    # Hang-up safety net (2026-08-05): the call ended MID-STRATEGY with no
    # ticket — the problem is not solved and nobody would follow up (observed
    # live: registration promised, caller hung up via the UI button, ticket
    # never created). Register from state with the interruption on the
    # record; contacts default to the caller-ID number. After-hours
    # philosophy: a human takes over through the ticket.
    s = state
    # F3 (live 2026-09-09): a hang-up ON the homework step means the
    # callback was agreed (or at least offered) — closing with a ticket
    # breaks the agreement (TKT registered over "as perskambinsiu").
    if (
        s.identity.customer_id
        and not s.ticket.ticket_id
        and not s.closing.case_closed
        # v2: the Case's homework has been told and waits for „tinka?" (wave 10, S5) —
        # without this a hang-up there registered a technician over the agreed callback.
        and s.case.awaiting == "later_agreed"
    ):
        close_call(state, rt, "callback")
        rt.tracer.emit("decision", intent="hangup_net", action="callback_close")
    if _cut_before_the_open_ticket(s):
        # Cut before the line was looked at: the open ticket was never spoken of, but the call
        # is about it — the note keeps it from being lost (D-12).
        from ..decide.rules.open_ticket import repeat_call

        repeat_call(state, rt)
        rt.tracer.emit("decision", intent="hangup_net", action="append")
    if (
        s.identity.customer_id
        and not s.ticket.ticket_id
        and not s.closing.case_closed
        # A registration already decided counts too: the unclear-fault ticket (TV) has a Case
        # fault but no solution, so `in_progress` alone missed a hang-up in its contact
        # questions — v1's procedure had covered it (v3 3c).
        and (s.case.in_progress or _registration_decided(s))
    ):
        # Andrius (2026-10-22): „išspręsta" only when the internet works AND the caller said
        # so — a resolved call is closed by the Case before it gets here. The line alone never
        # decides: until 2026-10-22 a recheck here read a field telemetry no longer has, and
        # every hang-up mid-fix was recorded as „resolved" with no ticket.
        # * a registration already decided → that ticket, with its own reason;
        # * still being solved → `nebaigtas`: a person reviews the call and phones back.
        decided = _registration_decided(s)
        rt.tracer.emit(
            "decision",
            intent="hangup_net",
            action="registration_decided" if decided else "unfinished",
        )
        _record_hang_up(state, rt, why)
        if not s.ticket.contact_phone:
            s.ticket.contact_phone = _pending_or_default(state)
        from ..contract.registration import mark
        from ..ticket_types import asks_hours

        if not decided:
            mark(s, "nebaigtas")
        elif not s.ticket.reason:
            # The reason said with the conclusion stands: hanging up does not make a review a
            # technician's visit.
            mark(s, s.case.facts.get("_escalate_why") or "padejo_rageli")
        s.ticket.contact_hours = s.ticket.contact_hours or s.ticket.noted.hours
        if asks_hours(s) and not s.ticket.contact_hours:
            s.ticket.contact_hours = phrase("ticket.default_hours")
        register_ticket_from_state(state, rt)
        if s.ticket.ticket_id:
            close_call(state, rt, "registered")
            rt.tracer.emit("decision", intent="hangup_net", action="register")


def _cut_before_the_open_ticket(s) -> bool:
    from ..decide.rules.open_ticket import same_problem_ticket

    return bool(
        s.identity.customer_id
        and not s.closing.case_closed
        and not s.closing.appended_ticket_id
        and not s.ticket.ticket_id
        and not s.ticket.stage
        and not s.case.fault
        and not s.diagnosis.verdicts.get("network")
        and same_problem_ticket(s)
    )


def _technical_error(tracer) -> bool:
    """A turn failed on a technical error (the voice turn fell over, an error-level note)."""
    import json
    from pathlib import Path

    path = getattr(tracer, "path", None)
    if not path:
        return False
    try:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if '"error"' not in line:
                continue
            e = json.loads(line)
            if e.get("type") == "error" and e.get("level", "error") == "error":
                return True
    except Exception:  # pragma: no cover - best-effort
        return False
    return False


def _persist_call_record(
    state: GraphState,
    rt: AgentRuntime,
    summary: dict,
    record,
    transport_end: str | None,
    outage: str | None,
) -> None:
    """Write the call's one row to the conversations table, keyed by session. Sourced
    entirely from state; never raises."""
    session_id = getattr(rt.tracer, "session_id", None)
    if not session_id:
        return  # NullTracer / no session id -> nothing to key the record on
    try:
        from datetime import timedelta

        from ..contract import limits
        from ..tools import save_call_record

        s = state
        retention = None
        if not s.identity.customer_id:
            # Privacy (D-14): the audio of an unidentified caller is kept only so long.
            days = limits.get("audio_retention_days_unidentified")
            retention = (rt.clock() + timedelta(days=days)).date().isoformat()
        save_call_record(
            session_id,
            customer_id=s.identity.customer_id,
            messages=s.messages,
            outcome=record.outcome,
            summary=summary,
            ticket_id=s.ticket.ticket_id or s.closing.appended_ticket_id,
            duration_seconds=int((rt.clock() - rt.started_at).total_seconds()),
            transport_end=transport_end,
            unidentified_reason=record.unidentified_reason,
            needs_review=record.needs_review,
            review_reason=record.review_reason,
            intent=s.intake.problem_type,
            verdict=(s.diagnosis.verdicts.get("network") or {}).get("reason"),
            address_confirmed=bool(s.identity.address_confirmed),
            outage_id=outage,
            audio_retention_until=retention,
        )
    except Exception as e:  # pragma: no cover - defensive
        trace_note(rt.tracer, state, "persist_call_record", f"failed: {e}", level="warn")


def build_call_summary(state: GraphState, rt: AgentRuntime) -> dict:
    """The call's outcome, derived from state — the single source for the record and
    (later) the ticket. No LLM, no new reasoning: it only reports what the engine knows.
    `actions` come from the tool_calls in this session's trace."""
    from ..execute.ticket import caller_id
    from . import history

    s = state
    net = s.diagnosis.verdicts.get("network") or {}
    h = s.diagnosis.hypothesis or {}
    cause = h.get("cause") or net.get("reason")
    return {
        "purpose": s.intake.problem_type,
        "customer_id": s.identity.customer_id,
        "address": s.identity.customer_address,
        "caller_name": s.identity.caller_name,
        "caller_relation": s.identity.caller_relation,
        "anamnesis": (
            {
                "raw": s.intake.anamnesis_raw,
                "when": s.intake.anamnesis_when,
                "trigger": s.intake.anamnesis_trigger,
            }
            if s.intake.anamnesis_raw
            else None
        ),
        "cause": cause,
        "side": net.get("side"),  # provider | customer | unclear
        "closed_reason": s.closing.closed_reason,  # resolved | outage | declined | registered | None
        "resolved": s.closing.closed_reason == "resolved",
        "ticket_id": s.ticket.ticket_id,
        "actions": tools_called_this_session(rt.tracer),
        # What they complained of, what was found and done, what helped, what stayed open
        # (`history.py`): the ticket's own record, when there is one.
        "contact_phone": s.ticket.contact_phone or s.ticket.noted.phone or caller_id(s),
        "istorija": (s.ticket.history or history.record(s)) if s.identity.customer_id else None,
        # F4 (Andrius 2026-08-20): a call that ended WITHOUT identification
        # records everything that was heard — the address may have changed
        # its name, the caller may not be the holder; a person reading the
        # record (or the caller phoning back) can pick the thread up.
        "identifikacija_nepavyko": (
            {
                "girdeta": list(s.intake.heard_utterances)[-6:],
                "gatve": s.identity.profile.street.value,
                "namas": s.identity.profile.house.value,
                "butas": s.identity.profile.apartment.value,
                "miestas": s.identity.profile.city.value,
                # D-23 variant A: whom to call back and what was written down.
                "telefonas": caller_id(s),
                "perskambinti": s.closing.unidentified_reason == "callback_requested",
                "pastabos": [
                    {"kind": n.kind, "part": n.part, "value": n.value, "status": n.status}
                    for n in s.notes.items
                ],
            }
            if not s.identity.customer_id
            and (
                s.intake.problem_type
                or s.closing.unidentified_reason == "callback_requested"
                or s.notes.items
            )
            else None
        ),
    }


def _pending_or_default(state) -> str:
    """The contact for a ticket registered on a hang-up: the number the caller dictated (still
    waiting for its read-back, or noted before the contact questions) beats the caller ID; with neither, the ticket says there is none
    (#80: never "unknown")."""
    from ..execute.ticket import NO_NUMBER, caller_id

    ctx = state.ticket.context
    said = (ctx.phone_pending if ctx else None) or state.ticket.noted.phone
    return said or caller_id(state) or NO_NUMBER


def _registration_decided(s) -> bool:
    """A technician is already the call's outcome — the hang-up only cut the contact questions."""
    from ..decide.rules.head import case_owes_ticket

    return bool(
        case_owes_ticket(s)
        or (s.ticket.stage and not s.ticket.ticket_id)
        or s.resolution.bridge_bound
    )


def _record_hang_up(state, rt, why: str = "hung_up") -> None:
    """What the ticket must say about a call that ended with the receiver put down (Andrius,
    2026-10-09): what had been done until then, and when and where the call broke off."""
    import datetime

    s = state
    if s.case.fault and not s.case.summary:
        # The summary is said before a registration; a hang-up before it leaves the ticket
        # without „what was done" — build it from the same source the caller would have heard.
        from ..contract import cards
        from ..decide.rules.case_rule import _summary_words
        from ..ledger import facts_of

        told = _summary_words(state, cards.card(s.case.fault), facts_of(state))
        if told:
            s.case.summary = told
    when = datetime.datetime.now().strftime("%H:%M")
    where = phrase(f"phase.{s.dialog.phase}") if s.dialog.phase else phrase("phase.investigate")
    s.case.facts["_hangup_note"] = phrase(f"ticket.details.{why}", time=when, phase=where).strip()
    trace_note(rt.tracer, state, "hangup_net", f"ticket: {why} {when} in {s.dialog.phase}")
