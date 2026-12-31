"""
Dialogue helpers — small pure reads over the call state and reply text
(repeat-guard comparison, the last question asked, message shapes).
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any

from .contract.locale import phrase, vocab_set


def last_agent_question(state: Any) -> str | None:
    """The last thing the agent actually said — the real question the caller is
    answering (a better classifier context than the English step hint)."""
    for m in reversed(state.messages):
        if m.get("role") == "assistant" and (m.get("content") or "").strip():
            return m["content"]
    return None


def is_question(text: str) -> bool:
    return text.strip().endswith("?")


def sanitize_question(text: str) -> str:
    """Lowercase, drop punctuation + politeness fillers, collapse whitespace —
    so two questions compare on their CORE, not their wording trim."""
    cleaned = re.sub(r"[^\w\s]", " ", text.lower(), flags=re.UNICODE)
    return " ".join(w for w in cleaned.split() if w not in vocab_set("stuck_filler"))


def similar(a: str, b: str) -> bool:
    """True if two questions are effectively the same re-ask (containment, to
    catch an added prefix, or a high difflib ratio on the sanitized cores)."""
    sa, sb = sanitize_question(a), sanitize_question(b)
    if not sa or not sb:
        return False
    if sa in sb or sb in sa:
        return True
    return SequenceMatcher(None, sa, sb).ratio() > 0.8


def progress_key(state: Any) -> list:
    """A snapshot of the fields that mean the conversation ADVANCED. Compared
    start-vs-end of a turn: if it changed, the turn made real progress (a slot
    filled, identified, an outage found, the case closed) — so the stuck
    counter resets. Text changing alone is NOT progress (docs: reset on state,
    not on a reworded question)."""
    p = state.identity.profile
    filled = sum(
        1 for slot in (p.city, p.street, p.house, p.apartment, p.account_code) if slot.value
    )
    case = getattr(state, "case", None)
    return [
        state.identity.customer_id,
        filled,
        state.intake.problem_type,
        state.diagnosis.outage_reported,
        state.closing.case_closed,
        state.ticket.ticket_id,
        # Gedimo sprendimo POZICIJA irgi yra pažanga. Be jos vedimas per dokumentą atrodė kaip
        # įstrigęs pokalbis: gyvai 2026-10-02 (DHCP) kiekvienas punktas judėjo pirmyn, bet tą patį
        # punktą perfrazavus „stuck" skaitliukas kilo, ir po trijų agentas pasiūlė abonento kodą
        # bei uždarė skambutį vedimo viduryje (7f banga).
        getattr(case, "step", None),
        getattr(case, "guide_step", None),
        len(getattr(case, "worked", []) or []),
    ]


def question_out(state) -> str | None:
    """The question the last reply asked: as the caller heard it, or — when the reply left it
    out — as the step is written. None when the reply asked nothing."""
    from .speak.step_check import last_question

    said = next((m["content"] for m in reversed(state.messages) if m["role"] == "assistant"), "")
    questions = [x for x in re.split(r"(?<=[.!?])\s+", said) if x.endswith("?")]
    if questions:
        return questions[-1]
    mark = state.case.said_mark or {}
    if mark.get("turn") != state.dialog.turn_count:
        return None
    return last_question(mark.get("words"))


def anchor_text(state, rt) -> str:
    """The exact place to return to after a deviation — the engine's LAST
    asked question (deterministic), never the LLM's memory of it. Trimmed
    to the QUESTION sentence only: anchoring the whole reply re-read a long
    announce back at the caller (live 2026-08-10)."""
    q = (state.dialog.last_question or "").strip()
    if not q:
        if state.diagnosis.news_delivered or state.diagnosis.outage_reported:
            return phrase("identification.anything_else")  # after the news nothing is being fixed
        return phrase("system.default_anchor")
    sentences = re.split(r"(?<=[.!?])\s+", q)
    questions = [x for x in sentences if x.strip().endswith("?")]
    return (questions[-1] if questions else sentences[-1]).strip()
