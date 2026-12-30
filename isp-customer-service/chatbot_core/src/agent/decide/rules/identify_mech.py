"""The identify phase's mechanics (D-23).

Nothing here reads the caller's words: the registry (`resolve_address`), the address card's next
step, the counters, the words of each step and the honest end. `identify_phase.py` (the
understanding layer, D-29) decides what the answer was and calls these.
"""

from __future__ import annotations

from typing import Any

from ...contract import limits
from ...contract.locale import phrase, phrase_or
from ...identify import card, notes
from ...identify.card import PARTS, Step
from ...slots import Slot, SlotStatus
from ..plan import Action, Say, TurnPlan

_RANK = {
    SlotStatus.EMPTY: 0,
    SlotStatus.HEARD: 1,
    SlotStatus.RESOLVED: 2,
    SlotStatus.CONFIRMED: 3,
}


def _stale_end(state: Any) -> str:
    """The safety cap: when the address and the code were both tried, the honest end says
    what was not found; otherwise nothing new came for too long."""
    return "nothing_found" if state.identify.address_spent else "no_progress"


def _address_heard(state: Any) -> bool:
    p = state.identity.profile
    return any(getattr(p, part).value for part in PARTS)


def _enter(state: Any, rt: Any, text: str) -> None:
    """The phase takes the call. Address parts said before anyone asked are notes: they are
    confirmed before they are used („Minėjote Dainų gatvę — ar dėl šio adreso?")."""
    idf = state.identify
    p = state.identity.profile
    for part in PARTS:
        value = getattr(p, part).value
        if value:
            notes.add(state, "address", str(value), text, part=part)
    idf.active = True
    rt.tracer.emit("identify", action="enter", notes=len(notes.heard(state, "address")))


def _accept_offer(state: Any, rt: Any) -> bool:
    """The caller's yes to the address their number is registered at."""
    cand = state.identity.phone_candidate or {}
    p = state.identity.profile
    for part in PARTS:
        if cand.get(part):
            getattr(p, part).propose(str(cand[part]), 1.0, SlotStatus.CONFIRMED)
    return _commit(state, rt)


def _apply_said(state: Any, only: tuple[str, ...] = PARTS) -> None:
    """Parts the caller states now replace what we held — a correction is never outranked by
    an older reading. `only`: the parts to take (a spelled street keeps the house said with it)."""
    reading = state.turn.address_reading or {}
    p = state.identity.profile
    for part in only:
        value = reading.get(part)
        if value and getattr(p, part).value != value:
            setattr(p, part, Slot())
            getattr(p, part).propose(str(value), 0.9, SlotStatus.HEARD)
            if part == "street":
                _drop_derived_city(state)


def _drop_derived_city(state: Any) -> None:
    """A locality the registry derived from the old street goes with it — unless the caller
    named one now."""
    idf = state.identify
    p = state.identity.profile
    said_city = (state.turn.address_reading or {}).get("city")
    if idf.derived_city and p.city.value == idf.derived_city and not said_city:
        p.city = Slot()
    idf.derived_city = None


_CODE_STEPS = ("ask_code", "code_miss", "code_go")


# Questions that ask for a part of the address (None: nothing asked yet). A yes / no question
# (the address read back, an offer, a choice) is read by its own reader, never as a code offer.
_PART_STEPS = (
    None,
    "ask_address",
    "ask_locality",
    "locality_unserved",
    "ask_street",
    "ask_house",
    "house_again",
    "ask_apartment",
    "apartment_again",
    "no_contract",
    "address_again",
)


