"""What it means when the caller's value of a fact differs from the one they gave before (D-05).

One rule for every path a value comes by (`ledger.record_client`, `perceive/evidence.py`): what
the caller explains stands, what nobody explains is asked about once.

    CORRECTION   they took the old value back („ai ne", „apsirikau", „ne, dega")
    ANSWER       the question about this very fact was out
    STATE        the thing itself changed („dabar dega"), or our own step changed it
    UNEXPLAINED  none of these: the engine asks which one is true

Facts are named by the cards and modules, never here.
"""

from __future__ import annotations

import re
from typing import Any

from ..contract.locale import vocab

CORRECTION, ANSWER, STATE, UNEXPLAINED = "correction", "answer", "state", "unexplained"


def kind(state: Any, fact: str) -> str:
    """How this turn's words explain the new value of a fact they told us before."""
    if _asked_about(state, fact):
        return ANSWER
    heard = state.dialog.last_heard
    if _corrects(state, heard):
        return CORRECTION
    if _is_checked_now(fact) or _we_changed(state, fact) or _says_now(heard):
        return STATE
    return UNEXPLAINED


def to_ask(state: Any, fact: str, before: Any, now: Any) -> bool:
    """Is this change one the caller must settle: nobody explained it, it matters to the open
    cards, both values can be said, and the pair was not weighed already."""
    if before is None or now is None or before == now or fact in _own_choice():
        return False
    weighed = state.diagnosis.conflicts_settled.get(fact, ())
    if str(before) in weighed and str(now) in weighed:
        return False
    if not _said_as(fact, str(before)) or not _said_as(fact, str(now)):
        return False
    return matters(state, fact, str(before)) and kind(state, fact) == UNEXPLAINED


def matters(state: Any, fact: str, before: str | None = None) -> bool:
    """Does the fact decide anything: a card asks for it, or the branch being walked reads it?
    A value its card says tells nothing („nežinau") contradicts nothing."""
    from ..contract import cards as catalog
    from ..evidence import spec_for

    item = ((spec_for(None) or {}).get("client") or {}).get(fact)
    if item is not None:
        return before not in item.get("tells_nothing", ())
    card = catalog.card(state.case.fault) if state.case.fault else None
    if card is None or state.case.solution is None:
        return False
    return fact in _read_by(card.solution[state.case.solution])


def _read_by(solution: Any) -> set[str]:
    from ..contract.schema import Condition

    texts = list(solution.when)
    for step in solution.steps:
        for field in ("done_when", "skip_when", "run_when"):
            texts += getattr(step, field, None) or []
    return {Condition.parse(t).fact for t in texts}


def _own_choice() -> frozenset[str]:
    """What the caller wants or can do now: a change of mind is no contradiction."""
    from ..decide.rules.clarify import config

    return frozenset(config().get("own_choice") or ())


def _said_as(fact: str, value: str) -> str | None:
    from ..fact_catalog import said_back

    return said_back(fact, value)


def _asked_about(state: Any, fact: str) -> bool:
    case = state.case
    if state.turn.settled_fact == fact or state.diagnosis.pending_evidence_key == fact:
        return True
    if (case.confirming or {}).get("fact") == fact:
        return True
    if (case.clarify or {}).get("question") == fact:
        return True
    return case.awaiting == fact and (case.solution is None or case.step_said == case.step)


def _corrects(state: Any, text: str | None) -> bool:
    """„Ai ne", „apsirikau"; also „Ne, dega" when no other question is out that the „ne" could
    answer. „Ne, aš sakiau…" objects to us and explains nothing."""
    from ..perceive.detectors import correction, objects_to_us, opens_with_correction

    if objects_to_us(text) is not None:
        return False
    if correction(text) is not None or opens_with_correction(text) is not None:
        return True
    if state.case.awaiting:
        return False
    return bool(re.match(r"\W*ne\s*[,.;!]\s*\w", text or "", re.IGNORECASE))


def _says_now(text: str | None) -> bool:
    """„Dabar dega", „jau užsidegė", said and not asked. The „jau" of „aš jau sakiau" tells about
    their words, not about the thing."""
    from ..perceive.detectors import starts_a_word, statements_only

    said = [f"{verb} " for verb in vocab("objection_verbs")]
    return any(
        starts_a_word(clause, vocab("changed_now")) and not starts_a_word(clause, said)
        for clause in re.split(r"[,.;!?…]+", statements_only(text) or "")
    )


def _is_checked_now(fact: str) -> bool:
    """A check reads how it is NOW: the „neveikia" of an earlier check contradicts nothing."""
    from ..contract import cards as catalog

    return any(
        stated.split("=", 1)[0] == fact
        for spec in catalog.modules().values()
        if spec.kind == "verify"
        for stated in (spec.answers or {}).values()
    )


def _we_changed(state: Any, fact: str) -> bool:
    """We asked the caller to change it: the step is out or done (a module's `changes`)."""
    from ..contract import cards as catalog

    case = state.case
    done = {key.split(":", 1)[0] for key in case.done_steps or []}
    card = catalog.card(case.fault) if case.fault else None
    if card is not None and case.solution is not None:
        steps = card.solution[case.solution].steps
        said = case.step + 1 if case.step_said == case.step else case.step
        done |= {steps[i].module for i in range(max(0, case.step - 1), min(said, len(steps)))}
    return any(fact in (spec.changes or []) for m in done if (spec := catalog.module(m)))


__all__ = ["ANSWER", "CORRECTION", "STATE", "UNEXPLAINED", "kind", "matters", "to_ask"]
