"""What the speaking LLM sees: the cached prompt prefix, the history window and the
context card.

Prompt-cache friendliness: the system prefix (core prompt + the owner's snippet) is
byte-stable per owner, so providers keep it warm; the card changes every turn and
therefore rides in a SEPARATE trailing system message instead of being concatenated
into the prefix (concatenating would bust the cache every turn — the real cost).
"""

from __future__ import annotations

import logging
from contextlib import suppress
from functools import lru_cache
from typing import Any

from src.services.llm.client import capture_level, get_last_call_stats, stream_tool_completion

from ..contract import limits
from ..trace import trace_note

logger = logging.getLogger(__name__)


# v3 6a: the rules of the phase the call is in, and only those (docs/review/PROMPTAI.md).
# Greeting and intake are the start of identifying the caller; closing needs nothing beyond
# its skill.
_PHASE_BLOCK = {
    "greeting": "identify",
    "intake": "identify",
    "identify": "identify",
    "investigate": "investigate",
    "ticket": "ticket",
}


@lru_cache(maxsize=64)
def speak_prompt(skill: str, caller_phone: str, language: str, phase: str | None = None) -> str:
    """The prefix for this reply: the core prompt, the PHASE's rules and the one skill it
    needs (wave 2b: skills; v3 6a: phases — the identification and ticket rules no longer
    travel with a question about the lights)."""
    from ..prompts import load_node_prompt, load_speak_prompt
    from .skill import SKILLS

    parts = [load_speak_prompt(caller_phone=caller_phone, language=language)]
    block = _PHASE_BLOCK.get(phase or "")
    if block:
        parts.append(load_node_prompt(f"phases/{block}").replace("{caller_phone}", caller_phone))
    if skill in SKILLS:
        parts.append(load_node_prompt(f"skills/{skill}"))
    return "\n\n".join(parts)


def build_messages(state: Any, rt: Any, owner: str) -> list[dict]:
    """The payload for one speaking call: the prefix (core + this turn's skill), the
    history summary, the window and the card."""
    from ..dialogue import observe
    from .context_card import context_card
    from .history import history_summary, prune_history
    from .skill import skill_for

    observe(state, rt)  # the dialogue move, traced for the dashboard (stage 5)
    from ..phase import phase_of

    skill = skill_for(state, owner)
    phase = phase_of(state)
    rt.tracer.emit("skill", skill=skill, owner=owner, phase=phase)
    messages = [
        {
            "role": "system",
            "content": speak_prompt(skill, state.identity.caller_phone, rt.config.language, phase),
        }
    ]
    # When the window cut older turns, a short DETERMINISTIC summary from STATE bridges
    # the gap — the speaker never sees a conversation that starts mid-air.
    summary = history_summary(state, rt)
    if summary:
        messages.append({"role": "system", "content": summary})
    messages.extend(prune_history(state, rt, state.messages))
    card = context_card(state, rt)
    if card:
        messages.append({"role": "system", "content": card})
    _debug(state, rt, card, messages)
    return messages


def _debug(state: Any, rt: Any, card: str | None, messages: list[dict]) -> None:
    """What the LLM actually SEES this turn — where "why did it say that" lives.
    DEBUG_LLM=full (the development default) writes the messages too, =card only the
    context card, =off nothing (services/llm/client.py `capture_level`)."""
    level = capture_level()
    if level == "off":
        return
    payload: dict[str, Any] = {
        "node": state.turn.active_node,
        "card": card,
        "history_msgs": len(messages) - 1,
    }
    if level == "full":
        payload["messages"] = messages
    rt.tracer.emit("llm_input", **payload)


def turn(state: Any, rt: Any, user_input: str | None, owner: str):
    """One speaking turn: a generator that YIELDS the reply's text tokens as the LLM
    produces them. Every decision — including the scripted exits — happened before."""
    begin_turn(state, rt, user_input)
    yield from stream_reply(state, rt, owner)


def begin_turn(state: Any, rt: Any, user_input: str | None) -> None:
    """Prepare the speaking turn. Reading the caller's words — the heard text, the turn
    intent, the background telemetry fold and the history — happens in the perceive
    node (wave 1). The barge-in flag is cleared where the turn starts
    (`AgentSession._graph_input`), so a cut during perception still reaches the speaker."""