def _another_address(held: list, now: tuple, house_missing: bool = False) -> bool:
    """The answer names another address than the one held when it was asked: a part held
    then has another value, a street, house or flat is added, or the registry found the
    customer. A city added to the street held then is the same address; a city where no
    street was held is news (the registry can look in it). A flat added to the same house
    that the registry does not have („Žemaitės 40, butas 2") is the same address too."""
    street_held = bool(held[PARTS.index("street")][0])
    same_house = all(
        held[PARTS.index(part)][0] == now[PARTS.index(part)][0] for part in ("street", "house")
    )
    for part, (v0, _), (v1, _) in zip(PARTS, held[:-1], now[:-1], strict=True):
        if part == "apartment" and house_missing and same_house:
            continue
        if v1 and v1 != v0 and (v0 or part != "city" or not street_held):
            return True
    return bool(now[-1] and now[-1] != held[-1])


def _again_ask() -> Step:
    return Step(
        "address_again",
        goal="The address parts led nowhere: ask the whole address once more, from the start.",
    )


def _code_or_end(state: Any, same: bool = False) -> Step | str:
    """The account code after the address — or, when it was asked enough, what was not found
    and whether the caller has anything else (`more_info`), then the end."""
    if state.identify.asks.get("ask_code", 0) >= limits.get("ident_code_asks_max"):
        return _more_info_or_end(state)
    return Step(
        "ask_code",
        vars={"lead": "same", "spent": True} if same else {"spent": True},
        goal=(
            "The same address again, not found: say so and ask the account code."
            if same
            else "The address does not lead anywhere: ask the account code."
        ),
    )


def _more_info_or_end(state: Any) -> Step | str:
    """The address and the code are spent: the caller hears what was not found and is asked
    for anything else to find the service by — the phase does not give up before the caller
    does. New information starts the paths again; `ident_more_info_max` asks per call keep it
    from going round for ever."""
    idf = state.identify
    if (idf.asked or {}).get("step") == "more_info":
        return "nothing_found"  # asked, and nothing new came of it
    if idf.asks.get("more_info", 0) >= limits.get("ident_more_info_max"):
        return "nothing_found"
    return Step(
        "more_info",
        vars={"found": _found_words(state)},
        goal=(
            "Neither the address nor the account code found the contract: say so and ask "
            "whether the caller has anything else to find the service by (another address, "
            "the code)."
        ),
    )


def _more_info_answer(state: Any, kind: str, progressed: bool) -> Step | str | None:
    """The answer to `more_info`: new information leads on; a question gets the question
    again; anything else (no, nothing, the same) is the end."""
    if progressed:
        return None
    if kind == "question" and state.identify.asks.get("more_info", 0) < limits.get(
        "ident_more_info_max"
    ):
        return Step("more_info", vars={"found": _found_words(state)}, goal="Ask again.")
    return "nothing_found"


def _found_words(state: Any) -> str:
    """What was tried and not found, in the caller's terms — never „the code was not found"
    when it was."""
    idf = state.identify
    if idf.code_declined:
        return phrase("identification.phase.found_code_declined")
    if idf.code_misses:
        return phrase("identification.phase.found_neither")
    return phrase("identification.phase.found_no_address")


# --- the address said back to a read-back or an offer ----------------------------------------

CONFIRM_STEPS = ("address_confirm", "offer", "code_offer")
_CORE = ("street", "house", "apartment")
_STREET_KINDS = {"g", "gatve", "pr", "prospektas", "al", "aleja"}


def _asked_address(state: Any, step: Step) -> dict[str, str]:
    """The address a confirming question reads back: the parts held, or the offer's."""
    if step.kind == "address_confirm":
        p = state.identity.profile
        return {k: str(getattr(p, k).value) for k in PARTS if getattr(p, k).value}
    if step.kind in ("offer", "code_offer"):
        c = state.identity.phone_candidate or {}
        return {k: str(c[k]) for k in PARTS if c.get(k)}
    return {}


def _same_part(part: str, a: str, b: str) -> bool:
    from ...evidence import _fold

    def norm(value: str) -> str:
        words = _fold(value).replace(".", " ").replace(",", " ").split()
        if part == "street":
            words = [w for w in words if w not in _STREET_KINDS]
        return " ".join(words) if part in ("street", "city") else "".join(words)

    return norm(a) == norm(b)


