"""Identification helpers around the identify phase (D-23): the identity reopen after an
address change, the problem gate's entry (`problem_gate.py`; intake, before the phase takes the
call), the account
code and spelling readers' legacy names (the readers live in `understanding/rules/identify.py`),
the unserved city and the commit from the slots. The caller's words reach the slots through
agent/perceive."""

from __future__ import annotations

import logging
from typing import Any

from ...trace import trace_note
from ...understanding.rules.identify import has_code_prefix as has_code_prefix
from ...understanding.rules.identify import place_only
from ...understanding.rules.identify import read_account_code as _read_account_code  # noqa: F401
from ...understanding.rules.identify import spell_prefix as _spell_prefix  # noqa: F401
from ...understanding.rules.identify import unserved_city as unserved_city

logger = logging.getLogger(__name__)


def reopen_identification(state: Any, rt: Any, user_input: str) -> None:
    """The caller corrected the address AFTER identification — drop the identity and
    every per-account conclusion; keep only the conversation. The router sends the
    next turn back to address_validation (customer_id is None again)."""
    s = state
    trace_note(
        rt.tracer,
        state,
        "reopen_identity",
        f"caller says a DIFFERENT address; dropping {s.identity.customer_id}",
        level="warn",
    )
    s.identity.customer_id = None
    s.identity.customer_name = None
    s.identity.customer_address = None
    s.identity.service_profile = None
    s.identity.open_tickets = []
    s.identity.address_confirmed = False
    s.diagnosis.verdicts.clear()
    s.diagnosis.hypothesis = None
    s.diagnosis.failed_hypotheses.clear()
    s.diagnosis.rejected_hypotheses.clear()
    s.diagnosis.pivoted_from = None
    s.diagnosis.outage_reported = False
    # Ledger + its machinery (review 2026-08-07): the EVIDENCE belongs to the
    # dropped account — stale telemetry facts (the old verdict!) must never
    # survive an address correction. The ticket dialogue, ask counters and
    # deviation streak reset with it; the thinker gets a clean slate too.
    s.diagnosis.evidence.clear()
    s.diagnosis.conflicts_settled.clear()
    # A-2R (live 2026-09-07): the background telemetry read belongs to the
    # DROPPED account — after reopen it kept flooding the cleared diagnosis/
    # hypothesis back in and the narrator drove the old analysis question.
    # Thrown away with everything else.
    state.turn.bg_diagnosis = None
    # B-wave registry: the whole dialogue restarts — no question survives.
    state.dialog.active_question = None
    # A-2R follow-up (Andrius 2026-09-07): on an address change EVERYTHING
    # restarts — only the caller's name and the problem survive (plus the
    # caller's own story: it describes the REAL place). The old phone
    # candidate is not offered again (the ladder would re-offer the dropped
    # address), and the identification counters and the account-code mode
    # return to a clean slate.
    s.identity.phone_candidate = None
    s.identity.held_outage = None  # it belonged to the dropped candidate
    # Whose contract it was is about the dropped one. What this turn or the sentence with the new
    # address says („ne, dėl mamos, Tilžės 60") is about the new one.
    from ...perceive.caller import stated_relation

    s.identity.caller_relation = "unknown" if s.identity.caller_name else None
    s.identity.stated_relation = state.turn.stated_relation_reading or stated_relation(user_input)
    s.identity.holder_clarify_open = False
    s.identity.holder_clarify_asked = False
    s.identity.holder_clarify_deferred = 0
    state.identity.suggested_city = None
    # The fault, its solution, the step and every fact belong to the dropped address: a new
    # Case, so a field added later cannot stay behind either.
    from ...graph_v2.state import CaseState, ClosingState

    state.case = CaseState()
    state.turn.ladder_heard = None
    state.dialog.awaiting = None
    state.dialog.awaiting_turns = 0
    from ...intake_story import leave_address

    before_the_change = leave_address(state, user_input)
    _forget_line_actions(state)
    state.diagnosis.evidence_ask_counts.clear()
    state.diagnosis.pending_evidence_key = None
    state.diagnosis.contradiction = None
    state.turn.side_topic_active = False
    state.dialog.side_topic_streak = 0
    state.ticket.stage = None
    state.ticket.context = None
    from . import contact_note

    state.ticket.contact_phone = state.ticket.contact_hours = None
    contact_note.forget(state, before_the_change)
    # Why the dropped address was being registered, and the note on its open ticket.
    state.ticket.reason = None
    state.ticket.failed = False
    state.ticket.contacts_from = None
    # A request registered for the dropped account would keep the new line unchecked.
    state.ticket.request_type = None
    state.ticket.request_note = None
    # The news dialogue (a debt dispute, an offer to register, the wrap-up counts) was about the
    # dropped address; only the end-of-call question about other problems was asked for the call.
    state.closing = ClosingState(secondary_problems_asked=state.closing.secondary_problems_asked)
    state.resolution.bridge_offered = False
    state.resolution.drive_disabled = False
    state.resolution.drive_repeats = 0
    state.diagnosis.findings_announced = False
    state.diagnosis.pending_announcement = ""
    state.resolution.escalate_clarify_asked = False
    state.resolution.escalate_clarify_due = False
    state.ticket.resume_fix_note = False
    state.diagnosis.facts_recap_state = ""
    state.diagnosis.refute_confirmed = False
    state.turn.done_report_key = None
    state.resolution.bridge_plug_reported = False
    state.resolution.bridge_fail_stage = 0
    state.ticket.bridge_fail_note = None
    state.diagnosis.revived_evidence_keys = []
    from ...slots import ClientProfileState

    s.identity.profile = ClientProfileState()
    state.turn.db_address_note = None
    state.diagnosis.news_delivered = False  # a new address may carry different news
    state.identity.result_pending = False
    if state.dialog.person.stage:
        # Asked for a person about the dropped address: asked why once the new one is found.
        state.dialog.person.stage, state.dialog.person.due = "", state.dialog.person.kind
    state.dialog.end_confirm_pending = False
    state.dialog.end_ticket_offer = False
    state.dialog.resume_hold_due = False
    state.resolution.bridge_bound = False  # a different account starts clean
    # Re-extract address parts from THIS utterance (the correction often carries
    # the new address: "ne, skambinu dėl Dainų 5").
    from ...perceive.slots import prefill_slots_from_text

    prefill_slots_from_text(state, rt, user_input)
    state.turn.reopen_note = True
    # D-23: the identify phase starts over for the new address (it was said now, in the
    # phase — no note to confirm, no counts carried over).
    from ...graph_v2.state import IdentifyState

    state.identify = IdentifyState(active=True)


