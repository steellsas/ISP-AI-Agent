"""What the agent narrates about the Case — `knowledge/narration.yaml` (contract §2.5).

The engine composes every narration from the Case's facts; this file names which facts and
which phrases. A reason before a ticket is chosen by its conditions on the facts, so a phrase
that does not fit them is never said.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from .schema import KNOWLEDGE_DIR, Condition, KnowledgeError, _Model, _read

FILE = KNOWLEDGE_DIR / "narration.yaml"

# Words that say the caller made a choice; a phrase with one needs a `chosen` fact.
CHOICE_MARKS = ("pasirink",)


class MissedRule(_Model):
    when: list[str]
    say: str
    chosen: str | None = None
    group: str | None = None


class Narration(_Model):
    line_facts: list[str] = []
    missed: list[MissedRule] = []


@lru_cache(maxsize=1)
def get() -> Narration:
    errors: list[str] = []
    found = _read(FILE, Narration, errors, KNOWLEDGE_DIR)
    if errors or found is None:
        raise KnowledgeError(errors)
    return found


def reload() -> None:
    get.cache_clear()


def _holds(text: str, facts: dict[str, str]) -> bool:
    """`fact=value`; an engine marker (`_name=value`) is read the same way."""
    marker = text.startswith("_")
    condition = Condition.parse(text[1:] if marker else text)
    fact = f"_{condition.fact}" if marker else condition.fact
    return (
        Condition(fact=fact, value=condition.value, negated=condition.negated).holds(facts) is True
    )


def missed(facts: dict[str, str], said: set[str], derived: set[str]) -> list[str]:
    """The phrase keys of what we could not do, in the file's order.

    `said` are the facts the caller gave, `derived` those the engine worked out from another
    answer: a `chosen` rule holds only for a fact in the first and not in the second.
    """
    keys: list[str] = []
    taken: set[str] = set()
    for rule in get().missed:
        if rule.group and rule.group in taken:
            continue
        if not all(_holds(text, facts) for text in rule.when):
            continue
        if rule.chosen and (rule.chosen not in said or rule.chosen in derived):
            continue
        keys.append(rule.say)
        if rule.group:
            taken.add(rule.group)
    return keys


def check(values: dict[str, set[str]], locale: Any) -> list[str]:
    """The file against the fact vocabulary and the locale."""
    errors: list[str] = []
    where = FILE.name
    try:
        spec = get()
    except KnowledgeError as e:
        return list(e.errors)
    for fact in spec.line_facts:
        if fact not in values:
            errors.append(f"{where}: line_facts: unknown fact '{fact}'")
    for i, rule in enumerate(spec.missed):
        here = f"{where}: missed.{i}"
        for text in rule.when:
            marker = text.startswith("_")
            try:
                condition = Condition.parse(text[1:] if marker else text)
            except ValueError as e:
                errors.append(f"{here}: {e}")
                continue
            fact = condition.fact
            if not marker and fact not in values:
                errors.append(f"{here}: unknown fact '{fact}' in '{text}'")
        if rule.chosen and rule.chosen not in values:
            errors.append(f"{here}: chosen: unknown fact '{rule.chosen}'")
        if not locale.has(rule.say):
            errors.append(f"{here}: phrase '{rule.say}' is missing")
            continue
        if not rule.chosen and any(m in locale.phrases[rule.say].lower() for m in CHOICE_MARKS):
            errors.append(f"{here}: '{rule.say}' says the caller chose, but names no `chosen` fact")
    return errors