def said_back(state: Any) -> str | None:
    """How the address the caller said this turn stands to the one the question read back:
    "same" (every part said matches and street, house and flat are all there; the city may be
    left out), "part" (every part said matches, some left out), "other" (a part differs) or None
    (no part said). Registry values against registry values — no words are read here."""
    asked = (state.identify.asked or {}).get("address") or {}
    heard = state.turn.address_reading or {}
    said = {k: str(heard[k]) for k in PARTS if heard.get(k)}
    if not asked or not said:
        return None
    if any(not asked.get(k) or not _same_part(k, v, asked[k]) for k, v in said.items()):
        return "other"
    return "same" if all(k in said for k in _CORE if asked.get(k)) else "part"


def confirm_by_repeat(state: Any, answer: dict) -> str | None:
    """The caller's own words repeat the address read back: "commit" (the whole address, or a
    yes with it), "clarify" (a part of it without a yes: the part left out is asked), "keep"
    („Ne, Dainų 5-5": a no with the same address — asked again), None (not a repeat). A model's
    reading never repeats for the caller (`answer["llm"]`)."""
    if answer.get("llm"):
        return None
    said = said_back(state)
    if said in (None, "other"):
        return None
    if answer["kind"] == "no":
        return "keep"
    if answer["kind"] != "value":
        return None
    if said == "same" or answer.get("yes"):
        return "commit"
    asked = (state.identify.asked or {}).get("address") or {}
    heard = state.turn.address_reading or {}
    state.identify.missing = {
        "said": _address_words(asked, [k for k in _CORE if heard.get(k)]),
        "missing": _address_words(asked, [k for k in _CORE if asked.get(k) and not heard.get(k)]),
    }
    return "clarify"


def _address_words(address: dict[str, str], parts: list[str]) -> str:
    words = []
    for part in parts:
        value = address.get(part)
        if not value:
            continue
        if part == "apartment":
            words.append(f"butas {value}")
        elif part == "house" and "street" not in parts:
            words.append(f"namas {value}")
        else:
            words.append(value)
    return " ".join(words).replace(" butas", ", butas")


def _declined_step(state: Any) -> Step:
    """The caller said the service does not fail at the address their account code holds:
    where does it fail?"""
    return Step(
        "ask_service_address",
        goal="The code's address is not the one: ask at which address the service fails.",
    )


def _code_ask(asked: str | None = None) -> Step:
    """The code asked again — the caller's own offer to give it is answered in its words."""
    if asked == "code_go":
        return Step(
            "code_go", goal="The caller wants to give the account code: ask them to say it."
        )
    return Step("ask_code", goal="The address does not lead anywhere: ask the account code.")


def _address_in_turn(state: Any) -> bool:
    reading = state.turn.address_reading or {}
    return any(reading.get(k) for k in ("city", "street", "house", "apartment"))


def _forget_code_digits(state: Any, code: str) -> None:
    """The code's digits read as a house or flat number this turn are taken back („A, B, 1, 0,
    1, 0, 3" read as house 10): the slot gets the value held before, as the last registry
    answer gave it."""
    digits = "".join(ch for ch in code if ch.isdigit())
    reading = dict(state.turn.address_reading or {})
    res = state.identify.resolution or {}
    p = state.identity.profile
    for part in ("house", "apartment"):
        said = str(reading.get(part) or "")
        if not said or said not in digits:
            continue
        reading[part] = None
        slot = getattr(p, part)
        if str(slot.value or "") == said and slot.status == SlotStatus.HEARD:
            setattr(p, part, Slot())
            earlier = (res.get(part) or {}).get("given")
            if earlier and str(earlier) != said:
                getattr(p, part).propose(str(earlier), 0.6, SlotStatus.HEARD)
    state.turn.address_reading = reading
    # Other readings of this turn's digits (house 10, flat 10) are the code's too.
    state.identity.address_readings = []


