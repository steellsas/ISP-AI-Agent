"""Speak a TurnPlan's say — a phrase goes out as scripted text; a directive (or a phrase
whose action had no words) is worded by the stage's LLM narrator until M5's speak node."""

from __future__ import annotations

from typing import Any

from langgraph.config import get_stream_writer

# Stage -> the node name the narrator traces (kept for trace/test parity).
NODES = {
    "intake": "address_validation",
    "diagnosis": "diagnosis",
    "side_topic": "side_topic",
    "ticket": "ticket_registration",
    "closing": "closing",
}


def speak(state: Any, rt: Any, plan: Any, action_text: str | None) -> str | None:
    from ..contract.locale import phrase
    from .step import unask_unsaid_question

    unask_unsaid_question(state, rt, str(plan.rule or ""))
    say = plan.say
    if say.kind == "none":
        return None  # anything owed waits for a turn that speaks
    user_input = state.turn.user_input
    owed = _with_finding(state, rt, _with_action_done(state, rt, _take_owed(state, rt)))
    owed = _with_reaction(state, rt, owed)
    if say.kind == "phrase":
        text = phrase(say.key, **say.vars) if say.key else (say.text or action_text)
        if plan.action.type == "close" and action_text:
            text = action_text  # the close did not go as planned: a promise it broke is not said
        _remember_required(state, plan, text, owed)
        if text and say.written and _cut(rt):
            # Cut while the turn was read: written words are not said either, as on the
            # narrator's path (`speak/node.stream_reply`).
            from ..speak.node import on_turn_cancelled

            on_turn_cancelled(state, rt, "")
            return ""
        if text and say.written:
            # L2: parašyti žodžiai eina kaip yra, bet VISA kita ėjimo apskaita turi likti —
            # žingsnio žymė, pakartojimų sargas, atsakymų istorija. Be `finalize` scenarinis
            # atsakymas sargui yra nematomas.
            from ..speak.postprocess import finalize, trim_to_cap

            # A reply the agent speaks is a turn, as on the narrator's path: without it the
            # caller's next words looked like this turn's and were never read (2026-11-04).
            state.dialog.turn_count += 1
            text = _with_owed(owed, trim_to_cap(state, rt, text))
            _speak_text(state, rt, say, user_input, text)
            if say.stage in ("intake", "diagnosis"):
                from .step import mark_case_step_said, mark_step_presented

                mark_case_step_said(state, rt)
                mark_step_presented(state, rt)
            finalize(state, rt, text, trace_reply=False)
            return text
        if text and say.committed:
            if owed:
                _say_owed(state, rt, owed)
            _stream(text)  # the engine already put the words on the history and trace
            return text
        if text:
            text = _with_owed(owed, text)
            _speak_text(state, rt, say, user_input, text)
            return text
    _remember_required(state, plan, None, owed)
    if owed:
        _say_owed(state, rt, owed)  # first, then the model's words (it sees them on the history)
        state.voice.just_said = owed  # …and is told not to say them again (F2)
    reply = _narrate(state, rt, say.stage, user_input)
    if owed:
        _merge_owed_message(state, owed)
        reply = f"{owed} {reply}"
    if say.stage in ("intake", "diagnosis"):
        from .step import mark_step_presented

        mark_step_presented(state, rt)
    return reply


def _cut(rt: Any) -> bool:
    cancel = getattr(rt, "cancel", None)
    return bool(cancel is not None and cancel.is_set())


# --- required information (PERZIURA §6 I-1) ------------------------------------------------
# A barge-in may cut words the caller must hear (the AI disclosure, the debt or outage news,
# the ticket confirmation). The delivery report marks them owed; the next reply says them
# first — engine words from the cache, before whatever this turn says.


def _take_owed(state: Any, rt: Any) -> str | None:
    owed = " ".join(state.voice.owed).strip()
    if not owed:
        return None
    rt.tracer.emit("required_redelivered", text=owed[:200])
    state.voice.redelivered = [*state.voice.redelivered, *state.voice.owed]
    state.voice.owed = []
    return owed


def _with_action_done(state: Any, rt: Any, owed: str | None) -> str | None:
    """The engine's action of this turn, untold by the check („pririšau…"), goes first — the
    caller must hear it, like owed words (a barge-in owes it again)."""
    from ..decide.rules.case_rule import action_done_words

    done = action_done_words(state)
    if not done:
        return owed
    state.turn.action_done["told"] = True
    rt.tracer.emit("case", move="action_told_first", done=state.turn.action_done)
    return f"{done} {owed}" if owed else done


def _with_reaction(state: Any, rt: Any, owed: str | None) -> str | None:
    """The reaction to what the caller said beside the answer („Taip, esu dirbtinis
    intelektas.") opens the reply (contract 2.1)."""
    from ..decide.rules.react import words_before

    told = words_before(state, rt)
    if not told:
        return owed
    return f"{told} {owed}" if owed else told


