"""The reader (D-29): `read(expectation, text) → Reading`.

① the text as heard (numbers spoken as words are read by the value parsers); ② the rule readers
for closed short answers — a STRONG rule reading is final and costs no model call; ③ one LLM call
with the expectation's kinds as a closed set; ④ the validator; ⑤ the guard before a one-way step
(`guard.py`). When the model cannot read the
turn (off, failed, unclear), a weak rule reading stands, else UNCLEAR.
"""

from __future__ import annotations

import logging
import os
from typing import Any

from pydantic import BaseModel, Field

from ..contract import limits
from . import guard
from .contracts import AnswerKind, Expectation, Part, Reading, SideFact
from .validate import unclear, validate

logger = logging.getLogger(__name__)


def _rule_readers() -> dict[str, Any]:
    from .rules import readers

    return readers()


def llm_enabled() -> bool:
    """The same switches as the perception pass: CLASSIFIER=off (tests) and UNDERSTAND=off
    stop every model reading."""
    from ..perceive.understand import enabled

    return enabled()


def read(exp: Expectation, text: str | None, *, model: str | None = None) -> Reading:
    from .rules import module_for

    rules = module_for(exp.question_id)
    text = (text or "").strip()
    if not text:
        return Reading(question_id=exp.question_id, kind=AnswerKind.UNCLEAR, notes=["empty"])
    reader = rules.READERS.get(exp.question_id)
    ruled = reader(exp, text) if reader else None
    facts = rules.side_facts(exp, text)
    final: Reading | None = None
    if ruled is not None and ruled[1]:
        final = ruled[0]
    else:
        # A question family may read the model its own way (`model_read`); else one reader call.
        model_read = getattr(rules, "model_read", None) or _llm_read
        llm = model_read(exp, text, model) if exp.use_llm and llm_enabled() else None
        agreed = None
        if llm is not None:
            agreed = _consensus(exp, ruled[0] if ruled else None, llm)
            llm = rules.adjust(exp, text, validate(exp, text, llm))
            facts = _merge(facts, llm.side_facts)
        if agreed is not None:
            final = agreed
        elif llm is not None and llm.kind != AnswerKind.UNCLEAR:
            final = llm
        elif ruled is not None:
            final = ruled[0].model_copy(update={"notes": llm.notes if llm else []})
        elif llm is not None:
            final = llm
        if final is not None and ruled is not None:
            # What the rules read (parts, signals) stays; the model adds what they did not.
            final = final.model_copy(
                update={
                    "parts": _parts(ruled[0], llm if llm is not None else final),
                    "signals": _signals(ruled[0], final),
                }
            )
    if final is None:
        final = Reading(
            question_id=exp.question_id, kind=AnswerKind.UNCLEAR, quote="", utterance=text
        )
    final = rules.adjust(exp, text, final)

    def reread(words: str) -> Reading | None:
        again = reader(exp, words) if reader else None
        return again[0] if again else None

    final = guard.check(exp, text, final, reread)
    return final.model_copy(
        update={
            "side_facts": _merge(facts, final.side_facts),
            "utterance": text,
            "signals": _mixed(final, text),
        }
    )


def _mixed(reading: Reading, text: str) -> list[str]:
    """A yes or a no with more in the same turn is marked: its question's mixed handler reads it
    (contract 2.4.2)."""
    from ..perceive.detectors import carries_more
    from .questions import MIXED

    if reading.kind not in (AnswerKind.YES, AnswerKind.NO) or MIXED in reading.signals:
        return reading.signals
    return [*reading.signals, MIXED] if carries_more(text) else reading.signals


def _consensus(exp: Expectation, ruled: Reading | None, llm: Reading) -> Reading | None:
    """A yes / no the rules read in a longer reply (`exp.consensus`): the model agreeing keeps
    the caller's own word; the model reading the opposite makes it a question again. None: the
    model's reading goes on as usual."""
    yes_no = (AnswerKind.YES, AnswerKind.NO)
    if not exp.consensus or ruled is None or ruled.kind not in yes_no:
        return None
    if llm.kind == ruled.kind:
        return ruled.model_copy(update={"notes": [*ruled.notes, "llm_agrees"]})
    if llm.kind in yes_no:
        return unclear(ruled, "rule_llm_conflict")
    return None


def _parts(ruled: Reading, other: Reading | None) -> list[Part]:
    """The rules' parts first; the model adds only the parts the rules did not read."""
    seen = {p.key for p in ruled.parts}
    extra = [p for p in (other.parts if other else []) if p.key not in seen]
    return [*ruled.parts, *extra]


def _signals(ruled: Reading, other: Reading) -> list[str]:
    return [*ruled.signals, *(s for s in other.signals if s not in ruled.signals)]