def _forget_turn_address(state: Any) -> None:
    """What this turn read as an address in Šiauliai („Vilnius" → Vilniaus g.) is taken back.
    A part heard before and replaced by this reading gets its earlier value again: the last
    registry answer holds what was given for it."""
    reading = state.turn.address_reading or {}
    res = state.identify.resolution or {}
    p = state.identity.profile
    for part in PARTS:
        slot = getattr(p, part)
        if reading.get(part) and slot.value == reading[part] and slot.status == SlotStatus.HEARD:
            setattr(p, part, Slot())
            earlier = (res.get(part) or {}).get("given")
            if earlier and earlier != reading[part]:
                getattr(p, part).propose(str(earlier), 0.6, SlotStatus.HEARD)
    state.turn.address_reading = {}


def _resolve(state: Any, rt: Any) -> None:
    """Ask the registry with everything heard so far; its per-part answer is the card."""
    from ...perceive.slots import lookup_heard_address

    idf = state.identify
    p = state.identity.profile
    idf.found_customer = None
    if not any(getattr(p, part).value for part in PARTS):
        idf.resolution = {}
        state.identity.apartment_needed = False
        return
    try:
        if p.street.value:
            args, res = lookup_heard_address(state, rt, "identify")
            street_status = ((res.get("resolution") or {}).get("street") or {}).get("status")
            if idf.narrow_street and p.city.value and street_status in ("not_found", "not_in_city"):
                narrowed = _run(state, rt, {**args, "loose_street": True}, "identify_narrow")
                res = narrowed if narrowed.get("resolution") else res
        elif p.city.value:
            res = _run(state, rt, {"city": str(p.city.value)}, "identify")
        else:
            # Only a number, no street and no locality: nothing the registry can look up.
            idf.resolution = {}
            state.identity.apartment_needed = False
            return
    except Exception as e:  # pragma: no cover - a registry that did not answer
        rt.tracer.emit("identify", action="resolve_failed", error=str(e)[:200])
        return
    resolution = res.get("resolution") or {}
    idf.resolution = resolution
    p.update_from_resolution(resolution)
    city = resolution.get("city") or {}
    if city.get("status") == "derived" and city.get("matched") and not p.city.value:
        p.city.propose(str(city["matched"]), 0.9, SlotStatus.RESOLVED)
        idf.derived_city = str(city["matched"])
    state.identity.apartment_needed = (resolution.get("apartment") or {}).get(
        "status"
    ) == "required"
    if res.get("success") and res.get("customer_id"):
        idf.found_customer = res["customer_id"]


def _run(state: Any, rt: Any, args: dict, reason: str) -> dict:
    return rt.tools.run(state, rt, "resolve_address", args, reason=reason, apply=False).data


def _commit(state: Any, rt: Any) -> bool:
    """The caller's yes to the whole address: the engine commits it (the same routine as the
    old ladder), then the name follows from the notes or is asked."""
    from ...identification import ask_caller
    from .identification import engine_resolve_from_slots

    p = state.identity.profile
    if not (p.street.value and p.house.value) or not engine_resolve_from_slots(state, rt):
        state.identify.found_customer = None
        return False
    for part in PARTS:
        slot = getattr(p, part)
        if slot.value:
            slot.propose(slot.value, 1.0, SlotStatus.CONFIRMED)
    notes.settle(state, "address", "confirmed")
    state.identity.address_confirmed = True
    state.identity.just_identified = True
    # A name known already (it survives a change of address) leaves the result due all the same.
    if state.identity.caller_name or ask_caller():
        state.identity.result_pending = True
    if state.identity.caller_name and not state.identity.name_confirm_open:
        from .head import take_stated_relation

        take_stated_relation(state, rt)  # no name question is left to do it
    state.identify.active = False
    state.identify.asked = {}
    state.turn.head_owner = "identify"
    rt.tracer.emit("identify", action="committed", customer_id=state.identity.customer_id)
    return True


