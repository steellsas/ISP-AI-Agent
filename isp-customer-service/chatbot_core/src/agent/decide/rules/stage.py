"""The stage families — what a turn no dialogue rule owned does (§5 rows 12, 15-17, 20).

Unidentified: the identification narrator speaks (its scripted ladder first).
Identified: the first diagnosis runs once; a corroborated side topic freezes the engine
for one answer; otherwise the inform close check, then the solver drive (evidence-led
packs) — its reply is the turn — or the procedure walks from the caller's answer, the
due step action runs, and the diagnosis narrator speaks (its scripted replies first).

The solver drive still calls the LLM solver and the gated tools inside decide; M4
steps 6-8 split it into the procedure runner, the hypothesis state machine and plan
actions.
"""

from __future__ import annotations

from typing import Any

from .. import hypothesis
from ..plan import Say, TurnPlan


def plan(state: Any, rt: Any) -> TurnPlan:
    """The stage's turn — or, when the caller also asked for a person, that request, after the
    Case read the rest of the turn."""
    from .person_request import after_the_case

    return after_the_case(state, rt, _with_the_script(state, rt))


def _with_the_script(state: Any, rt: Any) -> TurnPlan:
    """The stage families FIRST (they move the procedure), then the scripted reply
    layer — so the engine's own words match the position the turn just reached. A
    solver-driven turn already has its words and takes no layer.

    Wave 1: the layer used to run inside the NARRATOR (execute/say.scripted_exit),
    which left the narrator planning, closing calls and registering tickets."""
    from .reply import CONTRADICTION_RULES, scripted_layer

    stage_plan = _stage_plan(state, rt)
    if stage_plan.say.committed:
        return stage_plan
    scripted = scripted_layer(state, rt)
    if scripted is None:
        return stage_plan
    # Wave 3: the fault path belongs to the Case. The dialogue families (identification,
    # the ticket ladder, closing, the stuck backstop) keep their scripted words, but a
    # diagnosis-side script may no longer overwrite what the Case decided — it silently
    # replaced a bind announcement and the engine walked on as if it had been said (full
    # eval, S1).
    if str(stage_plan.rule).startswith("case.") and _is_fault_script(scripted.rule):
        if scripted.rule in CONTRADICTION_RULES.values():
            hypothesis.unask(state, rt)  # not spoken: the Case move was no question to hold
        return stage_plan
    if stage_plan.rule in _CASE_ANSWERS_ITSELF:
        if scripted.rule in CONTRADICTION_RULES.values():
            hypothesis.unask(state, rt)
        # „Kur man eiti?" during a device step is answered by the Case from the equipment
        # catalogue, not passed to the narrator as a side question (live 2026-11-03).
        return stage_plan
    # An answer and a question in one breath („Gerai, veikia. Kada dėl routerio paskambinsit?"):
    # the question used to take the whole turn, so the Case's move was dropped and the model
    # improvised „užregistruosiu" (live 2026-10-07). The Case keeps the turn; the question gets
    # one short answer in the same reply.
    if (
        str(stage_plan.rule).startswith("case.")
        and scripted.rule == "dialog.question_passthrough"
        and (_case_heard_an_answer(state, stage_plan.rule) or state.turn.also_asked)
    ):
        state.turn.also_asked = True
        rt.tracer.emit("decision", intent="question_mid_case", action="answer_then_step")
        return stage_plan
    return scripted


# Case moves that are themselves the answer to what the caller asked.
_CASE_ANSWERS_ITSELF = ("case.how_to", "case.how_to_os", "case.conclude")

# Case moves that only happen because the caller's words settled something.
_OUTCOME_MOVES = ("case.summary", "case.escalate", "case.resolved")


def _case_heard_an_answer(state: Any, rule: str) -> bool:
    """The Case took an ANSWER from this very utterance — so the turn is answer + question.

    A turn that is only a question („O sakykite, kaip pakeisti wifi slaptažodį?") keeps the
    old path: the answer from the knowledge base, then the standing question again. Keeping
    the Case's step there stacked a second question onto the answer (eval K1: 330 chars).
    """
    return state.case.moved_on_turn == state.dialog.turn_count or rule in _OUTCOME_MOVES


def _is_fault_script(rule: str) -> bool:
    """Scripted words that used to come from the evidence drive and the walker.

    Identification is NOT one of them: its scripted ladder (the holder clarification, the
    address confirmations) is deterministic for privacy reasons and outranks the fault path
    (full eval: I6, where the Case swallowed „sutartis registruota kitu vardu").
    """
    return str(rule).split(".", 1)[0] in ("diagnosis", "procedure")


