"""The rule readers, one module per question family (D-29).

Each module offers `READERS` (question id → reader), `side_facts`, `adjust` and `check_value`;
`check_part` where its questions take several parts. The reader and the validator find the
module by the question id.
"""

from __future__ import annotations

from types import ModuleType


def module_for(question_id: str) -> ModuleType:
    from . import identify, ticket

    return identify if question_id in identify.READERS else ticket


def readers() -> dict:
    from . import identify, ticket

    return {**ticket.READERS, **identify.READERS}
