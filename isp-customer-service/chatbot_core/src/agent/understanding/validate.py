"""The validator (D-29 ④): a reading stands only on the caller's own words.

- the quote of an acting kind is in what the caller said;
- a value is one the caller's words carry (per value type: digits, hours, choices);
- a side fact has an allowed value and its own quote;
- an LLM-only reading of a kind that would open a one-way door here becomes UNCLEAR — the
  engine asks instead of acting (the T11 rule, once for every question);
- a low-confidence model reading is UNCLEAR.
"""

from __future__ import annotations

from ..contract import limits
from .contracts import AnswerKind, Expectation, Reading

# Kinds that make the engine act on the caller's words: their quote must be there.
QUOTED = (AnswerKind.YES, AnswerKind.NO, AnswerKind.VALUE, AnswerKind.REFUSAL, AnswerKind.FAREWELL)


def _fold(text: str) -> str:
    from ..evidence import _fold as fold

    return " ".join(fold(text or "").split())


def unclear(reading: Reading, note: str) -> Reading:
    notes = reading.notes if note in reading.notes else [*reading.notes, note]
    return reading.model_copy(update={"kind": AnswerKind.UNCLEAR, "value": None, "notes": notes})


def validate(exp: Expectation, text: str, reading: Reading) -> Reading:
    from ..fact_catalog import allowed_map
    from .rules.ticket import check_value

    said = _fold(text)
    kept = []
    allowed = allowed_map()
    for fact in reading.side_facts:
        if fact.value in allowed.get(fact.key, set()) and fact.quote and _fold(fact.quote) in said:
            kept.append(fact)
    reading = reading.model_copy(update={"side_facts": kept})
    if reading.kind in QUOTED and not (reading.quote and _fold(reading.quote) in said):
        return unclear(reading, "quote_not_in_text")
    if reading.kind == AnswerKind.VALUE:
        if exp.choices is not None and reading.value not in exp.choices:
            return unclear(reading, "value_not_a_choice")
        if not reading.value:
            return unclear(reading, "value_missing")
        reading = check_value(exp, text, reading)
    if reading.kind == AnswerKind.REFUSAL and reading.value and reading.value not in exp.refusals:
        reading = reading.model_copy(update={"value": None})
    if reading.source == "llm":
        if reading.kind in exp.irreversible:
            return unclear(reading, "llm_irreversible")
        if reading.confidence < limits.get("reader_min_confidence"):
            return unclear(reading, "low_confidence")
    return reading
