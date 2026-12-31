"""The facts of a call, in one flat view (wave 3d).

`case.py` is a pure function of facts and `modules.py` is a pure function of a module call.
This is the only place that knows about the call's state, so the reasoning stays testable
as a table.

Two things feed the ledger:

    telemetry   a probe's signals, read through knowledge/signals.yaml
    the caller  what they told us, written as the fault cards name it

Telemetry is the arbiter (D-07): a reading overwrites what words established, never the
other way round. What we could not get at all is recorded too — a question the caller could
not answer is a fact about the call, and it stops the engine asking it forever.
"""

from __future__ import annotations

from typing import Any

from .contract.locale import maybe_phrase  # noqa: F401  (kept for the engine's use)
from .facts import LINE_DEVICE, facts_from_signals

TELEMETRY = "telemetry"
CLIENT = "client"
# Nobody could tell us and the card said what to carry on with (`assume`): a fact like any
# other for the cards, but its source is named so the caller and the ticket hear the truth.
ASSUMED = "assumed"


def facts_of(state: Any) -> dict[str, str]:
    """Everything the cards may reason over right now."""
    return dict(state.case.facts)


def record_telemetry(state: Any, rt: Any, signals: dict[str, Any] | None) -> dict[str, str]:
    """Fold a probe's reading into the ledger. Returns what changed, so the engine can say
    what it just learned instead of repeating the whole picture."""
    read = facts_from_signals(signals)
    changed = {k: v for k, v in read.items() if state.case.facts.get(k) != v}
    state.case.facts.update(read)
    if read.get("device_seen") != "yes" or read.get("device_registered") != "match":
        # The bound device is gone from the line or another one is there: the line facts are
        # about the router again.
        state.case.facts.pop(LINE_DEVICE, None)
    # A fact we can now see is no longer a fact we failed to get.
    state.case.unavailable = [f for f in state.case.unavailable if f not in read]
    # A fresh reading is what a verification was waiting for.
    state.case.awaiting_probe = False
    if changed and rt is not None:
        rt.tracer.emit("facts", source=TELEMETRY, changed=changed)
    return changed


def record_bound(state: Any, rt: Any, device: str) -> None:
    """The engine bound the device the line shows to the caller's port. The check after the
    bind reads the line without folding it into the ledger, so the reading from before it
    (`device_registered=foreign`) would stay; the bind's own result is what the line shows now.
    A bound computer is named, so the facts are said about it, not the router (#153)."""
    state.case.facts["device_registered"] = "match"
    if device and device != "router":
        state.case.facts[LINE_DEVICE] = device
    else:
        state.case.facts.pop(LINE_DEVICE, None)
    if rt is not None:
        rt.tracer.emit(
            "facts",
            source="engine",
            changed={"device_registered": "match", LINE_DEVICE: device or "router"},
        )


def fixing_words(state: Any) -> tuple[str, ...]:
    """The words for the caller's own device this fix is about (the phone, the computer)."""
    from .contract.locale import vocab

    device = state.case.facts.get("fail_device")
    if device not in ("phone", "computer"):
        return ()
    return tuple(vocab(f"answers_healthy_to_router_fail_device_{device}"))


def _result_asked(state: Any) -> bool:
    """Is „ar internetas veikia?" out — the check's question, or our „… — ar teisingai?"?"""
    from .contract import cards as catalog

    case = state.case
    if case.technician_offer in ("asked", "clarify") or state.turn.answers_offer:
        return False  # „Taip" to „meistrą ar pabandome kartu?" is no result
    if (case.confirming or {}).get("fact") == "restored":
        return True
    card = catalog.card(case.fault) if case.fault else None
    if card is None or case.solution is None or case.step_said != case.step:
        return False
    steps = card.solution[case.solution].steps
    return 0 <= case.step < len(steps) and steps[case.step].module == "verify"


# Why a value is held: „Taip" to „greitai, lėtai ar visai neatsidaro?" names none of them.
CHOSE_NOTHING = "chose_nothing"


