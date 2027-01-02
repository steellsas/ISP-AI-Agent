"""Ticket types (D-11): what a registered request is, and where it goes.

`knowledge/ticket_types.yaml` declares each type's department and priority; integration
maps them onto the real CRM.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

_PATH = Path(__file__).parent / "knowledge" / "ticket_types.yaml"


@lru_cache(maxsize=1)
def _catalog() -> dict[str, Any]:
    from .contract.loader import read_yaml

    data = read_yaml(_PATH) or {}
    types = data.get("ticket_types") if isinstance(data, dict) else None
    return types if isinstance(types, dict) else {}


def reload() -> None:
    _catalog.cache_clear()
    _by_verdict.cache_clear()


def known(ticket_type: str | None) -> bool:
    return bool(ticket_type) and ticket_type in _catalog()


def priority(ticket_type: str | None) -> str:
    return str((_catalog().get(ticket_type or "") or {}).get("priority") or "medium")


def department(ticket_type: str | None) -> str:
    return str((_catalog().get(ticket_type or "") or {}).get("department") or "")


def group(ticket_type: str | None) -> str:
    return str((_catalog().get(ticket_type or "") or {}).get("group") or "")


def for_call(cause: str | None, reason: str | None) -> str:
    """The ticket this call's fault registration becomes. Our own network fault is the network
    team's however the call ended; then the reason decides, when it names a type (what stayed
    unclear goes to a colleague's review, whatever the line showed); then the fault."""
    from .contract.registration import ticket_type

    by_fault = fault_type(cause)
    if by_fault == "network_fault":
        return by_fault
    named = ticket_type(reason)
    if named and known(named):
        return named
    if by_fault == "call_unfinished" and reason == "klientas_praso":
        # The caller asked for a technician mid-fix (a client-side card): a technician, not „a
        # colleague reviews it and calls back" (Andrius, 2026-11-05).
        return "fault_technician"
    return by_fault


# --- the call's own registration ------------------------------------------------------------------
# The ticket's text, the words the caller hears, the speaker's card and the record read these, so
# none of them can promise a technician for what a colleague reviews.


def cause_of(state: Any) -> str:
    """The fault this call registers: the Case's, else what the line showed."""
    s = state
    return str(
        s.case.fault
        or (s.diagnosis.verdicts.get("network") or {}).get("reason")
        or (s.diagnosis.hypothesis or {}).get("cause")
        or ""
    )


def reason_of(state: Any) -> str | None:
    """Why it is registered: the registration's own reason, else the one the conclusion was said
    with and that waits for the contact dialogue."""
    return state.ticket.reason or (state.case.facts or {}).get("_escalate_why")


def type_of(state: Any) -> str:
    """The type this registration has or will have."""
    return state.ticket.request_type or for_call(cause_of(state), reason_of(state))


def is_review(state: Any) -> bool:
    """No technician on the way: a colleague reviews the call and phones back."""
    from .contract.registration import REVIEW

    return group(type_of(state)) == REVIEW


def review_reason(state: Any) -> str:
    """The review reason whose words fit this registration: its own, or — when the fault alone
    made it a review — the one that says what the fault left unclear."""
    from .contract.registration import REVIEW
    from .contract.registration import group as reason_group

    reason = reason_of(state)
    if reason and reason_group(reason) == REVIEW:
        return reason
    return "neaiskus_gedimas" if type_of(state) == "fault_unclear" else "linija_veikia"


def review_words(state: Any) -> str:
    """What the caller hears about a review: what stayed unclear, and that a colleague calls."""
    from .contract.locale import phrase
    from .contract.registration import said_as
    from .decide.rules.clarify import still_unclear

    reason = review_reason(state)
    how = (state.case.facts or {}).get("_result_how")
    if reason == "neaiskus_rezultatas" and how:
        return phrase(f"case.clarify.how.{how}.told")
    unclear = still_unclear(state)
    what = None
    if reason == "neaiskus_rezultatas":
        what = unclear.get("restored")
    elif reason == "nesusikalbame" and unclear:
        what = list(unclear.values())[-1]
    if what:
        return phrase("case.clarify.not_clear", what=what)
    return phrase(said_as(reason) or said_as("linija_veikia"))


def review_goal(state: Any) -> str:
    """The same thing for the speaker: only the approved words and what may not be promised —
    what the colleague will be asked to check is never on the card."""
    goal = (
        f"say this in your own words: „{review_words(state)}“ — a colleague reviews it and calls "
        "back; do NOT promise a technician, a visit or a time"
    )
    if review_reason(state) == "neaiskus_rezultatas":
        goal += ", and do NOT say it does not work"
    return goal


def asks_hours(state: Any) -> bool:
    """When to call is asked for a technician's visit and for a department; a colleague's review
    and our own network's fault need only the number."""
    return group(type_of(state)) in ("meistras", "skyrius")


def fault_type(verdict: str | None) -> str:
    """The ticket a fault becomes.

    A fault no card could explain is `fault_unclear`; a verdict the catalogue maps by name
    gets that type (a dead router is an EQUIPMENT REPLACEMENT, and the technician has to
    know before loading the van — Andrius, 2026-09-30); everything else needs a technician.
    """
    if verdict == "unclear_fault":
        return "fault_unclear"
    mapped = _by_verdict().get(verdict or "")
    return str(mapped) if mapped and known(str(mapped)) else "fault_technician"


@lru_cache(maxsize=1)
def _by_verdict() -> dict[str, str]:
    from .contract.loader import read_yaml

    data = read_yaml(_PATH) or {}
    mapping = data.get("by_verdict") if isinstance(data, dict) else None
    return mapping if isinstance(mapping, dict) else {}
