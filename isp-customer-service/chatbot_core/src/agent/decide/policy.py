"""The policy chain — an ordered list of rule families; the first plan wins (M4 §5).

Each rule reads the state the perceive node left and returns a TurnPlan or None. A rule
may write the dialogue bookkeeping it owns (counters, stages, flags on the state copy);
tools, ticket registration and speech are the plan's action and say, run after it.

The order ports today's precedence (docs/archive/refactoring/M4_decide.md §5). Families not
ported yet still run in the stage nodes after the chain returns None — porting goes
top-down, so every ported family keeps its place ahead of the unported ones.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .plan import TurnPlan
from .rules import (
    closing,
    dialog,
    head,
    identify_phase,
    intake,
    person_request,
    react,
    stage,
    ticket,
    tools,
)

Rule = Callable[[Any, Any], TurnPlan | None]

# (§5 row, family, rule) — highest precedence first.
RULES: list[tuple[float, str, Rule]] = [
    (1, "dialog.greeting", dialog.greeting),
    # A bare „taip" over a question the caller never heard answers no family's question.
    (1.5, "dialog.unheard", dialog.unheard),
    # „Tu robotas?" and nothing else: the reaction and our own question again; no rule reads it.
    (1.7, "dialog.react", react.plan),
    (2, "closing", closing.plan),
    # A system that did not answer is news of its own: it plans the manifest's fallback
    # before the stage families plan around a check that never ran (wave 2c-4).
    (2.5, "tools.unavailable", tools.plan),
    # „Palaukit" to a contact or identification question answers nothing: we wait, it stays out.
    (2.8, "dialog.wait", dialog.wait),
    # „Sujunkit su žmogumi": our two questions about it, answered or opened.
    (2.9, "person", person_request.plan),
    (3, "ticket", ticket.plan),
    # A yes to „another address?" reopens identification and leaves the turn to the phase
    # below, which asks its first step at once; any other answer owns the turn head.
    (3.4, "identification.reopen_confirm_answer", head.head_rule(head.reopen_confirm_answer)),
    # D-23: the identify phase owns every turn from the first known problem or address part
    # until the caller is identified; the head guards below do not run for it.
    (3.5, "identify", identify_phase.plan),
    (4, "dialog.end_confirm_answer", head.head_rule(head.end_confirm_answer)),
    (7, "dialog.farewell_mid_process", head.head_rule(head.farewell_mid_process)),
    (7.5, "identification.name_confirm", head.head_rule(head.name_confirm_answer)),
    (8, "identification.caller_intro", head.head_rule(head.caller_intro)),
    (10, "identification.address_correction", head.head_rule(head.address_correction)),
    # Rows 11-20: the stage families (side topic, the inform close, the Case) plan the
    # rest; the dialogue scripts (rows 11-15, 18-19) come from the reply layer.
    # Row 13 (diagnosis.hypothesis_confirm) is gone with wave 3: the Case holds candidates,
    # so a single belief with a doubt/confirm state machine has nothing to confirm.
    (20, "stage", stage.plan),
]


def plan_turn(state: Any, rt: Any) -> TurnPlan | None:
    """The first rule family that owns this turn (the stage families always do).

    The turn's readings become the call's facts first (wave 1c): what perceive HEARD is a
    label, what the call is ABOUT is a decision.
    """
    intake.apply_readings(state, rt)
    declined: list[str] = []
    for _row, family, rule in RULES:
        plan = rule(state, rt)
        if plan is not None:
            _trace(rt, declined, family, plan.rule)
            return plan
        declined.append(family)
    _trace(rt, declined, None, None)
    return None


def _trace(rt: Any, declined: list[str], family: str | None, rule: str | None) -> None:
    """Why THIS rule (ROADMAP 3.1): the families asked before it, in order, said "not
    mine". No winner = the stage nodes plan the turn."""
    tracer = getattr(rt, "tracer", None)
    if tracer is not None:
        tracer.emit("policy", declined=declined, family=family, rule=rule)
