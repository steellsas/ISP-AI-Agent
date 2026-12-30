"""Every question of a fault: what the Case does with each kind of answer (contract 2.1).

The questions come from the catalogue — the cards' `needs` and the steps of their solutions — so
a new card is covered, or stops the service at start (`problems`). Their answers are read by the
Case (`case_rule`), not by the layer: they are not in `dispatch.questions()`, which decides who
reads a turn (D-31).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ... import modules
from ...contract import cards as catalog
from ...contract.locale import phrase_or, vocab_map
from ...understanding.contracts import AnswerKind
from . import case_rule, clarify, head

_K = AnswerKind
# The answer is taken, the card goes on.
_TAKEN = {_K.YES: case_rule._absorb, _K.NO: case_rule._absorb, _K.VALUE: case_rule._absorb}
# The same for every fault question: theirs is answered first, a goodbye is asked about, a fact
# of another question is kept and the question stands.
_COMMON = {
    _K.QUESTION: case_rule._asks_us,
    _K.FAREWELL: head._wants_to_end,
    _K.OTHER_ANSWER: case_rule._heard_later,
}
STEP = {
    **_TAKEN,
    **_COMMON,
    _K.REFUSAL: case_rule._step_refused,
    _K.UNCLEAR: case_rule._answer_was_unclear,
}
NEED = {
    **STEP,
    _K.YES: case_rule._learn,
    _K.NO: case_rule._learn,
    _K.VALUE: case_rule._learn,
    _K.REFUSAL: case_rule._unclear_need,
    _K.UNCLEAR: case_rule._unclear_need,
}
# On the caller's own device an unclear answer is met with other words, not with a rung.
PATIENT = {**STEP, _K.UNCLEAR: case_rule._guided_variant}


@dataclass(frozen=True)
class CaseQuestion:
    id: str  # the fact, or `_step_<module>` for an instruction (`clarify.question_id`)
    where: str  # the card's need or the module that asks it
    reactions: dict[AnswerKind, Callable[..., Any]]
    ladder: bool = True
    module: str | None = None


def case_questions() -> list[CaseQuestion]:
    """Every question and instruction the cards can put to the caller."""
    found: dict[tuple[str, str], CaseQuestion] = {}

    def add(question: CaseQuestion) -> None:
        found.setdefault((question.id, question.where), question)

    for card in catalog.cards().values():
        for fact, need in card.needs.items():
            if need.ask:
                add(CaseQuestion(fact, f"{card.fault}.needs.{fact}", NEED))
        for solution in card.solution:
            for call in solution.steps:
                question = _of_step(call)
                if question is not None:
                    add(question)
    own_way = clarify.config().get("own_way") or []
    return [q for q in found.values() if q.module not in own_way]


def _of_step(call: Any) -> CaseQuestion | None:
    spec = catalog.module(call.module)
    if spec is None or spec.kind not in ("ask", "instruct", "verify"):
        return None
    step = modules.plan_step(call)
    fact = "restored" if spec.kind == "verify" else (step.awaits if step is not None else None)
    question = clarify.question_id(fact, call.module)
    if clarify.patient(call.module):
        return CaseQuestion(question, call.module, PATIENT, ladder=False, module=call.module)
    return CaseQuestion(question, call.module, STEP, module=call.module)


def problems(questions: list[CaseQuestion] | None = None) -> list[str]:
    """What a fault question lacks: a reaction, a sentence of the ladder, the words that answer
    its choice. [] when complete."""
    errors = []
    for q in case_questions() if questions is None else questions:
        missing = [k.value for k in AnswerKind if not callable(q.reactions.get(k))]
        if missing:
            errors.append(f"fault question {q.where}: no reaction for {', '.join(missing)}")
        if not q.ladder:
            if not clarify.patient_groups(q.module):
                errors.append(f"fault question {q.where}: nothing says what stayed unclear")
            continue
        lacking = [name for name in _texts(q.id) if not _has(name)]
        if lacking:
            errors.append(f"fault question {q.where}: no text {', '.join(lacking)}")
        words = "_step" if q.id.startswith("_step_") else q.id
        if words not in vocab_map("clarify_answers"):
            errors.append(f"fault question {q.where}: no `clarify_answers.{words}`")
    return errors


def _texts(question: str) -> list[str]:
    if question.startswith("_step_"):
        base = f"case.clarify.step.{question[6:]}"
        return [f"{base}.done", f"{base}.look"]
    base = f"case.clarify.question.{question}"
    texts = [f"{base}.choose", f"{base}.other"]
    return texts if clarify.why(question) == "conclude" else [*texts, f"{base}.what"]


def _has(name: str) -> bool:
    return bool(phrase_or(name, None))
