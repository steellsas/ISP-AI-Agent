"""When a ticket is registered — the reasons in `knowledge/registracija.yaml`.

The engine registers only for a reason this file names (Andrius, 2026-10-13: the engine decides,
the speaking model only says what it decided). An unknown reason is a programming error: it
fails loudly instead of registering for a reason nobody wrote down.

Each reason also says who gets it (`grupe`) and which ticket it becomes (`tipas`).
"""

from __future__ import annotations

from typing import Any

from .schema import KNOWLEDGE_DIR, KnowledgeError

FILE = KNOWLEDGE_DIR / "registracija.yaml"

REVIEW = "perziura"
# `tipas` values that are not a ticket type: the fault decides it, or the request names it.
BY_FAULT = "pagal_gedima"
BY_REQUEST = "pagal_prasyma"


def reasons() -> dict[str, dict[str, Any]]:
    from .loader import read_yaml

    found = (read_yaml(FILE) or {}).get("priezastys") or {}
    if not isinstance(found, dict) or not found:
        raise KnowledgeError([f"{FILE.name}: no `priezastys`"])
    return {str(k): dict(v or {}) for k, v in found.items()}


def check(why: str) -> str:
    """`why` itself, when the file names it; raises otherwise."""
    if why not in reasons():
        raise KnowledgeError([f"{FILE.name}: no registration reason '{why}'"])
    return why


def _of(why: str | None, field: str) -> str:
    return str(reasons().get(why or "", {}).get(field) or "")


def for_the_ticket(why: str | None) -> str:
    """The reason in words for the ticket („gedimo telefonu pašalinti negalima")."""
    return _of(why, "tiketui")


def group(why: str | None) -> str:
    return _of(why, "grupe")


def ticket_type(why: str | None) -> str | None:
    """The type the reason itself decides; None when the fault or the request does."""
    named = _of(why, "tipas")
    return named if named and named not in (BY_FAULT, BY_REQUEST) else None


def said_as(why: str | None) -> str:
    """The key of the phrase that tells the caller what is handed over and why (review reasons)."""
    return _of(why, "klientui")


def to_ask(why: str | None) -> str:
    """What the colleague asks when the card left no question unanswered (review reasons)."""
    return _of(why, "paklausti")


def mark(state: Any, why: str) -> None:
    """Record why this call registers — for a registration that does not go through the
    contact dialogue (a hang-up, the stuck ladder, news that registers itself)."""
    state.ticket.reason = check(why)


def problems(raw: dict[str, Any], types: dict[str, Any], by_verdict: dict[str, str], locale: Any):
    """What is missing or contradicts: every reason leads to a type of its own group, and every
    review reason has its words for the caller and the colleague."""
    errors: list[str] = []
    for why, spec in raw.items():
        at = f"{FILE.name}: priezastys.{why}"
        group_, named = spec.get("grupe"), str(spec.get("tipas") or "")
        if named == BY_FAULT:
            if group_ != "meistras":
                errors.append(f"{at}: `{BY_FAULT}` is a technician's (grupe: meistras)")
        elif named == BY_REQUEST:
            if group_ != "skyrius":
                errors.append(f"{at}: `{BY_REQUEST}` is a department's (grupe: skyrius)")
        elif named not in types:
            errors.append(f"{at}: tipas '{named}' is not in ticket_types.yaml")
        elif types[named].get("group") != group_:
            errors.append(
                f"{at}: grupe '{group_}', but tipas '{named}' is '{types[named].get('group')}'"
            )
        if group_ != REVIEW:
            continue
        if "klientui" not in spec:
            errors.append(f"{at}: a review reason needs `klientui` (null when nobody hears it)")
        elif spec["klientui"] and not locale.has(spec["klientui"]):
            errors.append(f"{at}: klientui phrase '{spec['klientui']}' is missing")
        if not spec.get("paklausti"):
            errors.append(f"{at}: a review reason needs `paklausti`")
    for verdict, named in by_verdict.items():
        if named not in types:
            errors.append(f"ticket_types.yaml: by_verdict.{verdict}: unknown type '{named}'")
    return errors