def _doubt_stands(state: Any, fact: str, value: str, text: str | None) -> bool:
    """After „nežinau, kažką keičiau" the line is touched only on words that say it themselves: a
    yes, or „keičiau". A value the model takes from anything else („ta dėžutė su antenėle") is
    the same doubt, and is asked about."""
    from .contract.locale import vocab
    from .perceive.detectors import detect_yes_no
    from .resolution import Outcome

    if fact != "changed_device" or value != "yes" or not text or fact not in state.case.hedged:
        return False
    says = any(m in text.lower() for m in vocab("answers_foreign_mac_changed_device_yes"))
    return not says and detect_yes_no(text) is not Outcome.YES


def _held(state: Any, rt: Any, fact: str, value: str) -> bool:
    """The guard before a one-way step (D-32): the fact is not written, and nothing that shows
    the turn's facts (the speaker's card, the next turn's mirror) keeps it."""
    from .decide.rules.clarify import names_no_value
    from .understanding.guard import HEDGED, fact_held

    text = state.dialog.last_heard
    why = CHOSE_NOTHING if text and names_no_value(state, fact, value) else None
    why = why or (
        fact_held(fact, value, text, asked=_result_asked(state), fixing=fixing_words(state))
        if text
        else None
    )
    if why is None and _doubt_stands(state, fact, value, text):
        why = HEDGED
    if why is None:
        return False
    state.turn.held_fact = {"fact": fact, "value": value, "why": why}
    if fact == "changed_device" and why == HEDGED:
        # The card asks for this fact: its ladder confirms what they seem to have said.
        turn = state.dialog.turn_count
        state.case.hedged[fact] = {"value": value, "quote": text, "turn": turn}
    state.diagnosis.evidence.pop(fact, None)
    from .perceive.parts import understood

    for shown in (state.turn.perception, state.turn.understanding):
        if shown and fact in (shown.get("facts") or {}):
            kept = {k: v for k, v in shown["facts"].items() if k != fact}
            shown["facts"] = kept
            shown["understood"] = understood(
                {k: v["value"] if isinstance(v, dict) else v for k, v in kept.items()}
            )
    if rt is not None:
        rt.tracer.emit("facts", source=CLIENT, held=fact, said=value, why=why)
    return True


def record_client(
    state: Any, rt: Any, fact: str, value: str | None, *, confirmed: bool = False
) -> bool:
    """What the caller said. A value that contradicts TELEMETRY is not written — the line
    is not a matter of opinion — and the engine asks about the difference instead. A value that would
    take a one-way step is written only on words that stand (`_held`), or once `confirmed`."""
    if not value:
        return False
    known = state.case.facts.get(fact)
    if known == value:
        return False
    if fact in facts_from_signals(_last_signals(state)):
        # A telemetry-owned fact: the caller's word does not overwrite the line.
        if rt is not None:
            rt.tracer.emit("facts", source=CLIENT, refused=fact, said=value, seen=known)
        return False
    if not confirmed and _held(state, rt, fact, value):
        return False
    if known is not None and not confirmed and _in_doubt(state, rt, fact, known, value):
        return False
    if known is not None and fact in state.case.said and not fact.startswith("_"):
        # A CORRECTION of what they told us („ne, palaukit, išjungtas"): the engine says it back,
        # so both sides know which value stands (2026-11-06).
        said_back = getattr(getattr(state, "turn", None), "said_back", None)
        if isinstance(said_back, list) and fact not in said_back:
            said_back.append(fact)
    state.case.hedged.pop(fact, None)  # their plain word replaces their doubt
    state.case.facts[fact] = value
    from .perceive.overheard import settle

    settle(state, fact)  # an overheard value is confirmed or replaced by their own answer
    # One truth for both stores: the reader's older entry must not be mirrored back over what
    # the engine read later (live 2026-11-24: the model heard „dega viena lemputė", the engine
    # „nedega nė viena", and every next turn wrote „dega" back — the ticket said „dega").
    entry = (getattr(state.diagnosis, "evidence", None) or {}).get(fact)
    if (
        isinstance(entry, dict)
        and entry.get("source") == CLIENT
        and entry.get("value") not in (None, value)
    ):
        entry["value"] = value
        entry["conflict"] = False
    state.case.unavailable = [f for f in state.case.unavailable if f != fact]
    if fact not in state.case.said:
        # WHO said it matters later: a question whose answer only the caller has is never
        # passed over because a probe happened to fill the same fact name (wave 6).
        state.case.said.append(fact)
    if rt is not None:
        rt.tracer.emit("facts", source=CLIENT, changed={fact: value})
    for name, same in _same_news(fact, value):
        record_client(state, rt, name, same, confirmed=True)
    return True


