"""The reader (D-29): `read(expectation, text) → Reading`.

① the text as heard (numbers spoken as words are read by the value parsers); ② the rule readers
for closed short answers — a STRONG rule reading is final and costs no model call; ③ one LLM call
with the expectation's kinds as a closed set; ④ the validator. When the model cannot read the
turn (off, failed, unclear), a weak rule reading stands, else UNCLEAR.
"""

from __future__ import annotations

import logging
import os
from typing import Any

from pydantic import BaseModel, Field

from ..contract import limits
from .contracts import AnswerKind, Expectation, Reading, SideFact
from .validate import validate

logger = logging.getLogger(__name__)


def _rule_readers() -> dict[str, Any]:
    from .rules.ticket import READERS

    return READERS


def llm_enabled() -> bool:
    """The same switches as the perception pass: CLASSIFIER=off (tests) and UNDERSTAND=off
    stop every model reading."""
    from ..perceive.understand import enabled

    return enabled()


def read(exp: Expectation, text: str | None, *, model: str | None = None) -> Reading:
    from .rules.ticket import adjust, side_facts

    text = (text or "").strip()
    if not text:
        return Reading(question_id=exp.question_id, kind=AnswerKind.UNCLEAR, notes=["empty"])
    reader = _rule_readers().get(exp.question_id)
    ruled = reader(exp, text) if reader else None
    facts = side_facts(exp, text)
    final: Reading | None = None
    if ruled is not None and ruled[1]:
        final = ruled[0]
    else:
        llm = _llm_read(exp, text, model) if exp.use_llm and llm_enabled() else None
        if llm is not None:
            llm = adjust(exp, text, validate(exp, text, llm))
            facts = _merge(facts, llm.side_facts)
        if llm is not None and llm.kind != AnswerKind.UNCLEAR:
            final = llm
        elif ruled is not None:
            final = ruled[0].model_copy(update={"notes": llm.notes if llm else []})
        elif llm is not None:
            final = llm
    if final is None:
        final = Reading(
            question_id=exp.question_id, kind=AnswerKind.UNCLEAR, quote="", utterance=text
        )
    final = adjust(exp, text, final)
    return final.model_copy(
        update={"side_facts": _merge(facts, final.side_facts), "utterance": text}
    )


def _merge(a: list[SideFact], b: list[SideFact]) -> list[SideFact]:
    seen = {f.key for f in a}
    return [*a, *(f for f in b if f.key not in seen)]


class _ModelSideFact(BaseModel):
    key: str
    value: Any = None
    quote: Any = ""


class _ModelReading(BaseModel):
    kind: AnswerKind
    value: Any = None
    quote: Any = ""
    confidence: float = 0.0  # no confidence given: below any threshold, asked again
    side_facts: list[_ModelSideFact] = Field(default_factory=list)


def kinds_for(exp: Expectation) -> list[str]:
    return [k.value for k in AnswerKind]


def schema_for(exp: Expectation) -> dict[str, Any]:
    """The JSON schema of the model's answer for THIS question: the kinds as a closed set, the
    value from the choices when the question has them."""
    value: dict[str, Any] = {"type": ["string", "null"]}
    if exp.choices:
        value = {"enum": [*exp.choices, None]}
    return {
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
        utterance=text,
    )