def _snapshot(state: Any) -> tuple:
    p = state.identity.profile
    return tuple((getattr(p, part).value, _RANK[getattr(p, part).status]) for part in PARTS) + (
        state.identify.found_customer,
    )


def _gained(before: tuple, after: tuple) -> bool:
    """A part was added, changed to a new value or became surer; a part dropped is not news."""
    for (v0, r0), (v1, r1) in zip(before[:-1], after[:-1], strict=True):
        if v1 and (v1 != v0 or r1 > r0):
            return True
    return bool(after[-1] and after[-1] != before[-1])


def _house_step(state: Any, step: Step, said_before: bool) -> Step | str:
    """The house is not found: asked again digit by digit — but the same number said again, or
    „jau sakiau", means the house is not on this street. That is said, and the next path is
    asked: the whole address (once), then the account code, then the honest end. The house is
    asked again at most `ident_house_again_asks_max` times on one street; another street
    starts afresh."""
    idf = state.identify
    house = str(step.vars.get("house") or "")
    street = str(step.vars.get("street") or "")
    asked = (idf.asked or {}).get("step")
    said = str((state.turn.address_reading or {}).get("house") or "")
    missed = idf.houses_missed.setdefault(street, [])
    repeated = house in missed and (
        said == house or (asked in ("house_again", "ask_house") and said_before)
    )
    asks = idf.house_again_asks.get(street, 0)
    if not repeated and asks < limits.get("ident_house_again_asks_max"):
        if house not in missed:
            missed.append(house)
        idf.house_again_asks[street] = asks + 1
        return step
    nxt = _code_or_end(state) if idf.address_again_done else _again_ask()
    if isinstance(nxt, str):
        return nxt
    _say_house_none(state, nxt)
    return nxt


def _say_house_none(state: Any, step: Step) -> None:
    """The house question is left for another path (the whole address, the code) while the
    registry still does not have the house: the next question first says it is not there."""
    idf = state.identify
    house = (idf.resolution or {}).get("house") or {}
    if (
        (idf.asked or {}).get("step") not in ("house_again", "ask_house")
        or step.kind not in ("address_again", "ask_code")
        or house.get("status") != "not_found"
    ):
        return
    street = ((idf.resolution or {}).get("street") or {}).get("matched")
    step.vars["no_house"] = {
        "house": house.get("given") or state.identity.profile.house.value,
        "street": street or state.identity.profile.street.value,
    }
    step.goal = f"The house is not on this street: say so. {step.goal}"


def _undouble_house(state: Any, rt: Any) -> None:
    """„4040" to the house question is the number said twice: house 40."""
    if (state.identify.asked or {}).get("step") not in ("house_again", "ask_house"):
        return
    reading = state.turn.address_reading or {}
    said = str(reading.get("house") or "")
    half = len(said) // 2
    if len(said) < 4 or len(said) % 2 or not said.isdigit() or said[:half] != said[half:]:
        return
    state.turn.address_reading = {**reading, "house": said[:half]}
    slot = state.identity.profile.house
    if str(slot.value or "") == said and slot.status == SlotStatus.HEARD:
        state.identity.profile.house = Slot()
        state.identity.profile.house.propose(said[:half], 0.9, SlotStatus.HEARD)
    rt.tracer.emit("identify", action="house_undoubled", heard=said, value=said[:half])


def _note_step(state: Any) -> Step | None:
    """Address parts noted before the phase asked are confirmed before they are used."""
    waiting = [n for n in notes.heard(state, "address") if n.phase != "identify"]
    if not waiting:
        return None
    p = state.identity.profile
    parts = [n.part for n in waiting if n.part and getattr(p, n.part).value]
    if not parts:
        notes.settle(state, "address", "rejected")
        return None
    heard = card.place(state)
    return Step(
        "note_confirm",
        vars={"heard": heard},
        echo=[],
        goal=f"The caller mentioned „{heard}“ before we asked: ask whether they call about it.",
        choices=parts,
    )


