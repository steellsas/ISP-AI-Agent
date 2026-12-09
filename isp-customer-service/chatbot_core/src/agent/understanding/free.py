"""The model's word on a free turn without a model call of its own (D2, T23).

The free-turn questions (`rules/free.py`) read with the rules only. Where the rules found no kind
(`rules_nothing`), the turn's merged perception call — when it ran on this utterance — may still say
the caller asked something: that becomes a QUESTION, checked by the validator like any model
reading. The perception call carries no quote, so it never gives a kind that acts on the caller's
words (yes, no, a value, a refusal, a goodbye).
"""

from __future__ import annotations

from typing import Any

from .contracts import AnswerKind, Expectation, Reading
from .rules.free import NOTHING
from .validate import validate

# What the perception call says when the caller asked something.
_ASKED_TYPES = ("question",)
_ASKED_STATUS = ("asks_back",)


def from_perception(
    exp: Expectation, reading: Reading, perception: dict[str, Any] | None
) -> Reading:
    if NOTHING not in reading.notes or not perception:
        return reading
    if perception.get("source") != "llm":
        return reading  # an engine or fast-path read is the rules again
    if (perception.get("utterance") or "").strip() != reading.utterance.strip():
        return reading
    asked = perception.get("turn_type") in _ASKED_TYPES or perception.get("status") in _ASKED_STATUS
    if not asked:
        return reading
    heard = reading.model_copy(
        update={
            "kind": AnswerKind.QUESTION,
            "source": "llm",
            "confidence": float(perception.get("confidence") or 0.0),
            "notes": [*reading.notes, "from_perception"],
        }
    )
    checked = validate(exp, reading.utterance, heard)
    return reading if checked.kind == AnswerKind.UNCLEAR else checked
