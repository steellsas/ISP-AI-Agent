"""Turn parts: one caller turn as a list of parts, and how a reading is scored against it (T44).

A part = what kind of thing the caller said, about what, its value and the caller's own words.
No LLM judges anything: a gold part is matched by kind, value and the words the reading quotes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from agent.perceive import parts as agent_parts
from agent.perceive.parts import fold as _fold
from agent.perceive.parts import quote_span

# The kinds whose VALUE carries the meaning; for the others the kind itself says it.
VALUE_KINDS = {"answer", "done", "problem", "correction"}

_OPPOSITES = {
    "yes": "no", "on": "off", "plugged": "unplugged", "found": "not_found",
    "own": "other", "active": "inactive", "tried": "not_working",
}  # fmt: skip
OPPOSITE = {**_OPPOSITES, **{v: k for k, v in _OPPOSITES.items()}}


@dataclass(frozen=True)
class Part:
    kinds: frozenset[str]
    values: frozenset[str] = frozenset()
    about: str = ""
    quote: str | None = None
    hedged: bool = False


# --- The caller's words ----------------------------------------------------------------------


def label_span(utterance: str, words: str) -> frozenset[int]:
    """The word positions a label's `words` touch; a label may name a piece of a word."""
    text, wanted = _fold(utterance), _fold(words)
    covered: set[int] = set()
    start = text.find(wanted)
    while wanted and start >= 0:
        end = start + len(wanted)
        for i, m in enumerate(re.finditer(r"\w+", text)):
            if m.start() < end and m.end() > start:
                covered.add(i)
        start = text.find(wanted, end)
    return frozenset(covered)


# --- Readings as parts -----------------------------------------------------------------------


def _is_fact(value: str) -> bool:
    return "=" in value


def _resolve(value: str, answers: dict[str, str]) -> frozenset[str]:
    """A bare yes / no also means the fact the asked step gives it, and the other way round."""
    out = {value}
    if value in answers:
        out.add(answers[value])
    out |= {label for label in ("yes", "no") if answers.get(label) == value}
    return frozenset(out)


def parse_parts(
    data: Any, answers: dict[str, str], catalogue: dict[str, set[str]], problems: set[str]
) -> list[Part]:
    """The parts format's answer, parsed by the agent's own reader."""
    return [
        Part(
            kinds=frozenset({p.kind}),
            values=_resolve(p.value, answers) if p.value else frozenset(),
            about=p.about,
            quote=p.quote or None,
            hedged=p.hedged,
        )
        for p in agent_parts.parse(data, catalogue, problems)
    ]


# --- Scoring ---------------------------------------------------------------------------------


def _value_ok(kinds: set[str], part: Part, accepted: set[str], step_open: bool) -> bool:
    if kinds - VALUE_KINDS:
        return True
    if "done" in kinds and step_open:
        return True  # the asked instruction was done: that is the whole message
    if part.values & accepted:
        return True
    free = any(not _is_fact(v) and v not in ("yes", "no") for v in accepted)
    return free and not any(_is_fact(v) or v in ("yes", "no") for v in part.values)


def _about_ok(gold: dict, part: Part) -> bool:
    if not gold.get("about_required"):
        return True
    stem = _fold(gold["about"])[:6]
    return stem in _fold(part.about) or any(stem in _fold(v) for v in part.values)


def matches(gold: dict, part: Part, utterance: str, step_open: bool) -> bool:
    kinds = set(gold["kinds"]) & part.kinds
    if not kinds or not _about_ok(gold, part):
        return False
    span = quote_span(utterance, part.quote)
    if span is None or not span & label_span(utterance, gold["words"]):
        return False
    return _value_ok(kinds, part, set(gold["value"]), step_open)


def _step_open(case: dict) -> bool:
    """An instruction waits: its answer is „done“ or „still doing“."""
    return set((case["context"].get("step") or {}).get("options") or ()) == {"done", "waiting"}


def answers_of(case: dict) -> dict[str, str]:
    return (case["context"].get("step") or {}).get("answers") or {}


def reversed_values(case: dict, parts: list[Part]) -> list[str]:
    """Values the caller cannot have meant: the labelled ones and the opposite of a right one.
    The last state counts: an earlier value is no reversal when a later part gives the right
    value of the same fact („pilka … o, nusidažė“). A value whose quote the caller did not say is
    invented, not reversed: the agent drops it."""
    expect, said = case["expect"], case["utterance"]
    parts = [p for p in parts if quote_span(said, p.quote) is not None]
    fine = {v for g in expect["parts"] + expect["optional"] for v in g["value"]}
    never = set(expect["never"])
    for value in fine:
        key, sep, tail = value.partition("=")
        if sep and tail in OPPOSITE:
            never.add(f"{key}={OPPOSITE[tail]}")
    right = {v for g in expect["parts"] for v in g["value"] if _is_fact(v)}
    out = set()
    for i, part in enumerate(parts):
        later = {v for p in parts[i + 1 :] for v in p.values}
        for value in part.values & (never - fine):
            key = value.partition("=")[0]
            if not any(v in right and v.partition("=")[0] == key for v in later):
                out.add(value)
    return sorted(out)


def score(case: dict, parts: list[Part]) -> dict[str, Any]:
    expect, said, step_open = case["expect"], case["utterance"], _step_open(case)
    missing = [g for g in expect["parts"] if not any(matches(g, p, said, step_open) for p in parts)]
    known = expect["parts"] + expect["optional"]
    return {
        "ok": not missing,
        "kind_ok": all(any(set(g["kinds"]) & p.kinds for p in parts) for g in expect["parts"]),
        "found": len(expect["parts"]) - len(missing),
        "total": len(expect["parts"]),
        "missing": [f"{'/'.join(g['kinds'])}: {g['value'][0]}" for g in missing],
        "reversed": reversed_values(case, parts),
        "surplus": sum(
            quote_span(said, p.quote) is not None
            and not any(matches(g, p, said, step_open) for g in known)
            for p in parts
        ),
    }