def _other_reading_due(state: Any) -> bool:
    """The slots still hold the house and flat another reading of the digits found, and that
    reading was not read back yet. A reading no longer held is forgotten."""
    other = state.identify.other_reading
    if not other:
        return False
    p = state.identity.profile
    held = str(p.house.value or "") == other.get("house") and str(
        p.apartment.value or ""
    ) == other.get("apartment", "")
    if not held:
        state.identify.other_reading = {}
        return False
    return not other.get("read_back")


def _other_reading_words(state: Any) -> str:
    """„Ar teisingai supratau — Šiauliai, Dainų g., namas 5, butas 5?\""""
    p = state.identity.profile
    res = state.identify.resolution or {}
    city = (res.get("city") or {}).get("matched") or p.city.value
    street = (f"{city}, " if city else "") + str(p.street.value)
    parts = phrase("identification.phase.reading_house", house=p.house.value)
    if p.apartment.value:
        parts += ", " + phrase(
            "identification.phase.reading_apartment", apartment=p.apartment.value
        )
    return phrase("identification.phase.reading_confirm", street=street, parts=parts)


def _ask(state: Any, rt: Any, step: Step, answer: dict, text: str, progressed: bool) -> TurnPlan:
    """The step in words, with the variant for how often it was asked; the plan carries the
    written words both as the speaker's step and as the words said when it loses them."""
    from ..question import register

    idf = state.identify
    if step.kind == "ask_address" and _offer_due(state, answer):
        step = _offer_step(state)
    n = idf.asks.get(step.kind, 0)
    idf.asks[step.kind] = n + 1
    if step.kind in ("ask_code", "address_again") and n == 0:
        idf.stale_turns = 0  # a new path: the safety cap counts from here
    if step.kind in ("ask_code", "address_again"):
        idf.fruitless_values = 0
    if step.kind == "address_again":
        idf.address_again_done = True
    if step.vars.get("spent"):
        idf.address_spent = True
    no_house = step.vars.pop("no_house", None)
    words = _words(step, n)
    if step.kind == "address_confirm" and state.identify.missing:
        # „Dainų 5" to „Dainų g. 5, butas 5": the part left out is asked, not the whole again.
        words = phrase("identification.phase.confirm_missing", **state.identify.missing)
    elif step.kind == "address_confirm" and _other_reading_due(state):
        # „5 5" found as house 5, flat 5: the read-back names which number is which (once;
        # an unclear answer to it gets the usual re-ask).
        words = _other_reading_words(state)
        state.identify.other_reading["read_back"] = "1"
    state.identify.missing = {}
    if no_house:
        words = phrase("identification.phase.house_none", ask=words, **no_house)
    if answer["kind"] == "refusal":
        words = phrase("identification.phase.why_address", ask=words)
    elif answer["kind"] == "question" and answer.get("keep_wording"):
        # „Kurį adresą turite omeny?" to a read-back: the question is answered and the same
        # read-back asked in its first words — not „nesupratau atsakymo".
        words = phrase("identification.phase.answer_question", ask=_words(step, 0))
    elif answer["kind"] == "question":
        words = phrase("identification.phase.answer_question", ask=words)
    elif (
        not progressed
        and answer["kind"] == "none"
        and n >= 1
        and len(text.split()) >= limits.get("ident_repeat_heard_min_words")
        and step.kind in ("ask_address", "ask_street")
    ):
        words = phrase("identification.phase.repeat_heard", heard=text.strip()[:60])
    from .problem_gate import say_back

    lead = say_back(state)  # D-26: the problem said back first, then the step's own words
    if lead:
        words = f"{lead} {words}"
    idf.asked = {
        "step": step.kind,
        "part": step.part,
        "choices": step.choices,
        "value": step.value,
        "parts": step.choices if step.kind == "note_confirm" else [],
        # The third street ask is the spelling one: „Ž kaip Žemaitija" is read as letters.
        "spell": step.kind == "ask_street" and _variant(step, n) == 2,
        "held": list(_snapshot(state)) if step.kind == "address_again" else None,
        # An offer is asked again with its own words when its answer was unclear.
        "vars": dict(step.vars) if step.kind in ("offer", "code_offer") else None,
        # What a confirming question reads back: a repeat of it is a yes.
        "address": _asked_address(state, step) if step.kind in CONFIRM_STEPS else None,
    }
    p = state.identity.profile
    idf.echoed = [part for part in step.echo if getattr(p, part).value]
    register(state, rt, "ident", f"identify.{step.kind}")
    state.turn.identify_goal = card.render(state, step) + [f"SAY, in substance: „{words}“"]
    rt.tracer.emit("identify", action="ask", step=step.kind, variant=n + 1, part=step.part)
    return TurnPlan(
        owner="identification",
        rule=f"identify.{step.kind}",
        say=Say(kind="directive", stage="intake", goal=step.goal, text=words, fallback=words),
        awaiting=step.part,
    )


