"""The contracts between the engine and the understanding layer (D-29)."""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field


class AnswerKind(StrEnum):
    YES = "yes"
    NO = "no"
    VALUE = "value"  # a value for the slot the question waits for
    QUESTION = "question"  # the caller asks us something
    REFUSAL = "refusal"  # will not answer / does not want it
    FAREWELL = "farewell"  # wants to end the call
    OTHER_ANSWER = "other_answer"  # answers another question or says a fact out of turn
    UNCLEAR = "unclear"  # not understood: ask again in other words


Expects = Literal["yes_no", "value", "yes_no_or_value", "choice", "open"]
Source = Literal["rule", "llm"]


class SideFact(BaseModel):
    """A fact said out of turn, with the caller's words for it."""

    key: str
    value: str
    quote: str = ""


class Part(BaseModel):
    """One value of a question that takes several at once (an address: city, street, house,
    flat; an account code; a name), with the caller's words for it."""

    key: str
    value: str
    quote: str = ""
    confidence: float = 1.0


class Expectation(BaseModel):
    """What the engine waits for — engine to layer."""

    question_id: str
    expects: Expects
    value_type: str | None = None  # "phone", "hours", …
    choices: list[str] | None = None
    # The agent's last words, for context and for the LLM.
    anchor: str = ""
    # The refusals this question tells apart (REFUSAL.value): "no_ticket", "keep_solving", …
    refusals: list[str] = Field(default_factory=list)
    # The kinds that take a one-way step here (register, end the call). Read by the LLM alone
    # (`validate`), or taken back or put off in the same turn (`guard`), they become UNCLEAR:
    # a clarifying question.
    irreversible: list[AnswerKind] = Field(default_factory=list)
    # Whether the LLM may read what the rules could not (False: rules only, no model cost).
    use_llm: bool = True
    # What the readers may need from the engine's state, as plain values (a pending number, a
    # flag) — never the state itself.
    context: dict[str, Any] = Field(default_factory=dict)
    # Answers to the steps already walked that would be a finding: {"module", "args"} each.
    listen: list[dict[str, Any]] = Field(default_factory=list)
    # The parts the model may read for this question (`Reading.parts` keys): [] for a
    # one-value question.
    parts: list[str] = Field(default_factory=list)
    # A yes / no the rules read in a longer reply stands only when the model does not read the
    # opposite: a disagreement is asked again („… — ar teisingai?").
    consensus: bool = False


class Reading(BaseModel):
    """What the caller said, typed — layer to engine."""

    question_id: str
    kind: AnswerKind
    value: str | None = None
    quote: str = ""
    source: Source = "rule"
    confidence: float = 1.0
    side_facts: list[SideFact] = Field(default_factory=list)
    # The values of a several-part answer (an address said at once), each with its quote.
    parts: list[Part] = Field(default_factory=list)
    # What the rules noticed that is no answer kind: „tas pats", „palaukit", the code named…
    # A closed set per question family (`understanding/rules/identify.py`).
    signals: list[str] = Field(default_factory=list)
    # Why the validator changed a reading ("llm_irreversible", "quote_not_in_text", …).
    notes: list[str] = Field(default_factory=list)
    # The utterance this reading belongs to.
    utterance: str = ""

    def facts(self) -> dict[str, str]:
        return {f.key: f.value for f in self.side_facts}

    def part(self, key: str) -> str | None:
        return next((p.value for p in self.parts if p.key == key), None)

    def has(self, signal: str) -> bool:
        return signal in self.signals
