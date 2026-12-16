"""The address card and the next step (D-23).

The card says, for each part of the address, what we have and how sure we are; the step is
the one thing the engine asks next. Both are read from the slots and from the registry's
per-part answer (`resolve_address` resolution), never from its `hint` text.

    locality → street → house → apartment → the whole address confirmed → commit
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..contract import limits
from ..contract.locale import lang, phrase
from ..slots import SlotStatus

PARTS = ("city", "street", "house", "apartment")

_FOUND = ("ok", "derived", "recovered")


@dataclass
class PartLine:
    part: str
    value: str | None
    state: str  # confirmed | found | heard | choices | not_found | needed | missing | not_needed


@dataclass
class Step:
    """One question of the identify phase: what to ask and what the answer is read against."""

    kind: str  # the phrase key under identification.phase
    part: str | None = None  # the address part the answer fills or confirms
    vars: dict[str, Any] = field(default_factory=dict)
    goal: str = ""  # the engine's goal in English, for the speaker's card
    echo: list[str] = field(default_factory=list)  # parts said back in the question
    choices: list[str] = field(default_factory=list)  # values the caller picks from
    value: str | None = None  # the value a yes confirms


def lines(state: Any) -> list[PartLine]:
    """Each part of the address with what we hold for it."""
    res = state.identify.resolution or {}
    p = state.identity.profile
    out = []
    for part in PARTS:
        slot = getattr(p, part)
        status = (res.get(part) or {}).get("status")
        if slot.status == SlotStatus.CONFIRMED:
            st = "confirmed"
        elif status in _FOUND:
            st = "found"
        elif status == "ambiguous" or (part == "street" and status == "unclear"):
            st = "choices"
        elif status in ("not_found", "not_in_city"):
            st = "not_found"
        elif status == "required":
            st = "needed"
        elif slot.value:
            st = "heard"
        elif part == "apartment" and status in (None, "skipped") and state.identify.found_customer:
            st = "not_needed"
        else:
            st = "missing"
        value = slot.value or ((res.get(part) or {}).get("matched"))
        out.append(PartLine(part, value, st))
    return out


def render(state: Any, step: Step | None) -> list[str]:
    """The card as the speaker sees it: ADDRESS lines and the GOAL."""
    names = {
        "confirmed": "confirmed",
        "found": "found in the registry, said back",
        "heard": "heard, not confirmed",
        "choices": "unclear — the caller picks",
        "not_found": "not found in the registry",
        "needed": "needed (the contract here is in a flat)",
        "missing": "—",
        "not_needed": "not needed",
    }
    out = ["ADDRESS (the engine's notes; never read out what the caller has not said):"]
    for line in lines(state):
        out.append(f"  {line.part}: {line.value or '—'} — {names[line.state]}")
    if step is not None:
        out.append(f"GOAL: {step.goal}")
    return out


def place(state: Any) -> str:
    """The address heard so far in words: „Žeimių g. 12, Ginkūnai"."""
    p = state.identity.profile
    street = " ".join(str(v) for v in (p.street.value, p.house.value) if v)
    return ", ".join(v for v in (street, str(p.city.value or "")) if v)


def full_address(state: Any) -> str:
    """The address for the final confirmation, as the engine holds it."""
    p = state.identity.profile
    res = state.identify.resolution or {}
    city = (res.get("city") or {}).get("matched") or p.city.value
    out = (f"{city}, " if city else "") + f"{p.street.value} {p.house.value}"
    if p.apartment.value:
        out += f", butas {p.apartment.value}"
    return out