def _variant(step: Step, n: int) -> int:
    """Which wording the n-th ask of this step uses (0 = the first): they take turns, so a
    question asked again always comes in other words."""
    base = f"identification.phase.{step.kind}"
    count = 1
    while phrase_or(f"{base}_{count + 1}", None) is not None:
        count += 1
    return n % count


# Steps worded by the old ladder's phrases (one text in the YAML); the n-th ask takes the
# n-th of them in turn.
_LADDER_WORDS = {
    "ask_code": ("identification.account_code_ask", "identification.account_code_retry"),
    "code_miss": ("identification.account_code_miss",),
}


def _words(step: Step, n: int) -> str:
    base = f"identification.phase.{step.kind}"
    if step.kind == "offer":
        key = "identification.address_offer" if n == 0 else "identification.phase.offer_2"
        return phrase(key, **step.vars)
    if step.kind == "code_offer":
        from .identification import _speak_code

        if n == 0:
            code = _speak_code(step.vars["code"])
            return phrase(
                "identification.account_code_echo_offer", code=code, address=step.vars["address"]
            )
        return phrase("identification.phase.code_offer_2", address=step.vars["address"])
    if step.kind in _LADDER_WORDS:
        keys = _LADDER_WORDS[step.kind]
        vars_ = dict(step.vars)
        lead = vars_.pop("lead", None)
        vars_.pop("spent", None)
        if "code" in vars_:
            from .identification import _speak_code

            vars_["code"] = _speak_code(vars_["code"])
        words = phrase(keys[n % len(keys)], **vars_)
        return phrase("identification.phase.address_same", ask=words) if lead else words
    variant = _variant(step, n)
    return phrase(f"{base}_{variant + 1}" if variant else base, **step.vars)


def _offer_pending(state: Any) -> bool:
    """The address the caller's number is registered at, not yet taken or turned down."""
    from ...identification import offer_phone_address

    c = state.identity.phone_candidate
    return bool((offer_phone_address() or state.identify.code_offer) and c and c.get("street"))


def _offer_due(state: Any, answer: dict) -> bool:
    """The offer is asked before the address, and asked again when the answer was about
    something else. A bare yes to the address question is checked against the offer, never
    taken as one (confirm, do not guess)."""
    if not _offer_pending(state):
        return False
    asked = state.identify.asks.get("offer", 0)
    # A yes only the reader (LLM) heard is a yes to check too: the offer is asked again.
    said_yes = answer["kind"] == "yes" or answer.get("llm") == "yes"
    return asked < limits.get("ident_offer_asks_max") or said_yes


