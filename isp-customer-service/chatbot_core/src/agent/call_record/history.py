"""What an identified call leaves behind: what they complained of, what was found and done, what
helped, where the call stopped, what is clear, what is not and what the next person asks.

One record from state, no LLM: the review ticket's text, the call summary (`istorija`) and the
review list all read it, so they cannot tell different stories. It is internal — the caller hears
only the reason's phrase (`registracija.yaml` `klientui`), never these fields.
"""

from __future__ import annotations

import re
from typing import Any

from ..contract.locale import maybe_phrase, phrase, phrase_or

# How many of the caller's sentences go on the record: before the contact questions, and in them.
_WORDS_BEFORE = 3
_WORDS_IN_CONTACTS = 2
_WORDS_MAX_CHARS = 160
# Facts that only say whether the caller took an offer (`guide_agreed`, `fix_wanted`).
_OFFERS = ("_agreed", "_wanted")


def record(state: Any) -> dict[str, Any]:
    """The call's record now. A registration keeps the one its ticket was written from."""
    from ..contract.registration import for_the_ticket, to_ask

    s = state
    why = _why(s)
    solved = s.closing.closed_reason == "resolved"
    open_facts = [] if solved else _open_facts(s)
    review = why is not None and _is_review_reason(why)
    asks = [q for q in (_question(s, fact) for fact in open_facts) if q]
    done = _done(s)
    return {
        "skundas": phrase_or(f"problem_label.{s.intake.problem_type}", s.intake.problem_type),
        "rasta": _found(s),
        "padaryta": done,
        "padejo": done[-1] if solved and done else None,
        "priezastis": why,
        "kodel": for_the_ticket(why) or None,
        "vieta": _place(s),
        "aisku": _clear(s),
        "neaisku": [] if solved else _unclear(s, open_facts),
        "truko": [] if solved else _missing(s, open_facts),
        "zodziai": last_words(s),
        "paklausti": (" ".join(asks) or to_ask(why)) if review else None,
    }


def ticket_text(rec: dict[str, Any]) -> str:
    """The record as the colleague reads it at the top of a review ticket; empty parts are left out."""
    values = {
        "skundas": rec["skundas"],
        "vieta": rec["vieta"],
        "aisku": "; ".join(rec["aisku"]),
        "neaisku": "; ".join(rec["neaisku"]),
        "truko": "; ".join(rec["truko"]),
        "zodziai": " / ".join(f"„{w}“" for w in rec["zodziai"]),
        "paklausti": rec["paklausti"],
    }
    out = phrase("ticket.review.head", why=(rec["kodel"] or "").rstrip("."))
    for key, value in values.items():
        if value:
            out += phrase(f"ticket.review.{key}", value=str(value).rstrip("."))
    return out if out.endswith(("?", ".")) else f"{out}."


def _is_review_reason(why: str) -> bool:
    from ..contract.registration import REVIEW, group

    return group(why) == REVIEW


def _why(s: Any) -> str | None:
    """The registration reason behind this record: the ticket's, or `nebaigtas` for a call that
    was cut. A solved or declined call, and a technician's ticket, has its own or none."""
    from ..ticket_types import is_review, reason_of, review_reason

    registered = s.ticket.ticket_id or s.ticket.failed
    if s.closing.closed_reason in ("resolved", "declined", "callback") and not registered:
        return None
    if reason_of(s):
        return review_reason(s) if is_review(s) else reason_of(s)
    return None if s.closing.case_closed or _news_told(s) else "nebaigtas"


def _news_told(s: Any) -> bool:
    return bool(s.diagnosis.news_delivered or s.diagnosis.outage_reported)


def _found(s: Any) -> str | None:
    """What was found: the fix check's cause, the card's own reading, or what the line showed."""
    from ..executor_flow import _card_reading
    from ..ticket_types import cause_of

    if s.case.cause:
        named = phrase_or(s.case.cause, None)
        if named:
            return named
    found, _because, _covered = _card_reading(s)
    cause = cause_of(s)
    if found or not cause or cause == "unclear_fault":
        return found
    return phrase_or(f"verdict.{cause}.gloss", None)


def _done(s: Any) -> list[str]:
    """The phone work that ran, in order („routerį perkrovėme")."""
    did = [phrase_or(f"summary.did.{module}", "") for module in s.case.worked]
    return [d for d in dict.fromkeys(did) if d]


def _place(s: Any) -> str:
    """Where the call stood: the phase before the contact questions, and the step it was on."""
    path = [p for p in s.dialog.phase_path if p != "ticket"]
    phase = path[-1] if path else "investigate"
    where = phrase(f"phase.{phase}")
    step = _step_name(s) if phase == "investigate" else ""
    return f"{where}, {step}" if step else where


def _step(s: Any) -> Any:
    from ..contract import cards

    card = cards.card(s.case.fault) if s.case.fault else None
    if card is None or s.case.solution is None:
        return None
    steps = card.solution[s.case.solution].steps
    return steps[s.case.step] if 0 <= s.case.step < len(steps) else None