def _merge(a: list[SideFact], b: list[SideFact]) -> list[SideFact]:
    seen = {f.key for f in a}
    return [*a, *(f for f in b if f.key not in seen)]


class _ModelSideFact(BaseModel):
    key: str
    value: Any = None
    quote: Any = ""


class _ModelPart(BaseModel):
    key: str
    value: Any = None
    quote: Any = ""
    confidence: float = 0.0


class _ModelReading(BaseModel):
    kind: AnswerKind
    value: Any = None
    quote: Any = ""
    confidence: float = 0.0  # no confidence given: below any threshold, asked again
    side_facts: list[_ModelSideFact] = Field(default_factory=list)
    parts: list[_ModelPart] = Field(default_factory=list)


def kinds_for(exp: Expectation) -> list[str]:
    return [k.value for k in AnswerKind]


def schema_for(exp: Expectation) -> dict[str, Any]:
    """The JSON schema of the model's answer for THIS question: the kinds as a closed set, the
    value from the choices when the question has them."""
    value: dict[str, Any] = {"type": ["string", "null"]}
    if exp.choices:
        value = {"enum": [*exp.choices, None]}
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "kind": {"enum": kinds_for(exp)},
            "value": value,
            "quote": {"type": "string"},
            "confidence": {"type": "number"},
            "side_facts": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "key": {"type": "string"},
                        "value": {"type": "string"},
                        "quote": {"type": "string"},
                    },
                    "required": ["key", "value", "quote"],
                },
            },
        },
        "required": ["kind", "value", "quote", "confidence", "side_facts"],
    }
    if exp.parts:
        schema["properties"]["parts"] = {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "key": {"enum": exp.parts},
                    "value": {"type": "string"},
                    "quote": {"type": "string"},
                    "confidence": {"type": "number"},
                },
                "required": ["key", "value", "quote", "confidence"],
            },
        }
        schema["required"].append("parts")
    return schema


def response_format(exp: Expectation) -> dict[str, Any] | None:
    """`READER_RESPONSE_FORMAT=json_schema` sends the schema to the provider; otherwise the
    client's JSON mode (json_object) and the Pydantic check below."""
    if os.getenv("READER_RESPONSE_FORMAT", "json_object").strip().lower() != "json_schema":
        return None
    return {
        "type": "json_schema",
        "json_schema": {"name": "reading", "schema": schema_for(exp), "strict": False},
    }


def system_prompt(exp: Expectation) -> str:
    from ..fact_catalog import prompt_listing
    from ..prompts import load_node_prompt

    refusals = ", ".join(exp.refusals) if exp.refusals else "null"
    choices = ", ".join(exp.choices) if exp.choices else "-"
    return (
        load_node_prompt("sensors/reader")
        .replace("<<anchor>>", exp.anchor or "")
        .replace("<<task>>", load_node_prompt(f"sensors/reader/{exp.question_id}"))
        .replace("<<kinds>>", "|".join(kinds_for(exp)))
        .replace("<<choices>>", choices)
        .replace("<<refusals>>", refusals)
        .replace("<<allowed>>", prompt_listing())
        .strip()
    )


def _llm_read(exp: Expectation, text: str, model: str | None) -> Reading | None:
    """One model call; None on any failure (the rules or UNCLEAR stand)."""
    from ..perceive.understand import perception_model

    try:
        from src.services.llm.client import llm_json_completion

        data = llm_json_completion(
            messages=[
                {"role": "system", "content": system_prompt(exp)},
                {"role": "user", "content": text[:400]},
            ],
            model=perception_model(model),
            role="reader",
            temperature=limits.get("perception_temperature"),
            max_tokens=limits.get("reader_max_tokens"),
            validate_schema=_ModelReading,
            response_format=response_format(exp),
        )
        out = _ModelReading.model_validate(data)
    except Exception as e:  # any failure -> rules / UNCLEAR
        logger.warning(f"reader failed: {e}")
        return None

    def _text(value: Any) -> str:
        if isinstance(value, list):
            value = " ".join(str(v) for v in value)
        return "" if value in (None, "null") else str(value).strip()

    return Reading(
        question_id=exp.question_id,
        kind=out.kind,
        value=_text(out.value)[:80] or None,
        quote=_text(out.quote)[:200],
        source="llm",
        confidence=max(0.0, min(1.0, float(out.confidence))),
        side_facts=[
            SideFact(key=f.key, value=_text(f.value), quote=_text(f.quote)[:200])
            for f in out.side_facts
            if _text(f.value)
        ],
        parts=[
            Part(
                key=p.key,
                value=_text(p.value)[:80],
                quote=_text(p.quote)[:200],
                confidence=max(0.0, min(1.0, float(p.confidence))),
            )
            for p in out.parts
            if _text(p.value)
        ],
        utterance=text,
    )
