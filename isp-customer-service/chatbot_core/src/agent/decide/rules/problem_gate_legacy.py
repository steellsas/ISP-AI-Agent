"""The problem gate read from the text — the legacy path (`UNDERSTANDING=legacy`), unchanged in
behaviour; the layer path is `problem_gate.py`. Deleted with the flag (N4)."""

from __future__ import annotations

from typing import Any

from ...closing import close_call
from ...contract import limits

# The problem gate's prompts in order: ask, say why, say what happens without an answer.
_GATE_ASKS = (
    "identification.ask_problem",
    "identification.ask_problem_why",
    "identification.ask_problem_last",
)


def problem_gate_reply(state: Any, rt: Any, s: Any, user_input: str) -> str | None:
    """Problem GATE with the classification cascade (DIALOGO_ETALONAS,
    2026-09-02). No identification until an in-scope problem is reached:

      1. a pending explicit-confirm guess: „taip" commits (problem_type set,
         caller falls through to the intake ladder THIS turn);
      2. an L1-recognized boundary type (not_ours/chat) gets its
         file-declared boundary reply — competence stated, no identification;
      3. L2: the LLM reads the CONTEXT against the catalog — solve with
         high confidence commits (implicit confirmation), medium asks the
         type's confirm question, a boundary type answers its reply;
      4. otherwise the old ladder: scripted ask x2, narrator directive, and
         only after ~5 fruitless exchanges the polite close. Reaching a
         problem at ANY rung reopens the flow — the counter never kills a
         conversation that is moving forward."""
    import os as _os

    from ...contract.locale import phrase
    from ...intents import (
        is_known_problem,
        problem_boundary_reply,
        problem_confirm_question,
        problem_policy,
    )
    from ...perceive.detectors import DETECTORS, is_real_question

    # 1) the caller answers last turn's "Ar gerai suprantu — …?"
    pg = state.intake.problem_guess
    if pg is not None:
        state.intake.problem_guess = None
        if DETECTORS["yes_no"](user_input) == "yes":
            s.intake.problem_type = pg
            rt.tracer.emit("decision", intent="problem_gate", action="guess_confirmed", value=pg)
            return None  # committed — the intake ladder continues this turn
        # a "ne"/correction falls through; a NAMED problem was already read
        # by the ingest (then this gate is not even entered)
    # 2) boundary type recognized by the trigger layer this turn
    bp = state.intake.boundary_problem
    if bp is not None:
        state.intake.boundary_problem = None
        state.intake.ask_problem_count = state.intake.ask_problem_count + 1
        if not s.identity.customer_id:
            s.closing.unidentified_reason = "not_a_customer"  # the contact record (D-14)
        rt.tracer.emit("decision", intent="problem_gate", action="boundary", value=bp)
        return problem_boundary_reply(bp) or phrase("identification.ask_problem")
    p_asks = state.intake.ask_problem_count
    state.intake.ask_problem_count = p_asks + 1
    asking = "?" in user_input or is_real_question(user_input)
    # N limit (Andrius 2026-09-03): not a customer / unclear situation — after
    # GATE_MAX_TURNS fruitless exchanges a polite close WITHOUT a ticket
    # (a ticket without customer_id is mechanically impossible). Configurable knob.
    gate_max = limits.get("problem_gate_max_turns")
    if p_asks + 1 >= gate_max:
        # The goodbye states the reason and IS the end (U1/U8): no further turn is waited for.
        close_call(state, rt, "declined", complete=True)
        if not s.identity.customer_id:
            s.closing.unidentified_reason = "not_a_customer"  # no problem of ours was named
        rt.tracer.emit("decision", intent="problem_gate", action="close")
        return phrase("identification.no_problem_goodbye")
    # 3) L2 — context classification against the file catalog. The LLM reads
    # the ACCUMULATED tail, not just this turn (2026-09-02, Andrius: "as the
    # information adds up, understanding comes" — VAD/STT splits a story into
    # fragments, but the meaning lives across them: „Oras kažkoks netoks." +
    # „gal dėl to neturiu interneto?" is ONE thought).
    if _os.getenv("CLASSIFIER", "on").lower() != "off":
        from ...perceive.nlu import classify_problem_llm

        tail = [
            u
            for u in getattr(s.intake, "heard_utterances", [])[
                -limits.get("problem_classifier_heard_tail") :
            ]
            if u
        ]
        ctx = " ".join(tail)[-400:] or (user_input or "")
        # Wave 2a: the problem label rides on THIS turn's one reading (it was taken
        # with the whole catalog in view); a turn read without it asks separately.
        read = state.turn.perception or {}
        guess = read.get("problem") if read.get("utterance") == user_input else None
        if guess and guess.get("label"):
            label, conf = str(guess["label"]), float(guess.get("confidence") or 0.0)
        else:
            label, conf = classify_problem_llm(ctx, model=rt.config.model)
        if label and not is_known_problem(label):
            # Not a type the catalog knows: never taken as the problem, the ladder asks again.
            rt.tracer.emit(
                "decision", intent="problem_gate", action="llm_label_unknown", value=label
            )
            label = None
        if label:
            pol = problem_policy(label)
            rt.tracer.emit(
                "decision",
                intent="problem_gate",
                action="llm_guess",
                value=label,
                reason=f"{pol}:{conf:.2f}",
            )
            if pol in ("solve", "register"):
                if conf >= limits.get("problem_llm_commit_confidence"):
                    s.intake.problem_type = label  # implicit confirmation — the
                    return None  # narrator acknowledges it naturally
                if conf >= limits.get("problem_llm_confirm_confidence"):
                    state.intake.problem_guess = label
                    q = problem_confirm_question(label)
                    if q:
                        return q
            elif conf >= limits.get(
                "problem_llm_confirm_confidence"
            ):  # not_ours / chat from context
                return problem_boundary_reply(label) or phrase("identification.ask_problem")
    # 4) the pre-cascade ladder — three prompts, each explaining more (U8, Andrius 2026-10-09)
    if p_asks < limits.get("problem_gate_scripted_asks") and not asking:
        return phrase(_GATE_ASKS[min(p_asks, len(_GATE_ASKS) - 1)])
    if _os.getenv("NARRATOR_QUESTIONS", "on").lower() == "on":
        state.turn.directives.ident = {
            "kind": "problem_gate",
            "adresas": None,
            "fallback": phrase("identification.ask_problem"),
        }
        return None  # the narrator words it (isolated directive turn)
    if asking:
        return None  # scripted mode: a question goes to the LLM
    return phrase("identification.ask_problem")
