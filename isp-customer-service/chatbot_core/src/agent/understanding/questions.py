"""An engine question as the layer sees it: its expectation and a handler per answer kind.

The handlers are the engine's (`decide/`); this module only holds the shape and the check that
every kind has one — the rule „A new engine question lists its answers" as code (D-29).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .contracts import AnswerKind, Expectation, Reading

Handler = Callable[[Any, Any, Reading], Any]

# A question whose kind handlers already read the rest of a mixed turn („Ne, Tomas" to the name
# read-back is a correction its NO handler reads): declared, not defaulted.
BY_KIND = "by_kind"
# The reading's signal for a yes or a no with more in the same turn (`reader.read`).
MIXED = "mixed"


@dataclass(frozen=True)
class Question:
    id: str
    # Is this question the one out now? (engine state → bool)
    is_open: Callable[[Any], bool]
    # The expectation for this turn, built from the engine's state.
    expectation: Callable[[Any, Any], Expectation]
    handlers: dict[AnswerKind, Handler]
    # The reading replaces the turn's merged perception call (one model call per turn).
    replaces_perception: bool = True
    # Read by the engine when the turn reaches the question, not in perceive: no model call
    # for a turn an earlier rule takes.
    lazy: bool = False
    # The phase whose question it is (D-31): "intake" | "identify" | "ticket" | "closing" |
    # "inform" | "dialog".
    owner: str = ""
    # Open from its phase's state, not asked: it reads a turn no asked question owns (D-31).
    standing: bool = False
    # A yes or a no with more in the same turn („Ne, Tomas", contract 2.4.2): its own handler,
    # or BY_KIND. None fails the startup check.
    mixed: Handler | str | None = None

    def handler_for(self, reading: Reading) -> Handler:
        if reading.has(MIXED) and callable(self.mixed):
            return self.mixed
        return self.handlers[reading.kind]


def missing_handlers(questions: list[Question]) -> list[str]:
    """One message per question and answer kind (and the mixed turn) without a handler; [] when
    complete."""
    errors = []
    seen: set[str] = set()
    for q in questions:
        if q.id in seen:
            errors.append(f"question {q.id}: registered twice")
        seen.add(q.id)
        if not q.owner:
            errors.append(f"question {q.id}: no owner")
        missing = [k.value for k in AnswerKind if k not in q.handlers]
        if missing:
            errors.append(f"question {q.id}: no handler for {', '.join(missing)}")
        if q.mixed is None or (not callable(q.mixed) and q.mixed != BY_KIND):
            errors.append(f"question {q.id}: no handler for a mixed turn")
    return errors