def _forget_line_actions(state: Any) -> None:
    """The „once per call" guards protect ONE customer's line: what ran on the dropped one does
    not use up the new customer's bind or port reset."""
    from ...contract import tools as manifests

    for name in list(state.tools.calls):
        spec = manifests.manifest(name)
        if spec is not None and spec.capability in ("action", "simulate"):
            state.tools.calls.pop(name)
            state.tools.last_at.pop(name, None)


def _problem_gate_reply(state: Any, rt: Any, s: Any, user_input: str) -> str | None:
    """The problem gate (intake, before identification): read through the understanding layer
    (`problem_gate.py`)."""
    from .problem_gate import gate_reply

    return gate_reply(state, rt, user_input)


def _speak_code(code: str) -> str:
    """TTS-friendly form of the code for confirmation: "AB-10104" -> "A B 1 0 1 0 4"."""
    digits = "".join(ch for ch in code if ch.isdigit())
    return "A B " + " ".join(digits)


def _street_by_prefix_and_garble(
    state: Any, rt: Any, prefix: str, garble: str | None
) -> str | None:
    """The letters as a FUZZY FILTER (Andrius 2026-09-10): the registry is
    narrowed to streets starting with the spelled prefix, and the HEARD
    garble is fuzzy-matched inside that small subset with a LOWERED bar —
    letter + garble together beat either alone. Without a garble, the
    shortest prefix match wins (the caller spelled the name itself)."""
    from ...evidence import _fold
    from ...perceive.nlu import street_match_score

    streets = rt.tools.address_registry().streets
    want = _fold(prefix)
    subset = [st for st in streets if _fold(st).startswith(want)]
    if not subset:
        return None
    if garble:
        best = max(subset, key=lambda st: street_match_score(garble, st))
        if street_match_score(garble, best) >= 0.4:
            return best
    return min(subset, key=len)