def _in_doubt(state: Any, rt: Any, fact: str, known: str, value: str) -> bool:
    """Another value of what they told us, and nothing explains the change (D-05): neither is
    taken until they say which one is true. One such question at a time — while another is open,
    the newest value stands."""
    from .decide import hypothesis
    from .understanding import change

    case = state.case
    if rt is None or fact not in case.said or fact in case.assumed or fact in case.derived:
        return False
    read = (state.diagnosis.evidence or {}).get(fact) or {}
    if read.get("value") == known and (read.get("turn") or 0) >= state.dialog.turn_count:
        return False  # two readers of the same words, not a change: the engine's own reading wins
    if not change.to_ask(state, fact, known, value):
        return False
    c = state.diagnosis.contradiction
    if c is not None:
        return c.kind == "conflict" and c.fact_key == fact
    return hypothesis.doubt(state, rt, "conflict", fact, known, value)


def forget(state: Any, fact: str) -> None:
    """The caller's value for this fact is given up, in both stores: nothing mirrors it back and
    the question that asks for it is open again."""
    case = state.case
    case.facts.pop(fact, None)
    case.hedged.pop(fact, None)
    case.assumed.pop(fact, None)
    case.said = [f for f in case.said if f != fact]
    (state.diagnosis.evidence or {}).pop(fact, None)


def record_assumed(state: Any, rt: Any, fact: str, value: str) -> bool:
    """What we carry on with when the caller could not tell us (the card's `assume`).

    It is written like any other fact so the cards can reason over it, but its SOURCE is the
    assumption — the call record and the ticket say so, and the caller hears it out loud. The
    line still wins: a fact telemetry owns is never assumed.
    """
    if not fact or not value or fact in state.case.facts:
        return False
    if fact in facts_from_signals(_last_signals(state)):
        return False
    state.case.facts[fact] = value
    state.case.assumed[fact] = value
    if rt is not None:
        rt.tracer.emit("facts", source=ASSUMED, changed={fact: value})
    return True


def record_unavailable(state: Any, rt: Any, fact: str) -> None:
    """We tried and could not get it. The engine will not choose this dead end again."""
    if fact and fact not in state.case.unavailable:
        state.case.unavailable.append(fact)
        if rt is not None:
            rt.tracer.emit("facts", unavailable=fact)


def unavailable(state: Any) -> frozenset[str]:
    return frozenset(state.case.unavailable)


def _last_signals(state: Any) -> dict[str, Any]:
    return ((state.diagnosis.verdicts or {}).get("network") or {}).get("signals") or {}


def mirror_evidence(state: Any, rt: Any) -> dict[str, str]:
    """Copy what the evidence READER accepted into the case ledger (wave 3f).

    The reading layer is unchanged — perception, the keyword extractor, the conflict
    clarification and the "done without a result" guard all carry live fixes — so the facts
    it settles are mirrored here rather than read a second time. Telemetry still wins:
    `record_client` refuses to overwrite what the line says.
    """
    from .evidence import UNKNOWN

    changed: dict[str, str] = {}
    for fact, entry in list((state.diagnosis.evidence or {}).items()):  # a held one leaves it
        value = entry.get("value")
        if not value or value == UNKNOWN or entry.get("conflict"):
            continue  # a value in doubt is not a fact yet: the clarify question settles it
        if record_client(state, rt, fact, str(value)):
            changed[fact] = str(value)
        for name, same in _same_news(fact, str(value)):
            if name not in state.case.facts and record_client(state, rt, name, same):
                changed[name] = same
    return changed


def _same_news(fact: str, value: str) -> list[tuple[str, str]]:
    """The v2 facts that carry the same news as this reader key (a module's `also`)."""
    from .contract import cards as catalog

    out: list[tuple[str, str]] = []
    for spec in catalog.modules().values():
        mapped = (spec.also.get(fact) or {}).get(value)
        if mapped and spec.produces:
            out.append((spec.produces[0], mapped))
    return out