def stream_reply(state: Any, rt: Any, owner: str):
    """Stream the speaker's reply token by token. No tools: the engine already ran every
    check and action, and the plan says what this reply must achieve."""
    from .postprocess import finish

    if rt.cancel.is_set():
        # Cut before a word was generated (the caller went on while the turn was read):
        # nothing is said, and the next turn does not wait for a reply nobody hears.
        on_turn_cancelled(state, rt, "")
        return

    for _attempt in range(rt.config.max_tool_calls_per_response):
        state.dialog.turn_count += 1
        if state.dialog.turn_count > state.dialog.max_turns:
            yield rt.config.max_turns_message
            return

        # The user message is already on the history (appended up front, so scripted
        # turns record it too); the prompt builds from history.
        messages = build_messages(state, rt, owner)
        # Read AFTER the card was built: a step that waits for the caller drops the check.
        fallback = ((state.turn.plan or {}).get("say") or {}).get("fallback")
        try:
            if fallback:
                content = _checked(state, rt, messages, fallback)
                if content:
                    yield content
            else:
                content = yield from _stream_tokens(state, rt, messages)
        except _Cancelled:
            return
        except Exception as e:  # pragma: no cover - provider/transport failures
            logger.error(f"LLM stream error: {e}")
            trace_note(rt.tracer, state, "llm_stream", str(e), level="error")
            yield rt.config.error_message
            return
        record_llm_stats(state, rt, content)

        if not content:
            # Empty reply (already yielded nothing) -> nudge and retry.
            state.messages.append({"role": "assistant", "content": ""})
            state.messages.append(
                {
                    "role": "user",
                    "content": "Your last reply was empty. Write a message to the customer.",
                }
            )
            continue

        # The reply text was already streamed; the guards may still append to it (a
        # registration claim with no ticket behind it), and only that extra needs
        # streaming.
        _reply, extra = finish(state, rt, content)
        if extra:
            yield extra
        return

    yield rt.config.timeout_message


def _checked(state: Any, rt: Any, messages: list[dict], fallback: str) -> str:
    """A guided step the speaker worded: held until the engine checked it kept the step.

    Held, not streamed: once a sentence is heard it cannot be taken back, and a reply that lost
    the step is replaced whole by the written words. The cost is the first sentence waiting for
    the last (~2 short sentences)."""
    from .step_check import lost, off_goal

    tokens = _stream_tokens(state, rt, messages, held=True)
    while True:
        try:
            next(tokens)
        except StopIteration as done:
            reply = done.value or ""
            break
    say = (state.turn.plan or {}).get("say") or {}
    step = (say.get("text") or "").strip()
    why = lost(reply, step)
    if why is None and str((state.turn.plan or {}).get("rule") or "").startswith("identify."):
        why = off_goal(reply)
    if why is None and say.get("lead"):
        from ..perceive.detectors import says_it_fails

        if not says_it_fails(reply):
            why = "lost_lead"  # „X did not help" was left out (eval S9b)
    if why is None:
        rt.tracer.emit("case", move="step_phrased", chars=len(reply))
        return reply
    rt.tracer.emit("case", move="step_phrased_rejected", why=why, said=reply[:200])
    return fallback


def _plan_words(state: Any) -> str:
    return str(((state.turn.plan or {}).get("say") or {}).get("text") or "")


class _Cancelled(Exception):
    """A barge-in closed the stream mid-generation."""


def _stream_tokens(state: Any, rt: Any, messages: list[dict], *, held: bool = False):
    """Yield the reply's tokens and return the final text. Manual consumption instead of
    `yield from`: the cancel flag is checked BETWEEN TOKENS — closing the inner
    generator closes the LLM HTTP stream, so the generation itself stops (PR3)."""
    inner = stream_tool_completion(
        messages=messages,
        tools=None,
        model=rt.config.model,
        temperature=limits.get("speak_temperature"),
        # A spoken reply is ~2 short sentences: the cap stops a runaway generation
        # early (review finding AC); a lower configured max_tokens still wins.
        max_tokens=min(rt.config.max_tokens, limits.get("speak_max_tokens")),
    )
    from .guard import ReplyGuard, latin_lookalikes

    streamed: list[str] = []

    def _fix(sentence: str) -> str:
        from ..contract.language import fix_words

        fixed, applied = fix_words(latin_lookalikes(sentence))
        for wrong, right in applied:
            # v3 6d: the model's known mistake, corrected before the caller hears it — and
            # counted, so measuring still sees how often the model makes it.
            rt.tracer.emit("language_fix", wrong=wrong, right=right)
        return fixed

    guard = ReplyGuard(
        stop_chars=limits.get("reply_stop_chars"),
        drop=lambda sentence: withheld(state, rt, sentence),
        fix=_fix,
    )
    while True:
        try:
            token = next(inner)
        except StopIteration:
            tail = guard.flush()
            if tail:
                streamed.append(tail)
                yield tail
            _trace_dropped(rt, guard)
            safe = _instead_of_withheld(guard)
            if safe:
                yield safe
                return safe
            # What the caller HEARD is the reply — a withheld sentence is not history either.
            return guard.text.strip()
        if rt.cancel.is_set():
            with suppress(Exception):
                inner.close()
            # A held reply (`_checked`) was never heard, however much of it was generated.
            on_turn_cancelled(state, rt, "" if held else "".join(streamed))
            raise _Cancelled
        if isinstance(token, str):
            token = guard.feed(token)
            streamed.append(token)
        if token:
            yield token
        if guard.stopped:
            # The phone rules end the reply here: stop the generation itself, so the
            # rest is never generated, spoken or recorded (review finding AB).
            with suppress(Exception):
                inner.close()
            rt.tracer.emit("reply_guard", reason=guard.stopped, chars=len(guard.text))
            if guard.stopped == "length" and not held and "?" not in guard.text:
                if "?" in _plan_words(state):
                    state.turn.question_unsaid = "dropped"
            _trace_dropped(rt, guard)
            safe = _instead_of_withheld(guard)
            if safe:
                yield safe
                return safe
            return guard.text.strip()


