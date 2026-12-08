"""The validator (D-29 ④): a reading stands only on the caller's own words.

- the quote of an acting kind is in what the caller said;
- a value is one the caller's words carry (per value type: digits, hours, choices);
- a side fact has an allowed value and its own quote;
- a part (an address said at once) is one the question takes, with its own quote and a value
  the words carry; a part that fails is dropped, the reading stays;
- an LLM-only reading of a kind that would open a one-way door here becomes UNCLEAR — the
  engine asks instead of acting (the T11 rule, once for every question);
- a low-confidence model reading is UNCLEAR.
"""

from __future__ import annotations

import re

from ..contract import limits
from .contracts import AnswerKind, Expectation, Reading

# Kinds that make the engine act on the caller's words: their quote must be there.
QUOTED = (AnswerKind.YES, AnswerKind.NO, AnswerKind.VALUE, AnswerKind.REFUSAL, AnswerKind.FAREWELL)


def _words(text: str) -> list[str]:
    from ..evidence import _fold as fold

    return re.findall(r"\w+", fold(text or ""))


def quoted(quote: str, text: str) -> bool:
    """The quote is the caller's own words: whole words, in order, in the text — „ne" is not
    in „Nežinau"."""
    q, said = _words(quote), _words(text)
    n = len(q)
    return bool(n) and any(said[i : i + n] == q for i in range(len(said) - n + 1))


def unclear(reading: Reading, note: str) -> Reading:
    """The reading becomes a question again; the parts it carried stay (they were checked on
    their own)."""
    notes = reading.notes if note in reading.notes else [*reading.notes, note]
    return reading.model_copy(update={"kind": AnswerKind.UNCLEAR, "value": None, "notes": notes})


def validate(exp: Expectation, text: str, reading: Reading) -> Reading:
    from ..fact_catalog import allowed_map
    from .rules import module_for

    rules = module_for(exp.question_id)
    kept = []
    allowed = allowed_map()
    for fact in reading.side_facts:
        if fact.value in allowed.get(fact.key, set()) and quoted(fact.quote, text):
            kept.append(fact)
    parts = []
    for part in reading.parts:
        if part.key not in exp.parts or not quoted(part.quote, text):
            continue
        checked = rules.check_part(exp, text, part) if hasattr(rules, "check_part") else part
        if checked is not None:
            parts.append(checked)
    notes = reading.notes
    if len(parts) < len(reading.parts) and "part_dropped" not in notes:
        notes = [*notes, "part_dropped"]
    reading = reading.model_copy(update={"side_facts": kept, "parts": parts, "notes": notes})
    if reading.kind in QUOTED and not quoted(reading.quote, text):
        return unclear(reading, "quote_not_in_text")
    if reading.kind == AnswerKind.VALUE:
        if exp.choices is not None and reading.value not in exp.choices:
            return unclear(reading, "value_not_a_choice")
        if not reading.value and not reading.parts:
            return unclear(reading, "value_missing")
        reading = rules.check_value(exp, text, reading)
    if reading.kind == AnswerKind.REFUSAL and reading.value and reading.value not in exp.refusals:
        reading = reading.model_copy(update={"value": None})
    if reading.source == "llm":
        if reading.kind in exp.irreversible:
            # The model's kind stays in the notes: the engine may ask its question again for it.
            said = reading.model_copy(
                update={"notes": [*reading.notes, f"llm_{reading.kind.value}"]}
            )
            return unclear(said, "llm_irreversible")
        if reading.confidence < limits.get("reader_min_confidence"):
            return unclear(reading, "low_confidence")
    return reading
