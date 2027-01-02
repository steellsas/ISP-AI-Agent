"""Contradictions, and the ONE question that settles them (D-05).

Wave 3 took the belief machine away — the Case holds candidates over facts, so nothing
"activates", "doubts" or "settles" a single hypothesis any more. What remains was never
about a hypothesis: when the caller's words contradict what the call already established,
the engine ASKS ("sakėte X, dabar Y — kaip yra iš tiesų?") instead of choosing silently.
The reading layer and the analyst both use it.
"""

from __future__ import annotations


def doubt(state, rt, kind: str, key: str, before, now, source: str = "client") -> bool:
    """Put the belief in doubt; False when another contradiction is already open."""
    from ..evidence import Contradiction

    if state.diagnosis.contradiction is not None:
        return False
    state.diagnosis.contradiction = Contradiction(
        kind=kind,
        source=source,
        fact_key=key,
        before_value=None if before is None else str(before),
        now_value=None if now is None else str(now),
    )
    rt.tracer.emit("hypothesis", status="doubt", kind=kind, key=key, before=before, now=now)
    return True


def due(state, kind: str):
    """The contradiction of `kind` whose confirm question is due, or None."""
    c = state.diagnosis.contradiction
    return c if c is not None and c.kind == kind and not c.asked else None


def ask(state, rt, kind: str):
    """Mark the due confirm question of `kind` as out (confirming); the contradiction."""
    c = due(state, kind)
    if c is not None:
        c.asked = True
        c.asks += 1
        rt.tracer.emit("hypothesis", status="confirming", kind=kind, key=c.fact_key)
    return c


def unask(state, rt) -> None:
    """The confirm question lost the turn before it was spoken: it is due again."""
    c = state.diagnosis.contradiction
    if c is not None and c.asked:
        c.asked = False
        c.asks -= 1
        rt.tracer.emit("hypothesis", status="doubt", kind=c.kind, key=c.fact_key, unsaid=True)


def drop(state, rt, kind: str, reason: str) -> None:
    """Write the due contradiction of `kind` off without asking: the caller's newest value
    stands, whichever reader heard it."""
    c = due(state, kind)
    if c is None:
        return
    entry = state.diagnosis.evidence.get(c.fact_key)
    flagged = entry is not None and entry.get("conflict")
    if flagged:
        entry["value"] = entry.pop("pending", entry.get("value"))
        entry["conflict"] = False
    _write_off(state, rt, c, reason)
    if c.kind == "conflict" and not flagged and reason != "no_words":
        from ..ledger import record_client

        record_client(state, rt, c.fact_key, c.now_value, confirmed=True)


def over(state, rt, reason: str) -> str | None:
    """The call moved on (another fault, the registration, a reopened call): the caller's two
    values of a fact are not asked about any more, due or out. Which one is true stayed unclear,
    so neither is a fact (contract 2.1). Returns the fact that is open again."""
    from ..ledger import forget

    c = state.diagnosis.contradiction
    if c is None or c.kind != "conflict":
        return None
    _write_off(state, rt, c, reason)
    forget(state, c.fact_key)
    return c.fact_key


def _write_off(state, rt, c, reason: str) -> None:
    state.diagnosis.contradiction = None
    if c.kind == "conflict":
        weigh(state, c.fact_key, c.before_value, c.now_value)
    rt.tracer.emit("hypothesis", status="dropped", kind=c.kind, key=c.fact_key, reason=reason)


def weigh(state, key: str, *values) -> None:
    """These values of the fact were weighed: the same pair is not asked about again."""
    weighed = state.diagnosis.conflicts_settled.setdefault(key, [])
    for value in values:
        if value is not None and str(value) not in weighed:
            weighed.append(str(value))


def stay_open(state, c, *, waiting: bool, asking: bool) -> bool:
    """The caller did not say which value is true: does the question stay open?

    „Palaukit": yes, the Case waits and ends the waiting (`_wait_on_the_conflict`). A question of
    theirs: it is answered, and ours still takes the answer that follows. No answer after that:
    ours is said again."""
    if waiting:
        state.diagnosis.contradiction = c
        return True
    if asking and not c.broke_off and _may_ask_again(c):
        state.diagnosis.contradiction = c.model_copy(update={"broke_off": True})
        return True
    return bool(c.broke_off) and say_again(state, c)


def _may_ask_again(c) -> bool:
    from ..contract import limits

    return c.asks < limits.get("conflict_asks_max")


def say_again(state, c) -> bool:
    """The question is due once more, `conflict_asks_max` times in all."""
    if not _may_ask_again(c):
        return False
    state.diagnosis.contradiction = c.model_copy(update={"asked": False, "broke_off": False})
    return True


def give_up(state, rt, c) -> None:
    """Which value is true stayed unclear: neither is a fact, and what asks for it is open."""
    from ..ledger import forget

    state.diagnosis.contradiction = None
    forget(state, c.fact_key)
    state.turn.unsettled_fact = c.fact_key
    weigh(state, c.fact_key, c.before_value, c.now_value)
    rt.tracer.emit("evidence", action="conflict_unclear", key=c.fact_key)


def answered(state, rt, kind: str):
    """The contradiction of `kind` whose question was out — taken (the belief is active
    again once the answer is read), or None."""
    c = state.diagnosis.contradiction
    if c is None or c.kind != kind or not c.asked:
        return None
    state.diagnosis.contradiction = None
    rt.tracer.emit("hypothesis", status="active", kind=kind, key=c.fact_key)
    return c