def unbacked_diagnosis(state: Any, sentence: str) -> bool:
    """A finding the ENGINE does not have — the sentence is not spoken.

    Live 2026-11-23: still dictating the address, the caller asked „Kaip supratai?", and the
    model said „Panašu, kad mūsų linija yra gerai, tad problema gali būti jūsų namuose" — no
    line had been checked. Until the caller is identified and the line has been read, the
    model does not say what is wrong (the engine decides, the model only says it).
    """
    from ..contract.locale import vocab

    low = (sentence or "").lower()
    if not any(m in low for m in vocab("diagnosis_claim")):
        return False
    read = bool((state.diagnosis.verdicts or {}).get("network"))
    return not (state.identity.customer_id and read)


def withheld(state: Any, rt: Any, sentence: str) -> str | None:
    """Why the engine withholds this sentence of the speaker's reply, or None: a registration,
    a callback or a time nothing backs, or a finding the engine does not have."""
    from ..execute.ticket import unbacked_contact, unbacked_promise, unbacked_time

    if unbacked_promise(state, sentence):
        return "unbacked_promise"
    if unbacked_contact(state, sentence):
        return "unbacked_contact"
    if unbacked_time(state, rt, sentence):
        return "unbacked_time"
    if unbacked_diagnosis(state, sentence):
        return "unbacked_diagnosis"
    return None


def _instead_of_withheld(guard) -> str | None:
    """Everything the speaker said was withheld: the caller hears the engine's plain sentence
    instead of silence or a second generation that may promise again. Only a withheld callback
    or time has this answer; a withheld registration or finding takes the empty-reply path."""
    if guard.text.strip() or not guard.dropped:
        return None
    if not set(guard.dropped_why) & {"unbacked_contact", "unbacked_time"}:
        return None
    from ..contract.locale import phrase

    text = phrase("system.no_promise")
    guard.text = text
    return text


def _trace_dropped(rt: Any, guard) -> None:
    """A sentence the engine withheld is visible in the trace, never silent."""
    for sentence, why in zip(guard.dropped, guard.dropped_why, strict=True):
        rt.tracer.emit("reply_guard", reason=why, dropped=sentence[:160])


def on_turn_cancelled(state: Any, rt: Any, spoken_text: str) -> None:
    """Barge-in cut the reply mid-generation (Phase 5 PR3): record what the caller
    ACTUALLY heard. The ask-bookkeeping is deliberately NOT rolled back (review
    2026-08-07): the NEXT turn decides — an early answer ("taip, dega raudona!") routes
    normally, a question goes through side_topic with the anchor, and an unclear reply
    holds -> the question re-asks naturally. A blanket re-ask made the agent feel robotic
    when callers interrupted BECAUSE they had already understood."""
    spoken = (spoken_text or "").strip()
    state.messages.append({"role": "assistant", "content": (spoken + " —") if spoken else "—"})
    # An evidence ask that never fully went out must not escalate the wording.
    key = state.diagnosis.pending_evidence_key
    if key and state.diagnosis.evidence_ask_counts.get(key, 0) > 0:
        state.diagnosis.evidence_ask_counts[key] -= 1
    rt.tracer.emit("turn_cancelled", spoken=spoken[:160])
    if "?" not in spoken:
        state.turn.question_unsaid = "cut"
    from ..execute.step import unsay_unheard_step

    unsay_unheard_step(state, rt, spoken)


def record_llm_stats(state: Any, rt: Any, output: str | None = None) -> None:
    """Fold the last LLM call's stats into the running totals + trace. With
    DEBUG_LLM=full the trace keeps the model's raw words too — before the reply guards
    trimmed them (the archive shows goal → input → output, ROADMAP 3.1b)."""
    s = get_last_call_stats()
    rt.llm_stats.add_call(
        input_tokens=s.get("input_tokens", 0),
        output_tokens=s.get("output_tokens", 0),
        cost=s.get("cost", 0),
        latency_ms=s.get("latency_ms", 0),
        cached=s.get("cached", False),
        model=s.get("model", rt.config.model),
    )
    rt.tracer.emit(
        "llm",
        role="speak",
        model=s.get("model", rt.config.model),
        input_tokens=s.get("input_tokens", 0),
        output_tokens=s.get("output_tokens", 0),
        latency_ms=round(s.get("latency_ms", 0)),
        cached=s.get("cached", False),
        # a reply cut short (reply guard) never got the provider's usage: counted locally
        **({"estimated": True} if s.get("estimated") else {}),
        **({"output": output} if output is not None and capture_level() == "full" else {}),
    )
