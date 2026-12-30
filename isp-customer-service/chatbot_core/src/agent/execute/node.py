"""
Execute node — runs the TurnPlan's action through the engine (tools via the gateway,
procedure step effects, ticket registration); its words wait for narrate.
"""

from __future__ import annotations

from typing import Any

from langgraph.runtime import Runtime

from ..graph_v2.runtime import node_update
from ..graph_v2.state import GraphState
from ..runtime import AgentRuntime


def execute_node(state: GraphState, runtime: Runtime[AgentRuntime]) -> dict[str, Any]:
    from ..decide.plan import TurnPlan
    from .actions import run_action

    rt = runtime.context
    state = state.model_copy(deep=True)
    plan = TurnPlan(**state.turn.plan)
    state.turn.action_text = run_action(state, rt, plan)
    if plan.redecide_after_action and plan.say.kind != "none":
        state.turn.action_say = plan.say.model_dump()
    return node_update(state)


def narrate_node(state: GraphState, runtime: Runtime[AgentRuntime]) -> dict[str, Any]:
    from ..decide.plan import TurnPlan
    from .say import speak

    rt = runtime.context
    state = state.model_copy(deep=True)
    plan = _words_at_the_cap(state, rt, TurnPlan(**state.turn.plan))
    plan = _only_the_unheard_question(state, rt, plan)
    reply = speak(state, rt, plan, state.turn.action_text)
    if reply is not None:
        from ..decide.asked import commit

        commit(state, rt, plan)
    from ..phase import observe

    observe(state, rt)  # shadow: which phase the turn ended in (decides nothing)
    return node_update(state, reply)


def _only_the_unheard_question(state: Any, rt: Any, plan: Any) -> Any:
    """The Case's question did not fit in the last reply and is asked again: only the question is
    said, as written — the words before it were heard, and would push it out once more."""
    from ..decide.asked import CASE
    from ..perceive.detectors import is_real_question
    from ..speak.step_check import last_question

    asked = state.dialog.asked
    if asked is None or asked.unheard != "dropped" or plan.say.kind != "directive":
        return plan
    question = last_question(plan.say.text)
    if question is None or asked.id != f"{CASE}.{plan.awaiting or 'step'}":
        return plan
    if is_real_question(state.dialog.last_heard):
        return plan  # they asked something: the speaker answers it first
    rt.tracer.emit("case", move="unheard_question_again", text=question)
    say = plan.say.model_copy(
        update={"kind": "phrase", "key": None, "text": question, "written": True, "fallback": None}
    )
    return plan.model_copy(update={"say": say})


def _words_at_the_cap(state: Any, rt: Any, plan: Any) -> Any:
    """The hop budget (`plan_redecide_max`) ended the turn at a silent action that wanted to go
    on: the words an earlier action of this turn had („pririšiu, sekundėlę") are said, never
    silence (#152)."""
    from ..decide.plan import Say

    if plan.say.kind != "none" or not plan.redecide_after_action or not state.turn.action_say:
        return plan
    rt.tracer.emit("decision", action="cap_says_earlier_words", rule=plan.rule)
    return plan.model_copy(update={"say": Say(**state.turn.action_say)})
