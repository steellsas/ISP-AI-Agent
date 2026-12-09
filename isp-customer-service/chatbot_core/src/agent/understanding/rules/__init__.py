"""The rule readers, one module per question family (D-29).

Each module offers `READERS` (question id → reader), `side_facts`, `adjust` and `check_value`;
`check_part` where its questions take several parts. The reader and the validator find the
module by the question id.
"""

from __future__ import annotations

from types import ModuleType


def module_for(question_id: str) -> ModuleType:
    from . import free, identify, ticket

    if question_id in identify.READERS:
        return identify
    return free if question_id in free.READERS else ticket


def readers() -> dict:
    from . import free, identify, ticket

    return {**ticket.READERS, **identify.READERS, **free.READERS}