def _with_finding(state: Any, rt: Any, owed: str | None) -> str | None:
    """What we checked and what we think (contract §2.5, S1): the engine says it, word for word,
    before anything else the reply goes on to — the speaker lost it when it shared the card with
    other goals (#148). On the turn the name settled, the welcome opens it („Malonu, …!“)."""
    from ..decide.rules.case_rule import finding_words
    from ..identification import identification_open

    told = finding_words(state)
    if not told or identification_open(state):
        return owed  # D-23: the finding waits on the Case until the caller is identified
    state.turn.directives.findings = None
    state.case.finding = None
    rt.tracer.emit("case", move="finding_told", text=told[:200])
    first = [_welcome(state), owed, told]
    return " ".join(part for part in first if part)


def _welcome(state: Any) -> str | None:
    """„Malonu, Aldona!“ — once, on the turn the name was settled; the card then has no welcome
    left to ask for."""
    from ..contract.locale import lang, phrase
    from ..decide.rules.head import name_welcome_due

    name = state.identity.caller_name
    if not name_welcome_due(state) or not name or name == "nenurodyta":
        return None
    state.identity.caller_name_heard = False
    return phrase("identification.welcome_name", name=lang().vocative(name))


def _with_owed(owed: str | None, text: str) -> str:
    return f"{owed} {text}" if owed else text


def _remember_required(state: Any, plan: Any, text: str | None, owed: str | None) -> None:
    """What this reply must get across — the delivery report checks it after a barge-in."""
    required = [r for r in (owed, plan.say.required or _ticket_confirmation(plan, text)) if r]
    state.voice.required_said = required


def _ticket_confirmation(plan: Any, text: str | None) -> str | None:
    """„Užregistravau. Skambinsime …, … ." — the registration, without the closing question."""
    if plan.rule != "ticket.register" or not text:
        return None
    import re

    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    kept = [s for s in sentences if not s.rstrip().endswith("?")]
    return " ".join(kept) or None


def _say_owed(state: Any, rt: Any, owed: str) -> None:
    state.messages.append({"role": "assistant", "content": owed})
    rt.tracer.emit("agent_reply", text=owed)
    _stream(owed + " ")


def _merge_owed_message(state: Any, owed: str) -> None:
    """The owed words and the model's reply are one turn on the history."""
    msgs = state.messages
    if len(msgs) >= 2 and msgs[-2].get("role") == "assistant" and msgs[-2].get("content") == owed:
        if msgs[-1].get("role") == "assistant":
            msgs[-1]["content"] = f"{owed} {msgs[-1].get('content') or ''}".strip()
            del msgs[-2]


def _speak_text(state: Any, rt: Any, say: Any, user_input: str | None, text: str) -> None:
    from ..graph_v2.runtime import speak_scripted

    node = NODES[say.stage or "intake"]
    if say.remember_question:
        speak_scripted(state, rt, node, user_input, text)
        return
    # The opening line: history + trace only — it is not the anchor of the next turn.
    state.turn.active_node = node
    rt.tracer.emit("node", node=node, customer_id=state.identity.customer_id)
    state.messages.append({"role": "assistant", "content": text})
    rt.tracer.emit("agent_reply", text=text)
    _stream(text)


def _narrate(state: Any, rt: Any, stage: str | None, user_input: str | None) -> str:
    from ..graph_v2 import runtime as gr

    owner = stage or "intake"
    return gr.narrate(state, rt, user_input, owner, NODES[owner])


def _stream(text: str) -> None:
    try:
        get_stream_writer()(text)
    except Exception:  # outside a live stream (tests / .invoke) — the text is in state
        pass


def emit_scripted(state: Any, rt: Any, text: str) -> str:
    """Bookkeeping for an engine-composed reply: history, the anchor question, trace."""
    from ..dialog_utils import is_question
    from ..trace import emit_case

    state.messages.append({"role": "assistant", "content": text})
    if is_question(text):
        state.dialog.last_question = text
    emit_case(rt.tracer, state)
    rt.tracer.emit("scripted", where="identification")
    rt.tracer.emit("agent_reply", text=text)
    return text


def commit_driven(state: Any, rt: Any, user_input: str | None, reply: str) -> str:
    """End-of-turn bookkeeping for a solver-led reply (the speaker's path does the same
    in begin_turn): the user_turn trace, the dialogue history, the shared finalisation."""
    from ..speak.postprocess import finalize, trim_to_cap

    reply = trim_to_cap(state, rt, reply)
    # The caller's words are already on the history (the perceive node put them there).
    state.messages.append({"role": "assistant", "content": reply})
    finalize(state, rt, reply)
    return reply
