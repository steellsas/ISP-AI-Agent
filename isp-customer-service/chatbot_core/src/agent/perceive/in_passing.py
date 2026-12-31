"""Facts the caller says in passing, whatever we asked (Andrius, 2026-11-05).

„Telefone neveikia internetas" answers which device fails even when the question out was
about the other devices — and the complaint itself („neveikia internetas telefone") already
says it. Live 2026-11-05 nothing read it: the device was asked twice more, the caller answered
„neturiu", and the call ended in a ticket with nothing checked.

Only the needs a card marks `heard_anytime` are read this way, and a clause that says the
thing WORKS („kompiuteryje veikia") never names the device that fails.
"""

from __future__ import annotations

import re
from typing import Any

from .. import ledger
from ..contract import cards as catalog
from ..contract.locale import vocab

_CLAUSES = re.compile(r"[,.;!?]|\s(?:o|bet|ir|tik ne)\s", re.IGNORECASE)


def failing_part(text: str) -> str:
    """The clauses that do not say something works."""
    kept = []
    for clause in _CLAUSES.split(text or ""):
        low = clause.lower()
        if any(m in low for m in vocab("works_marks")) and not any(
            m in low for m in vocab("fails_marks")
        ):
            continue
        kept.append(clause)
    return " ".join(kept).strip()


def _names(clause: str, nouns: str) -> bool:
    return any(w.startswith(tuple(vocab(nouns))) for w in clause.lower().split())


def hear_in_passing(state: Any, rt: Any) -> None:
    if state.ticket.stage or not state.dialog.last_heard:
        return
    from ..evidence import heard_in_passing, read_pending_answer, spec_for

    heard = failing_part(state.dialog.last_heard)
    if not heard:
        return
    from ..decide.asked import case_owns_turn
    from .overheard import overhear

    owns = case_owns_turn(state)
    overheard: dict[str, str] = {}  # several cards need the same fact: noted once
    for card in catalog.cards().values():
        client = (spec_for(card.fault) or {}).get("client") or {}
        for fact, need in card.needs.items():
            if not need.heard_anytime:
                continue
            if fact in state.case.facts and fact not in state.case.assumed:
                if state.case.facts[fact] not in need.tells_nothing:
                    continue  # „nežinau" is replaced by what they say later
            # Answering the card's own question, „Kompiuteryje veikia, telefone ne" names the
            # failing device AND that the other one works (K10, a mixed turn): the whole turn is
            # read. At any other step „veikia" answers that step and is not a fact about others.
            whole = need.reader and state.case.awaiting in card.needs
            text = state.dialog.last_heard if whole else heard
            spec = heard_in_passing(client.get(fact))
            value = read_pending_answer(fact, text, spec)
            if value in need.passing_with and state.case.awaiting != fact:
                nouns = need.passing_with[value]
                named = " ".join(c for c in _CLAUSES.split(text) if _names(c, nouns))
                value = read_pending_answer(fact, named, spec) if named else None
            if value and not owns:
                overheard.setdefault(fact, value)
                continue
            if value and ledger.record_client(state, rt, fact, value):
                state.case.assumed.pop(fact, None)
                state.case.unavailable = [f for f in state.case.unavailable if f != fact]
                rt.tracer.emit("facts", source="in_passing", fact=fact, value=value)
    if overheard:
        overhear(state, rt, overheard, {}, state.dialog.last_heard)
    if owns:
        _hear_the_system(state, rt)


def _hear_the_system(state: Any, rt: Any) -> None:
    """„… telefonas Samsung" said with another answer: the system question is not asked (S6)."""
    from .detectors import detect_device_os

    device = state.case.facts.get("fail_device")
    if device not in ("phone", "computer") or "device_os" in state.case.facts:
        return
    named = detect_device_os(state.dialog.last_heard, device)
    if named and ledger.record_client(state, rt, "device_os", named):
        rt.tracer.emit("facts", source="in_passing", fact="device_os", value=named)