def _step_name(s: Any) -> str:
    from ..evidence import gloss_label

    fact = s.case.awaiting
    step = _step(s)
    named = phrase_or(f"summary.step_name.{step.module}", "") if step is not None else ""
    if named or not fact:
        return named
    return gloss_label(fact) if gloss_label(fact) != fact else ""


def _clear(s: Any) -> list[str]:
    from ..executor_flow import _card_reading, _checked_with_client

    _named, because, covered = _card_reading(s)
    found = _found(s)
    known = ([found] if found else []) + because + _checked_with_client(s, covered)
    return list(dict.fromkeys(known))


def _open_facts(s: Any) -> list[str]:
    """What the caller was asked and never answered: given up on, carried on an assumption, or
    still out when the call stopped."""
    facts = [*(s.case.unavailable or []), *(s.case.assumed or {})]
    if s.case.awaiting:
        facts.append(s.case.awaiting)
    settled = {d.get("fact") for d in s.case.declined or []} | set(s.case.said or [])
    # An offer nobody answered („ar pabandome kartu?") is not something we need to know.
    return [f for f in dict.fromkeys(facts) if f not in settled and not f.endswith(_OFFERS)]


def _unclear(s: Any, open_facts: list[str]) -> list[str]:
    from ..decide.rules.clarify import still_unclear
    from ..evidence import gloss_label
    from ..executor_flow import _steps_not_reached
    from ..facts import gloss
    from ..ticket_types import cause_of

    unclear = still_unclear(s)
    out = [] if cause_of(s) not in ("", "unclear_fault") else [phrase("ticket.review.no_cause")]
    for fact in open_facts:
        label = unclear.pop(fact, None) or gloss_label(fact)
        assumed = gloss(fact, s.case.assumed[fact]) if fact in s.case.assumed else None
        if assumed:
            out.append(phrase("ticket.details.assumed_item", fact=label, value=assumed))
        elif label != fact:
            out.append(label)
    return list(dict.fromkeys([*out, *unclear.values(), *_steps_not_reached(s)]))


def _question(s: Any, fact: str) -> str | None:
    """The question that would settle this fact, as the card or the step asks it."""
    from .. import modules
    from ..contract import cards

    card = cards.card(s.case.fault) if s.case.fault else None
    need = card.needs.get(fact) if card is not None else None
    asked = maybe_phrase(need.ask) if need is not None and need.ask else None
    if asked:
        return _only_question(asked)
    step = _step(s)
    spec = cards.module(step.module) if step is not None else None
    if spec is not None and fact in (spec.produces or []):
        return _only_question(modules.question_of(step) or "") or None
    return None


def _only_question(text: str) -> str:
    """The question alone: the caller also heard what we think and why we ask."""
    asked = [part for part in re.split(r"(?<=[.!?])\s+", text) if part.endswith("?")]
    return asked[-1] if asked else text


def _missing(s: Any, open_facts: list[str]) -> list[str]:
    """What we did not get from the caller: the answers, the steps they left out, the number."""
    from ..evidence import gloss_label
    from ..execute.ticket import NO_NUMBER

    out = []
    for fact in open_facts:
        asked = _question(s, fact) or ""
        if asked.endswith("?"):
            out.append(asked[:1].lower() + asked[1:].rstrip("?. "))
        elif gloss_label(fact) != fact:  # the step was a thing to do, not a question
            out.append(gloss_label(fact))
    for left_out in s.case.declined or []:
        step = phrase_or(f"summary.step_name.{left_out.get('module')}", None)
        if step:
            out.append(step)
    if not out and not s.case.fault and not s.closing.case_closed and not s.ticket.stage:
        # Cut before the fault was looked at: the question that was out.
        last = (s.dialog.last_question or "").strip()
        if last:
            out.append(last[:1].lower() + last[1:].rstrip("?. "))
    if s.ticket.contact_phone == NO_NUMBER:
        out.append(phrase("ticket.review.no_number"))
    return list(dict.fromkeys(out))


def last_words(s: Any) -> list[str]:
    """The caller's last sentences: what they said about the problem, and what they added to the
    contact questions beyond a bare answer („Taip, tinka, bet po penkių", „Vakare")."""
    from ..intake_story import about_this_address
    from ..understanding.rules.ticket import said_hours

    def more(text: str) -> bool:
        if len(text.split()) > 2:
            return True
        return bool(said_hours(text)) and not re.sub(r"\W", "", text).isdigit()

    heard = list(s.intake.heard_utterances or [])
    start = len(heard) if s.ticket.contacts_from is None else s.ticket.contacts_from
    added = [u for u in heard[start:] if more(u)]
    words = about_this_address(s, start)[-_WORDS_BEFORE:] + added[-_WORDS_IN_CONTACTS:]
    return [w.strip()[:_WORDS_MAX_CHARS] for w in words if w.strip()]