def _offer_step(state: Any) -> Step:
    c = state.identity.phone_candidate
    flat = f", butas {c['apartment']}" if c.get("apartment") else ""
    return Step(
        "offer",
        vars={"address": f"{c['street']} {c.get('house')}{flat}"},
        goal="Offer the address the caller's number is registered at (yes / no).",
    )


def give_up(state: Any, rt: Any, why: str) -> TurnPlan:
    """The paths are spent (or the caller leaves): say what happens next and end. With
    something to call back about and a number to call, the contact record asks for a
    callback (variant A, D-23) — the record, not a ticket (D-14)."""
    from ...execute.ticket import caller_id

    s = state
    heard = _address_heard(state) and why not in ("refused", "not_client")
    text = None
    if why == "not_client":
        # No code and no address we serve: only our subscribers are helped (U8).
        key = "identification.not_client_goodbye"
    elif why == "nothing_found" and caller_id(state):
        # The address and the code were tried: say what was not found — only our subscribers are
        # helped, a colleague calls back (D-23 A).
        s.closing.unidentified_reason = "callback_requested"
        s.identify.gave_up = True
        key = "identification.phase.give_up_nothing_found"
        text = phrase(key, found=_found_words(state))
    elif why == "nothing_found":
        key = "identification.phase.give_up_nothing_found_no_number"
        text = phrase(key, found=_found_words(state))
    elif heard and caller_id(state):
        s.closing.unidentified_reason = "callback_requested"
        s.identify.gave_up = True
        key = "identification.phase.give_up"
    elif heard:
        key = "identification.phase.give_up_no_number"
    else:
        # Nothing to find the caller by: the reason and how to come back (U8/U10).
        key = "identification.no_location_goodbye"
    s.identify.asked = {}
    rt.tracer.emit("identify", action="give_up", why=why, callback=s.identify.gave_up)
    return TurnPlan(
        owner="identification",
        rule=f"identify.give_up.{why}",
        action=Action(type="close", name="declined", args={"complete": True}),
        say=Say(kind="phrase", key=None if text else key, text=text, stage="intake"),
    )


def nothing_found(state: Any, rt: Any, answer: dict, text: str) -> TurnPlan:
    """The paths are spent: `more_info` first (once per spent round), then the honest end."""
    step = _more_info_or_end(state)
    if isinstance(step, Step):
        return _ask(state, rt, step, answer, text, False)
    return give_up(state, rt, "nothing_found")


def spelled_streets(rt: Any, prefix: str) -> list[str]:
    """The registry's streets the spelled letters begin, shortest first."""
    from ...evidence import _fold

    want = _fold(prefix)
    streets = rt.tools.address_registry().streets
    return sorted((st for st in streets if _fold(st).startswith(want)), key=len)


def _take_spelling(state: Any, rt: Any, prefix: str) -> None:
    """The spelled letters narrow the registry's streets (spell_mode)."""
    from .identification import _street_by_prefix_and_garble

    state.identity.spell_mode = False
    state.identify.spelled_choices = []
    garble = (state.identity.street_attempts or [None])[-1]
    if len(prefix) < (1 if garble else 2):
        return
    if not garble:
        # Letters alone that fit several streets („VIL": Vilniaus, Vilties) are offered as a
        # choice, never guessed; too many to offer, and the street is asked again.
        fits = spelled_streets(rt, prefix)
        if len(fits) > 1:
            if len(fits) <= limits.get("ident_choices_max"):
                state.identify.spelled_choices = fits
            rt.tracer.emit("identify", action="spelled_choices", prefix=prefix, streets=fits)
            return
    street = _street_by_prefix_and_garble(state, rt, prefix, garble)
    if street:
        state.identity.profile.street = Slot()
        state.identity.profile.street.propose(street, 0.9, SlotStatus.HEARD)
        rt.tracer.emit("identify", action="spelled", prefix=prefix, street=street)