def _choices(items: list[str]) -> str:
    items = [str(i) for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " ar " + items[-1]


def next_step(state: Any) -> Step:
    """The one thing to ask next, from the registry's per-part answer (first match wins)."""
    res = state.identify.resolution or {}
    p = state.identity.profile
    city, street, house, flat = (res.get(k) or {} for k in PARTS)
    if state.identify.found_customer:
        return Step(
            "address_confirm",
            vars={"address": full_address(state)},
            goal="Read the address back and ask whether it is right (yes / no).",
        )
    if (
        state.identify.spelled_choices
        and not p.street.value
        and state.identify.asks.get("choose_street", 0)
        < limits.get("ident_spelled_choice_asks_max")
    ):
        cands = list(state.identify.spelled_choices)
        return Step(
            "choose_street",
            part="street",
            vars={
                "place": phrase("identification.phase.spelled_place"),
                "choices": _choices(cands),
            },
            choices=cands,
            goal="The spelled letters fit several streets: the caller picks one.",
        )
    if city.get("status") == "ambiguous":
        cands = [c.get("city") for c in city.get("candidates") or [] if c.get("city")]
        if street.get("given"):
            return Step(
                "choose_locality",
                part="city",
                vars={"street": street.get("given"), "choices": _choices(cands)},
                choices=cands,
                goal="The street is in several localities: ask which one.",
            )
        return Step(
            "ask_village",
            part="city",
            vars={"choices": _choices(cands)},
            choices=cands,
            goal="A district was named: ask which village.",
        )
    if city.get("status") == "not_found":
        cands = [c.get("city") for c in city.get("candidates") or [] if c.get("city")]
        if cands:
            return Step(
                "locality_unclear",
                part="city",
                vars={"choices": _choices(cands[: limits.get("ident_choices_max")])},
                choices=cands[: limits.get("ident_choices_max")],
                goal="The locality was not understood: offer the closest served ones.",
            )
        return Step("locality_unserved", part="city", goal="Ask the locality (we serve Šiauliai).")
    if street.get("status") == "not_found":
        state.identify.narrow_street = True
        said = street.get("given") or p.street.value
        return Step(
            "ask_locality",
            part="city",
            vars={"street": lang().street_genitive(str(said)) if said else "Tokios gatvės"},
            goal="The street was not found: say which street, ask the locality.",
        )
    if street.get("status") == "not_in_city":
        elsewhere = street.get("found_elsewhere") or []
        if elsewhere:
            alt = elsewhere[0]
            return Step(
                "locality_elsewhere",
                part="city",
                vars={"street": alt.get("street"), "place": alt.get("city")},
                choices=[alt.get("city")],
                value=alt.get("city"),
                goal="The street exists in another locality: ask whether the caller lives there.",
            )
        state.identify.narrow_street = True
        return Step(
            "ask_street",
            part="street",
            vars={"place": city.get("matched") or p.city.value or ""},
            echo=["city"],
            goal="The street was not found in this locality: ask the street again.",
        )
    if street.get("status") == "unclear":
        cands = list(street.get("fuzzy_candidates") or [])
        where = city.get("matched") or p.city.value or ""
        if len(cands) == 1:
            return Step(
                "choose_street_one",
                part="street",
                vars={"place": where, "street": cands[0]},
                choices=cands,
                value=cands[0],
                goal="Offer the one close street in this locality (yes / no).",
            )
        return Step(
            "choose_street",
            part="street",
            vars={"place": where, "choices": _choices(cands)},
            choices=cands,
            goal="Offer the close streets in this locality; the caller picks one.",
        )
    if not p.street.value and not street.get("matched"):
        if p.city.value or city.get("status") in _FOUND:
            return Step(
                "ask_street",
                part="street",
                vars={"place": city.get("matched") or p.city.value},
                echo=["city"],
                goal="The locality is known: ask the street.",
            )
        return Step("ask_address", part="street", goal="Ask the address: street and house number.")
    if house.get("status") in (None, "skipped", "not_given"):
        return Step(
            "ask_house",
            part="house",
            vars={"place": _street_place(state, res)},
            echo=["street", "city"],
            goal="The street is known: ask the house number.",
        )
    if house.get("status") == "not_found":
        elsewhere = house.get("found_elsewhere") or []
        if elsewhere:
            alt = elsewhere[0]
            return Step(
                "house_elsewhere",
                part="city",
                vars={
                    "street": alt.get("street"),
                    "house": house.get("given"),
                    "place": alt.get("city"),
                },
                choices=[alt.get("city")],
                value=alt.get("city"),
                goal="This house exists in another locality: ask whether the caller lives there.",
            )
        return Step(
            "house_again",
            part="house",
            vars={"house": house.get("given"), "street": street.get("matched") or p.street.value},
            goal="The house was not found: ask the house number again, digit by digit.",
        )
    if flat.get("status") == "required":
        return Step(
            "ask_apartment",
            part="apartment",
            vars={"place": _street_place(state, res, with_house=True)},
            echo=["street", "house", "city"],
            goal="The contract here is in a flat: ask the flat number. Never say it yourself.",
        )
    if flat.get("status") == "not_found":
        return Step(
            "apartment_again",
            part="apartment",
            vars={"apartment": flat.get("given")},
            goal="The flat was not found: ask the flat number again, digit by digit.",
        )
    return Step(
        "no_contract",
        part="house",
        vars={"place": _street_place(state, res, with_house=True)},
        goal="No contract at this address: ask the exact house and flat number.",
    )


def _street_place(state: Any, res: dict, with_house: bool = False) -> str:
    p = state.identity.profile
    street = (res.get("street") or {}).get("matched") or p.street.value or ""
    city = (res.get("city") or {}).get("matched") or p.city.value or ""
    head = f"{street} {p.house.value}" if with_house and p.house.value else street
    return f"{head}, {city}" if city else head