def find_by_code(state: Any, rt: Any, code: str) -> dict | None:
    """find_customer(account_code): the customer's primary address becomes the candidate
    offered to the caller (`identity.phone_candidate`); None when the code is not in the DB."""
    try:
        res = rt.tools.run(
            state, rt, "find_customer", {"account_code": code}, reason="account_code", apply=False
        ).data
    except Exception:
        res = {}
    if not res.get("success"):
        rt.tracer.emit("decision", intent="account_code", action="not_found", value=code)
        return None
    addresses = res.get("addresses") or []
    primary = next((a for a in addresses if a.get("is_primary")), addresses[0] if addresses else {})
    state.identity.phone_candidate = {
        "customer_id": res.get("customer_id"),
        "name": res.get("name"),
        "address": primary.get("full_address"),
        "city": primary.get("city"),
        "street": primary.get("street"),
        "house": primary.get("house_number"),
        "apartment": primary.get("apartment_number"),
    }
    rt.tracer.emit("decision", intent="account_code", action="found", value=code)
    return state.identity.phone_candidate


def _place_only(state: Any, rt: Any, s: Any, text: str | None) -> dict | None:
    """The turn names only WHERE (the legacy path's form of `identify.place_only`)."""
    reading = state.turn.address_reading or {}
    try:
        localities = rt.tools.address_registry().localities
    except Exception:  # pragma: no cover - a registry that did not load reads no place
        localities = []
    return place_only(text, bool(reading.get("street")), localities)


def engine_resolve_from_slots(state, rt) -> bool:
    """Deterministic identification commit from clearly-heard slots: the ENGINE
    calls resolve_address (+ the silent diagnose) itself — no LLM tool-call
    hesitancy, no confirm-round relapse. True when a customer committed."""
    from ...execute.diagnosis import ensure_diagnosed

    p = state.identity.profile
    args: dict[str, str] = {
        "street": str(p.street.value),
        "house_number": str(p.house.value),
    }
    if p.apartment.value:
        args["apartment_number"] = str(p.apartment.value)
    if p.city.value:
        args["city"] = str(p.city.value)
    try:
        rt.tools.run(state, rt, "resolve_address", args, reason="resolve_from_slots")
    except Exception as e:  # pragma: no cover - best-effort
        trace_note(rt.tracer, state, "engine_resolve", str(e), level="error")
        return False
    if not state.identity.customer_id:
        return False
    release_held_outage(state, rt)
    # B-wave registry: the identification question (address/code) got its
    # answer — a contract committed; the next question (the name) is
    # registered by its own owner.
    from ...decide.question import clear_owner as _q_clear_owner

    _q_clear_owner(state, rt, "ident")
    ensure_diagnosed(state, rt)
    return True


def release_held_outage(state: Any, rt: Any) -> None:
    """The identity just committed: the outage held for the phone candidate is released
    when this IS that customer, and discarded when the caller turned out to be calling
    about another address (D-09)."""
    held = state.identity.held_outage
    if not held:
        return
    if held.get("customer_id") == state.identity.customer_id:
        rt.tracer.emit("held_outage", action="released", street=held.get("street"))
        return
    state.identity.held_outage = None
    rt.tracer.emit("held_outage", action="discarded", street=held.get("street"))


def forget_heard_numbers(state: Any, rt: Any) -> None:
    """The caller said we heard their address wrong. The numbers they said in the same
    breath replace what we had („ne, butas 25" changes only the flat); with none, the
    house and flat are dropped so the next dictation is read fresh (the street usually
    stays right)."""
    from ...slots import Slot, SlotStatus

    p = state.identity.profile
    read = state.turn.address_reading or {}
    house, flat = read.get("house"), read.get("apartment")
    if house or flat:
        if house:
            p.house = Slot()
            p.house.propose(house, 0.9, SlotStatus.HEARD)
            if not flat:
                p.apartment = Slot()
        if flat:
            p.apartment = Slot()
            p.apartment.propose(flat, 0.9, SlotStatus.HEARD)
    else:
        p.house = Slot()
        p.apartment = Slot()
        # The street stays, but as heard only: if it was the wrong part, the caller's new
        # dictation must be able to replace it.
        for name in ("city", "street"):
            value = getattr(p, name).value
            setattr(p, name, Slot())
            getattr(p, name).propose(value, 0.6, SlotStatus.HEARD)
    rt.tracer.emit(
        "decision", intent="address_heard", action="corrected", house=house, apartment=flat
    )
