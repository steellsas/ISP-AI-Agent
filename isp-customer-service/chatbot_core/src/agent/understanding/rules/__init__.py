"""The rule readers, one module per question family (D-29).

Each module offers `READERS` (question id → reader), `side_facts`, `adjust` and `check_value`;
`check_part` where its questions take several parts, `model_read` where the question's model
reading is its own (the problem gate). The reader and the validator find the
module by the question id.
"""

from __future__ import annotations

from types import ModuleType


def module_for(question_id: str) -> ModuleType:
    from . import free, identify, problem, ticket

    if question_id in identify.READERS:
        return identify
    if question_id in problem.READERS:
        return problem
    return free if question_id in free.READERS else ticket


def readers() -> dict:
    from . import free, identify, problem, ticket

    return {**ticket.READERS, **identify.READERS, **free.READERS, **problem.READERS}
