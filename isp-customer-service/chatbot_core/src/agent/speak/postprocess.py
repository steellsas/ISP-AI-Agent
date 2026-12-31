"""Safety passes over a spoken reply — never decisions, only what may leave the mouth.

Three of them, in order: a registration claim that has no ticket behind it starts the
contact dialogue on the same breath, a reply longer than the phone-call cap is trimmed
at a sentence boundary, and the repeat guard records whether this reply re-asked the
last question (the stuck ladder the rules read next turn).
"""

from __future__ import annotations

import re
from typing import Any

# A sentence ends at . ! ? … — the cap never cuts mid-sentence.
_SENTENCE_END = re.compile(r"[.!?…]['\"“”„»)]*\s")


def finish(state: Any, rt: Any, text: str) -> tuple[str, str]:
    """The full reply and the EXTRA words the guards appended (the caller has already
    heard everything before them, so only the extra still needs streaming)."""

    extra = _question_left_out(state, rt, text)
    reply = trim_to_cap(state, rt, text) + extra
    if "?" in text or str((state.turn.plan or {}).get("rule") or "").startswith("case."):
        # `text` was streamed whole, so its question was heard; a Case question that did not
        # fit was just added.
        state.turn.question_unsaid = None
    state.messages.append({"role": "assistant", "content": reply})
    finalize(state, rt, reply)
    return reply, extra


# What a step waits for that is no answer to a question: an act, or „call back later, all right?".
_NOT_ASKED = ("client_action", "later_agreed")
_SENTENCE = re.compile(r"[^.!?…]+[.!?…]+")


def _question_left_out(state: Any, rt: Any, text: str) -> str:
    """The Case question the reply did not ask, in the engine's words, or "".

    The engine books its question as asked, so the next „Turiu" is read as the answer to it. A
    long reaction pushes the question past `reply_stop_chars` and the guard ends the reply
    before it; the speaker can also leave it out."""
    from .context_card import step_waits
    from .step_check import lost

    plan = state.turn.plan or {}
    words = ((plan.get("say") or {}).get("text") or "").strip()
    if not str(plan.get("rule") or "").startswith("case.") or not words.endswith("?"):
        return ""
    if plan.get("awaiting") in (None, *_NOT_ASKED) or "?" in text or step_waits(state):
        return ""
    question = _SENTENCE.findall(words)[-1].strip()
    # „Pasakykite, kuriame įrenginyje neveikia" asks the same without the mark.
    if lost(text, question.rstrip("?")) is None:
        return ""
    rt.tracer.emit("reply_guard", reason="question_left_out", added=question)
    return " " + question


def trim_to_cap(state: Any, rt: Any, text: str) -> str:
    """A phone caller cannot hold a paragraph: past the cap the reply is cut at the last
    sentence that fits (never mid-sentence — a dangling half-sentence is worse than a
    long one, so a single long sentence goes out whole)."""
    from ..contract import limits

    cap = limits.get("reply_max_chars")
    if len(text) <= cap:
        return text
    ends = [m.end() for m in _SENTENCE_END.finditer(text) if m.end() <= cap]
    if not ends:
        return text
    trimmed = text[: ends[-1]].strip()
    if "?" in text and "?" not in trimmed:
        state.turn.question_unsaid = "dropped"
    rt.tracer.emit("reply_trimmed", was=len(text), now=len(trimmed))
    return trimmed


def finalize(state: Any, rt: Any, text: str, *, trace_reply: bool = True) -> None:
    """Shared end-of-turn bookkeeping for a customer-facing reply: the repeat guard, the
    case snapshot and the reply trace.

    Wave 1: a reply that SOUNDS like a goodbye no longer ends the call — the LLM's
    wording is not a decision (the engine closes through a plan). A goodbye said while
    the call is open is traced, so the gap shows up instead of hiding."""
    from ..trace import emit_case

    track_stuck(state, rt, text)
    _note_unclosed_goodbye(state, rt, text)
    emit_case(rt.tracer, state)
    if trace_reply:
        # Parašytas atsakymas (L2) jau įrašytas ten, kur ištartas — čia jo nedubliuojam.
        rt.tracer.emit("agent_reply", text=text)


def track_stuck(state: Any, rt: Any, reply: str) -> None:
    """Update the stuck counter from this turn's outcome. Increment ONLY when the agent
    actually RE-ASKS the same question (a genuine loop) — a new/different question or
    normal back-and-forth must not escalate. Real progress (a slot, customer_id or
    problem change since the turn started) clears it. Records last_question for the next
    turn's repeat check."""
    from ..dialog_utils import is_question, progress_key, similar

    progressed = progress_key(state) != state.turn.progress_key_at_start
    is_q = is_question(reply)
    # Pakartojimas yra ir tas pats PAREIŠKIMAS, ne tik tas pats klausimas: 2026-10-01 tilto
    # pasiūlymas nuskambėjo tris kartus vienodai, o klaustuko jame nebuvo (jį nukirpo srauto
    # sargas), tad šis skaitliukas tylėjo ir perfrazuoti niekas nepaprašė.
    from ..contract import limits
    from ..contract.locale import vocab

    # Jei klientas PATS paprašė pakartoti, tas pats atsakymas yra teisingas atsakymas — ne ciklas.
    heard = (state.dialog.last_heard or "").lower()
    asked_again = any(mark in heard for mark in vocab("repeat_request"))
    window = state.dialog.recent_replies[: max(1, limits.get("reply_repeat_window"))]
    repeat = bool(
        not asked_again
        and not state.turn.step_doing  # „Gerai, palauksiu." again: they are doing it (#165)
        and (
            (is_q and state.dialog.last_question and similar(reply, state.dialog.last_question))
            or any(similar(reply, earlier) for earlier in window)
        )
    )
    state.dialog.last_reply_repeated = repeat
    if progressed:
        state.dialog.stuck_count = 0
    elif repeat:
        state.dialog.stuck_count += 1
    # else: a different question or a statement leaves the counter unchanged — only a
    # real re-ask escalates, and only real progress clears it.
    if is_q:
        state.dialog.last_question = reply
    state.dialog.last_reply = reply
    state.dialog.recent_replies = [reply, *window][: max(1, limits.get("reply_repeat_window"))]
    rt.tracer.emit("stuck", count=state.dialog.stuck_count, repeated=repeat)


def _note_unclosed_goodbye(state: Any, rt: Any, text: str) -> None:
    """The narrator said a farewell while the call is still open — the closing rules
    should have planned the close."""
    from ..contract.locale import vocab

    if state.closing.is_complete or not text:
        return
    low = text.lower()
    if any(m in low for m in vocab("goodbye_markers")):
        rt.tracer.emit("goodbye_unclosed", closed=state.closing.case_closed)