def _stage_plan(state: Any, rt: Any) -> TurnPlan:
    s = state
    user_input = s.turn.user_input
    if not s.identity.customer_id:
        return TurnPlan(
            owner="identification",
            rule="identification.free_reply",
            say=Say(kind="directive", stage="intake"),
        )
    from ...execute.diagnosis import ensure_diagnosed

    ensure_diagnosed(state, rt)
    from . import case_rule

    if _side_topic(s) and (
        carries_a_fix_answer(s) or _demands_a_ticket(s, rt) or case_rule.line_shows_done_due(s)
    ):
        # „Gerai, ačiū, veikia. Alio, kada dėl routerio paskambinsit?" — the result of the fix
        # AND a question in one breath. Freezing the Case lost the result: the fault stayed
        # unregistered and the model filled the turn with a step of its own (eval S4b under 6a,
        # 2026-10-12). The Case takes the turn; the question gets one short answer in it.
        s.turn.side_topic_active = False
        s.turn.also_asked = True
        # Same for a demand („Kur tas routeris… Registruokite gedimą", live 2026-10-14): the
        # demand is the Case's, the question gets its short answer alongside.
        rt.tracer.emit("decision", intent="side_topic", action="answer_with_the_fix")
    elif not _side_topic(s) and _result_with_a_question(state, rt):
        # The same breath when the perception call heard no side topic: the Case keeps the turn
        # and the question gets its short answer in it.
        s.turn.also_asked = True
        rt.tracer.emit("decision", intent="question_mid_case", action="answer_with_result")

    if _side_topic(s) and case_rule.how_to_due(s):
        # „Kur man eiti?" while a step on their phone is out asks how to do THAT step: the Case
        # answers it from the equipment catalogue (live 2026-11-03 the side topic invented one).
        s.turn.side_topic_active = False
        rt.tracer.emit("decision", intent="side_topic", action="how_to_the_step")
    if _side_topic(s):
        return TurnPlan(
            owner="side_topic",
            rule="side_topic.answer",
            say=Say(kind="directive", stage="side_topic"),
        )
    from .closing import maybe_close_inform

    maybe_close_inform(state, rt, user_input)
    # Wave 3: ONE driver on the fault path. The evidence drive, the LLM solver and the
    # walker used to share it with handover rules between them (review finding N).
    planned = case_rule.plan(state, rt)
    if planned is not None:
        return planned
    return TurnPlan(
        owner="diagnosis",
        rule="diagnosis.free_reply",
        say=Say(kind="directive", stage="diagnosis"),
    )


def carries_a_fix_answer(state: Any) -> bool:
    """A fix is running and this utterance says how it went („veikia", „neveikia") or that
    the caller did it („įkišau")."""
    if not state.case.in_progress:
        return False
    from ...perceive.detectors import says_done_action, says_it_fails, says_it_works

    heard = state.dialog.last_heard
    from ...perceive.detectors import statements_only as _statements

    return says_it_works(heard) or says_it_fails(heard) or says_done_action(_statements(heard))


def _result_with_a_question(state: Any, rt: Any) -> bool:
    """A fix is running and the free-turn reading is a question that also says it works or asks
    for the registration („Gerai, ačiū, veikia. Alio, kada dėl routerio paskambinsit?")."""
    from ...understanding.contracts import AnswerKind

    if not (state.case.in_progress and state.turn.user_input):
        return False
    from .head import free_reading

    reading = free_reading(state, rt)
    return reading.kind == AnswerKind.QUESTION and (
        reading.has("works") or reading.has("ticket_demand")
    )


def _demands_a_ticket(state: Any, rt: Any) -> bool:
    """The caller asks for the registration in the same breath as a side question."""
    if not state.case.fault:
        return False
    from .head import free_reading

    return free_reading(state, rt, state.dialog.last_heard).has("ticket_demand")


def statements_only(text: str | None) -> str:
    from ...perceive.detectors import statements_only as _statements

    return _statements(text)


def _side_topic(state: Any) -> bool:
    """A corroborated deviation FREEZES the engine for the turn — unless a mechanic the
    turn head opened this turn (the end-confirm, a resume hold, a conflict clarify, the
    ticket dialogue) owns it."""
    if not state.turn.side_topic_active:
        return False
    return not (
        state.ticket.stage
        or state.closing.case_closed
        or state.dialog.end_confirm_pending
        or state.dialog.resume_hold_due
    )
