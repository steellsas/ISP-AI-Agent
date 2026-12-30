"""
Voice transport reports between turns — what the caller actually heard and said
while the agent was speaking. The session applies them to the checkpointed
state outside a turn (AgentSession._write_between_turns).

- apply_delivery: how many sentences of the reply finished playing (D1 ledger).
"""

from __future__ import annotations

from typing import Any

from .contract import limits


def apply_delivery(state: Any, rt: Any, sentences: list[str], delivered: int) -> None:
    """D1 delivery ledger (live 2026-08-25: the transcript renders before
    the audio, so a barge-in leaves the engine believing the caller heard
    the WHOLE reply). The transport reports how many sentences actually
    finished playing — the history keeps only that prefix, and the unheard
    tail is surfaced to the narrator next turn. A half-played sentence
    counts as NOT heard (repeating it is the natural repair)."""
    total = len(sentences)
    delivered = max(0, min(int(delivered), total))
    if not total or delivered >= total:
        return
    heard = " ".join(s.strip() for s in sentences[:delivered]).strip()
    tail = " ".join(s.strip() for s in sentences[delivered:]).strip()
    s = state
    for msg in reversed(s.messages):
        if msg.get("role") == "assistant":
            msg["content"] = (heard + " —") if heard else "—"
            break
    tail = _owe_required(state, rt, heard, tail)
    from .execute.step import unsay_unheard_step

    unsay_unheard_step(state, rt, heard)
    state.voice.undelivered_tail = tail or None
    # Andrius 2026-08-26: the agent must NEVER believe it asked a question
    # the caller could not hear. When the "?" lives only in the unheard
    # tail, the ask never happened: the pending evidence key and its ask
    # counter roll back (the caller's next words are NOT an answer to it),
    # the step's presented counter steps back, and the narrator gets a
    # STRONG re-ask directive instead of the advisory tail note.
    # Closing-stage chatter is exempt (live 2026-08-27): garbled farewells
    # kept cutting the goodbye before its "?" and the re-ask machinery
    # looped "Ar dar kuo padėti?" — a closed case never re-asks.
    if "?" in tail and "?" not in heard and not s.closing.case_closed:
        s.dialog.last_question = None
        if s.dialog.asked is not None and "?" not in sentences[delivered]:
            s.dialog.asked.unheard = "cut"  # the agent was still before the question
            s.dialog.asked.again = tail
        # The PENDING evidence key deliberately STAYS (live 2026-08-27:
        # clearing it looped the call — the caller kept interrupting with
        # the ANSWER, which then had no key to land on, so the fact never
        # committed and the same question re-asked forever). Only the ask
        # counter steps back so the wording escalation stays fair; an
        # answer that maps still commits, a true non-answer re-asks anyway.
        key = state.diagnosis.pending_evidence_key
        if key and state.diagnosis.evidence_ask_counts.get(key, 0) > 0:
            state.diagnosis.evidence_ask_counts[key] -= 1
        state.voice.unheard_question = tail
        state.voice.undelivered_tail = None  # superseded by the strong directive
    rt.tracer.emit(
        "delivery",
        delivered=delivered,
        total=total,
        unheard=tail[:160],
        question_unheard=bool(state.voice.unheard_question),
    )


def _sentences(text: str) -> list[str]:
    import re

    return [s for s in re.split(r"(?<=[.!?])\s+", (text or "").strip()) if s]


def _fold(text: str) -> str:
    return " ".join((text or "").lower().split())


def _owe_required(state: Any, rt: Any, heard: str, tail: str) -> str:
    """PERZIURA §6 I-1: required words (`Say.required`) the caller did not hear in full are
    owed — the next reply says them first, as the engine wrote them. They leave the unheard
    tail, so the narrator is not asked to say them a second time in its own words."""
    owed = []
    heard_folded = _fold(heard)
    for required in state.voice.required_said:
        for sentence in _sentences(required):
            if _fold(sentence) in heard_folded:
                continue  # this part was heard
            if state.voice.redelivered.count(sentence) >= limits.get("required_redeliver_max"):
                # Said again enough times: no loop (F1) — it stays in the unheard tail, for
                # the narrator to mention briefly in its own words.
                continue
            owed.append(sentence)
            tail = tail.replace(sentence, "").strip()
    state.voice.required_said = []
    if owed:
        state.voice.owed = [*state.voice.owed, *[o for o in owed if o not in state.voice.owed]]
        rt.tracer.emit("required_owed", owed=[o[:120] for o in owed])
    return tail
