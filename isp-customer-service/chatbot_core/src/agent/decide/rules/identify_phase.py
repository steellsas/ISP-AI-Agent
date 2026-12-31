"""The identify phase that owns its goal (D-23), read through the understanding layer (D-29).

Until the customer is found and confirmed, every caller turn is this phase's: it takes the
answer to its own question as a `Reading`, writes what was heard into the notes, asks the
registry with everything heard so far and picks the ONE next step from the registry's per-part
answer:

    read (Expectation → Reading) → gather (notes, slots) → analyse (resolve_address)
        → decide (address card → next step)

Nothing here reads the caller's words: the kind, the parts (the address, the account code, a
name, a place, the letters of a spelling) and the signals („tas pats", „palaukit") come from the
reader (`understanding/rules/identify.py`, then one model call). A yes or no to a confirming
question stands only on the caller's own word; the model alone, or the model against the rules,
makes the question asked again (D-23). The mechanics are in `identify_mech.py`.
"""

from __future__ import annotations

import os
from typing import Any

from ...contract import limits
from ...identify import card, notes
from ...identify.card import PARTS, Step
from ...slots import Slot, SlotStatus
from ...understanding.contracts import AnswerKind, Expectation, Reading
from ...understanding.questions import BY_KIND, Question
from ...understanding.rules.identify import ADDRESS, FAMILIES, MODEL_PARTS, REFUSALS, family_of
from ..plan import TurnPlan
from .identify_mech import (
    _CODE_STEPS,
    _PART_STEPS,
    CONFIRM_STEPS,
    _accept_offer,
    _address_heard,
    _address_in_turn,
    _again_ask,
    _another_address,
    _apply_said,
    _ask,
    _code_ask,
    _code_or_end,
    _commit,
    _declined_step,
    _enter,
    _forget_code_digits,
    _forget_turn_address,
    _gained,
    _house_step,
    _more_info_answer,
    _note_step,
    _offer_pending,
    _resolve,
    _say_house_none,
    _snapshot,
    _stale_end,
    _take_spelling,
    _undouble_house,
    confirm_by_repeat,
    give_up,
    nothing_found,
)

_K = AnswerKind


def plan(state: Any, rt: Any) -> TurnPlan | None:
    """This turn's identify step, or None when the phase does not hold the call."""
    if not _phase_turn(state):
        _name_in_passing(state, rt)
        return None
    from ..dispatch import dispatch, may_read, read_now, reading_for

    family = family_of((state.identify.asked or {}).get("step")) or "ident_part"
    if not may_read(state, family):
        return None  # another phase's question is out: its answer is not the phase's (D-31)
    reading = reading_for(state, family) or read_now(state, rt, family, state.turn.user_input or "")
    return dispatch(family, reading, state, rt)


def _name_in_passing(state: Any, rt: Any) -> None:
    """A name said before the phase takes the call („Rasa, manau, vardas") goes into the notes
    all the same (D-23): the turn is read by the rules only, no model call."""
    s = state
    if s.identity.customer_id or s.closing.case_closed or not s.turn.user_input:
        return
    if s.turn.head_owner or s.ticket.stage:
        return
    from ..dispatch import read_now

    reading = read_now(state, rt, "ident_part", s.turn.user_input, rules_only=True)
    # Read only for the name: when the phase takes this same turn (the problem gate's commit)
    # it reads the turn itself, with the model if the rules are not sure.
    state.turn.reading["consumed"] = True
    name = reading.part("name")
    if name:
        notes.add(state, "name", name, reading.utterance)
        rt.tracer.emit("identify", action="name_noted", name=name)


def _in_registry(state: Any, rt: Any, part: str, value: str, city: str | None = None) -> bool:
    """A locality or a street the registry knows (a number is checked by the read). A street is
    looked up in the locality heard with it; only one the registry does not know at all is
    dropped — one in several localities, or in another, is the phase's to clarify."""
    if part not in ("city", "street"):
        return True
    from .identify_mech import _run

    args = {part: value}
    if part == "street" and city:
        args["city"] = city
    try:
        res = _run(state, rt, args, "identify_note_check")
    except Exception:  # pragma: no cover - a registry that did not answer keeps the part
        return True
    return ((res.get("resolution") or {}).get(part) or {}).get("status") != "not_found"


def _phase_turn(state: Any) -> bool:
    """The phase holds this turn: no customer yet, the call open, the reason for the call clear
    (an address said before it waits as notes, D-25), nobody else owns the turn."""
    s = state
    if s.identity.customer_id or s.closing.case_closed:
        return False
    if not s.turn.user_input or s.turn.head_owner or s.ticket.stage:
        return False
    return bool(s.identify.active or s.intake.problem_type)


# --- the answer as the phase reads it ----------------------------------------------------------


def _answer(reading: Reading, step: str | None = None) -> dict[str, Any]:
    """The reading in the phase's own terms: farewell, refusal, question, yes, no, value or
    none, with `llm` when only the model read it."""
    has_value = any(p.key in ADDRESS for p in reading.parts)
    llm = reading.source == "llm"
    kind = reading.kind
    if llm and kind == _K.VALUE and step in CONFIRM_STEPS:
        # An address only the model read, to a read-back or an offer, neither confirms nor
        # turns it down (D-23): its parts are heard and checked, the question asked again.
        return {"kind": "none", "llm": True}
    if kind == _K.FAREWELL:
        return {"kind": "farewell"}
    if kind == _K.REFUSAL and reading.value == "no_code":
        return {"kind": "no", "value": has_value, "no_code": True}
    if kind == _K.REFUSAL:
        return {"kind": "refusal", "llm": llm}
    if kind == _K.QUESTION:
        return {"kind": "question", "llm": llm}
    if kind == _K.YES:
        return {"kind": "yes"}
    if kind == _K.NO:
        return {"kind": "no", "value": has_value, "llm": llm}
    if kind == _K.VALUE and has_value:
        return {"kind": "value", "yes": reading.has("yes_word")}
    if "llm_yes" in reading.notes:
        # The model's yes alone confirms nothing: the step (an offer too) is asked again.
        return {"kind": "none", "llm": "yes"}
    return {"kind": "none", "llm": llm or None}


def _take_parts(state: Any, rt: Any, reading: Reading) -> None:
    """What the reading carries besides the answer: a name for the notes, the story of when it
    broke, the parts only the model read (HEARD: the registry checks them, the caller confirms
    them) and the flat the rules read from a bare number."""
    text = reading.utterance
    name = reading.part("name")
    if name:
        notes.add(state, "name", name, text)
        rt.tracer.emit("identify", action="name_noted", name=name)
    if reading.part("anamnesis") and not state.intake.anamnesis_raw:
        state.intake.anamnesis_raw = reading.part("anamnesis")
        state.intake.anamnesis_when = reading.part("anamnesis_when")
        trigger = reading.part("anamnesis_trigger") or state.intake.anamnesis_trigger
        state.intake.anamnesis_trigger = trigger
        rt.tracer.emit("anamnesis", text=state.intake.anamnesis_raw, from_opening=True)
    heard = dict(state.turn.address_reading or {})
    p = state.identity.profile
    flat = reading.part("apartment")
    if flat and not heard.get("apartment") and str(heard.get("house") or "") == flat:
        # „5" to the flat question: the number is the flat, the house stays as held.
        heard["apartment"], heard["house"] = flat, None
        if str(p.house.value or "") == flat and p.house.status == SlotStatus.HEARD:
            earlier = ((state.identify.resolution or {}).get("house") or {}).get("given")
            if earlier and str(earlier) != flat:
                p.house = Slot()
                p.house.propose(str(earlier), 0.6, SlotStatus.HEARD)
        state.turn.address_reading = heard
        rt.tracer.emit("identify", action="bare_number_flat", value=flat)
        return
    if reading.source != "llm" and "llm_irreversible" not in reading.notes:
        # The model's yes to a value question is no answer, but the part it heard with it is
        # heard like any other (T31): checked in the registry, confirmed by the read-back.
        return
    took = []
    # At a read-back or an offer a part the registry found is not confirmed yet: a different
    # one the model heard replaces it as heard, so the registry checks it and it is read back.
    confirming = (state.identify.asked or {}).get("step") in CONFIRM_STEPS
    replaced: list[str] = []
    for part in ADDRESS:
        value = reading.part(part)
        if not value or heard.get(part):
            continue
        slot = getattr(p, part)
        kept = slot.status == SlotStatus.CONFIRMED or not confirming
        if slot.value and slot.value != value and slot.status != SlotStatus.HEARD and kept:
            # A part the caller confirmed (or the registry found, away from a read-back) is
            # never replaced by a model reading — only the caller's own correction does that.
            rt.tracer.emit("identify", action="llm_part_ignored", part=part, value=value)
            continue
        city = heard.get("city") or p.city.value
        if not state.identify.active and not _in_registry(state, rt, part, value, city):
            # #115: heard by the model alone before the phase asked anything, and not in the
            # registry — no note, no question about it (the phone's offer keeps its place).
            rt.tracer.emit("identify", action="note_dropped", part=part, value=value)
            continue
        if slot.value != value:
            setattr(p, part, Slot())
            getattr(p, part).propose(value, 0.5, SlotStatus.HEARD)
            replaced.append(part)
        heard[part] = value
        took.append(part)
    if confirming and replaced:
        # Another street or house at a read-back: what was held below it belonged to the old
        # one (a flat of house 5 is no flat of house 7) unless the model heard it too.
        lowest = min(ADDRESS.index(part) for part in replaced)
        for part in ADDRESS[lowest + 1 :]:
            slot = getattr(p, part)
            if part not in took and slot.value and slot.status != SlotStatus.CONFIRMED:
                setattr(p, part, Slot())
    state.turn.address_reading = heard
    if took:
        rt.tracer.emit("identify", action="llm_read", kind=reading.kind.value, parts=took)


# --- the turn ----------------------------------------------------------------------------------


def _turn(state: Any, rt: Any, reading: Reading) -> TurnPlan | None:
    """Every answer kind but a goodbye: the same path as the phase always walked, on the
    reading instead of the words."""
    s = state
    idf = s.identify
    text = reading.utterance
    _take_parts(state, rt, reading)
    if not idf.active:
        _enter(state, rt, text)
    answer = _answer(reading, (idf.asked or {}).get("step"))
    if reading.kind == _K.QUESTION and (idf.asked or {}).get("step") in (
        "address_confirm",
        "note_confirm",
    ):
        answer["keep_wording"] = True
    if answer.get("no_code") and (idf.asked or {}).get("step") == "address_again":
        # „Neturiu jokio kodo" to the whole-address-again question: no code to ask for either.
        idf.asks["ask_code"] = max(idf.asks.get("ask_code", 0), limits.get("ident_code_asks_max"))
    heard = _read_code_or_city(state, rt, reading)
    _undouble_house(state, rt)
    rt.tracer.emit("identify", action="answer", kind=answer["kind"], asked=idf.asked.get("step"))
    if heard == "nothing_found":
        return nothing_found(state, rt, answer, text)
    if heard == "not_client":
        return give_up(state, rt, heard)
    if isinstance(heard, Step):
        idf.echoed = []
        if heard.kind == "code_offer":
            idf.stale_turns = 0
        elif heard.kind != "code_miss":  # a code not found has its own limit
            idf.stale_turns += 1
            if idf.stale_turns >= limits.get("ident_no_progress_max"):
                return give_up(state, rt, _stale_end(state))
        return _ask(state, rt, heard, answer, text, heard.kind == "code_offer")
    before = _snapshot(state)
    asked = (idf.asked or {}).get("step")
    asked_vars = dict((idf.asked or {}).get("vars") or {})
    committed = _read_reply(state, rt, reading, answer)
    if committed:
        return None  # identified: the rest of the chain words the next step (the name)
    # A refusal read by the model is explained like any other, but only the caller's own
    # words, read by the rules, count towards ending the call.
    if answer["kind"] == "refusal" and not answer.get("llm"):
        idf.refusals += 1
        if idf.refusals >= limits.get("ident_refusals_max"):
            return give_up(state, rt, "refused")
    _resolve(state, rt)
    progressed = _snapshot(state) != before and _gained(before, _snapshot(state))
    idf.stale_turns = 0 if progressed else idf.stale_turns + 1
    if progressed:
        idf.fruitless_values = 0
        idf.address_spent = False
    elif answer["kind"] == "value" or answer.get("value"):
        idf.fruitless_values += 1
    rt.tracer.emit(
        "identify",
        action="progress" if progressed else "no_progress",
        stale=idf.stale_turns,
        card=card.render(state, None)[1:],
    )
    if idf.stale_turns >= limits.get("ident_no_progress_max"):
        return give_up(state, rt, _stale_end(state))
    declined = (
        idf.code_declined
        and asked == "code_offer"
        and answer["kind"] == "no"
        and not _address_in_turn(state)
    )
    again = (
        _offer_again(state, asked, asked_vars, answer, progressed)
        or _note_step(state)
        or (_declined_step(state) if declined else None)
        or _again_step(state, answer, reading, progressed)
    )
    if again == "nothing_found":
        return nothing_found(state, rt, answer, text)
    step = again or _code_step(state, answer, progressed) or card.next_step(state)
    if step.kind == "house_again":
        step = _house_step(state, step, reading.has("said_before"))
        if step == "nothing_found":
            return nothing_found(state, rt, answer, text)
    else:
        _say_house_none(state, step)
    return _ask(state, rt, step, answer, text, progressed)


def _farewell(state: Any, rt: Any, reading: Reading) -> TurnPlan:
    _take_parts(state, rt, reading)
    return give_up(state, rt, "farewell")


def _refusal(state: Any, rt: Any, reading: Reading) -> TurnPlan | None:
    """„Nesakysiu adreso" is explained and counted (`_turn`); „neturiu kodo" is read there as
    the no to the code."""
    return _turn(state, rt, reading)


def _offer_again(
    state: Any, asked: str | None, asked_vars: dict, answer: dict, progressed: bool
) -> Step | None:
    """An offer (the phone's or the code's address) answered with neither a yes nor a no of the
    caller's own — the model alone, or the model against the caller's word — is asked again in
    other words, never dropped and never taken (D-23)."""
    if asked not in ("offer", "code_offer") or progressed or answer["kind"] != "none":
        return None
    if not _offer_pending(state) or not asked_vars.get("address"):
        return None
    if state.identify.asks.get(asked, 0) >= limits.get("ident_offer_asks_max"):
        return None
    goal = (
        "The answer to the offer was unclear: ask it again (yes / no)."
        if asked == "offer"
        else "The answer to the code's address was unclear: ask again whether the service fails "
        "there (yes / no)."
    )
    return Step(asked, vars=asked_vars, goal=goal)


def _read_reply(state: Any, rt: Any, reading: Reading, answer: dict) -> bool:
    """The answer to the phase's own last question. True when it identified the caller."""
    idf = state.identify
    asked = idf.asked or {}
    step = asked.get("step")
    kind = answer["kind"]
    p = state.identity.profile
    yes = kind == "yes" or answer.get("yes")
    # Parts echoed in the question and not corrected now are confirmed (aidas + taip).
    if kind not in ("no", "refusal") and idf.echoed:
        heard = state.turn.address_reading or {}
        for part in idf.echoed:
            slot = getattr(p, part)
            if slot.value and not heard.get(part) and slot.status != SlotStatus.CONFIRMED:
                slot.propose(slot.value, 1.0, SlotStatus.CONFIRMED)
                notes.settle(state, "address", "confirmed", part)
    idf.echoed = []
    repeat = confirm_by_repeat(state, answer) if step in CONFIRM_STEPS else None
    if step == "address_confirm":
        # „Dainų gatvė 5 butas 5" or „Taip, Dainų 5" to the read-back confirms it; „Dainų 5"
        # alone asks the flat; „Ne, Dainų 5-5" asks again.
        if repeat == "commit" or (yes and kind != "value"):
            return _commit(state, rt)
        if repeat in ("clarify", "keep"):
            return False
        if kind in ("no", "value"):
            from .identification import forget_heard_numbers

            forget_heard_numbers(state, rt)
            _apply_said(state)
            idf.found_customer = None
        return False
    if step == "note_confirm":
        parts = asked.get("parts") or []
        if yes:
            for part in parts:
                slot = getattr(p, part)
                if slot.value:
                    slot.propose(slot.value, 1.0, SlotStatus.CONFIRMED)
            notes.settle(state, "address", "confirmed")
            rt.tracer.emit("identify", action="note_confirmed", parts=parts)
        elif kind == "no":
            said = {n.part for n in state.notes.items if n.kind == "address"}
            for part in PARTS:
                # The parts the caller named go, and what the registry derived from them.
                if part in parts or (getattr(p, part).value and part not in said):
                    setattr(p, part, Slot())
            notes.settle(state, "address", "rejected")
            _apply_said(state)
            rt.tracer.emit("identify", action="note_rejected", parts=parts)
        elif kind == "value":
            notes.settle(state, "address", "confirmed")
            _apply_said(state)
        return False
    if step in ("offer", "code_offer") or (_offer_pending(state) and reading.has("this_address")):
        if (repeat == "commit" or (yes and kind != "value")) and _offer_pending(state):
            return _accept_offer(state, rt)
        if repeat in ("clarify", "keep"):
            return False  # the offer's own address, said in part or with a no: it stands
        if kind in ("no", "value"):
            if step == "code_offer":
                idf.code_declined = True
            state.identity.phone_candidate = None
            idf.code_offer = False
            _apply_said(state)
        # Anything else (when it broke, a name, an unclear answer) leaves the offer standing.
        return False
    if step in FAMILIES["ident_choice"]:
        locality = step not in ("choose_street", "choose_street_one")
        chosen = _chosen(reading, asked.get("choices") or [], yes, asked.get("value"))
        if chosen and locality:
            p.city = Slot()
            p.city.propose(chosen, 0.95, SlotStatus.RESOLVED)
            idf.narrow_street = True
            rt.tracer.emit("identify", action="locality_chosen", value=chosen)
        elif chosen:
            p.street = Slot()
            p.street.propose(chosen, 0.95, SlotStatus.RESOLVED)
            idf.spelled_choices = []
            rt.tracer.emit("identify", action="street_chosen", value=chosen)
        elif kind == "no" and step in ("locality_elsewhere", "house_elsewhere"):
            idf.narrow_street = True
            _apply_said(state)
        elif kind == "no" and not locality:
            p.street = Slot()
            idf.spelled_choices = []  # none of the offered: the street is asked again
            _apply_said(state)
        elif kind == "value" or (locality and answer.get("value")):
            if not locality and reading.part("street"):
                idf.spelled_choices = []  # the caller says the street itself
            _apply_said(state)
        return False
    if reading.has("spelling"):
        # Asked („Ž kaip Žemaitija") or started by the caller: the reader says which.
        _take_spelling(state, rt, reading.part("spelled") or "")
        _apply_said(state, only=("house", "apartment"))
        return False
    if kind == "value" or answer.get("value"):
        # „Ne, Tilžės gatvė 60" to the house question: what is said now replaces what we held.
        _apply_said(state)
    placed = _read_place(state, rt, reading)
    if not placed and step in ("ask_street", "ask_address") and kind == "none":
        _read_raw_street(state, rt, reading)
    return False


def _chosen(reading: Reading, choices: list[str], yes: bool, value: str | None) -> str | None:
    """The choice the caller named (by name or position, read by the rules; or the model's
    pick from the choices), or a yes to the one offered."""
    named = reading.part("choice")
    if named:
        return named
    if reading.source == "llm" and reading.kind == _K.VALUE and reading.value in choices:
        return reading.value
    if not choices:
        return value if yes else None
    if yes and (value or len(choices) == 1):
        return value or choices[0]
    return None


def _read_place(state: Any, rt: Any, reading: Reading) -> bool:
    """„Šiaulių rajonas", „Ginkūnai": a place said alone is the locality — a district without
    a village makes the registry list the district's villages."""
    if (state.turn.address_reading or {}).get("city"):
        return True
    if not reading.has("place_named"):
        return False
    locality = reading.part("place")
    p = state.identity.profile
    if locality and p.city.value != locality:
        p.city = Slot()
        p.city.propose(str(locality), 0.9, SlotStatus.HEARD)
        rt.tracer.emit("identify", action="place", value=locality)
    return True


def _read_raw_street(state: Any, rt: Any, reading: Reading) -> None:
    """The street was asked and no registry street was read: the word the caller said is kept
    as heard, so the registry can be searched around it in the known locality."""
    word = reading.part("street_raw")
    if not word or (state.turn.address_reading or {}).get("street"):
        return
    p = state.identity.profile
    p.street = Slot()
    p.street.propose(word, 0.4, SlotStatus.HEARD)
    garble = reading.part("street_garble") or word
    state.identity.street_attempts = [*state.identity.street_attempts[-3:], garble]
    state.identify.narrow_street = True
    rt.tracer.emit("identify", action="raw_street", value=word)


# --- the account code and the service area ------------------------------------------------


def _read_code_or_city(state: Any, rt: Any, reading: Reading) -> Step | str | None:
    """Read before the address: an account code („AB-10104") is never a house number, and a
    city we do not serve („Vilnius") is never Šiauliai's Vilniaus g. Returns the step this
    turn asks, "not_client" when there is no code and nothing to find, or None for the
    address card to go on."""
    from .identification import find_by_code

    idf = state.identify
    asked = (idf.asked or {}).get("step")
    code = reading.part("account_code")
    # Bare digits are the code only when it was asked and no street came with them: „Žemaitės
    # 10103" is an address.
    bare = asked in _CODE_STEPS and not (state.turn.address_reading or {}).get("street")
    if code and (reading.has("code_lettered") or bare or reading.has("names_code")):
        _forget_code_digits(state, code)
        rt.tracer.emit("identify", action="code", value=code)
        cand = find_by_code(state, rt, code)
        if cand and cand.get("street"):
            idf.code_offer = True
            flat = f", butas {cand['apartment']}" if cand.get("apartment") else ""
            return Step(
                "code_offer",
                vars={"code": code, "address": f"{cand['street']} {cand.get('house')}{flat}"},
                goal=(
                    "Say the account code heard and the address it holds; ask whether the "
                    "service fails at this address (yes / no)."
                ),
            )
        if cand:
            # The code is a customer's, but the registry holds no street for them: nothing to
            # offer, so the address is asked like any other caller's.
            state.identity.phone_candidate = None
            rt.tracer.emit("identify", action="code_without_address", value=code)
            return None
        idf.code_misses += 1
        if idf.code_misses > limits.get("account_code_miss_max"):
            # An address was heard and not found either: say so and leave a callback request.
            return "nothing_found" if idf.address_spent else "not_client"
        return Step(
            "code_miss",
            vars={"code": code},
            goal="The account code heard is not in the registry: say it and ask it again.",
        )
    if asked in _CODE_STEPS:
        waits = reading.has("code_wait")
        no_code = reading.kind == _K.REFUSAL and reading.value == "no_code"
        if no_code:
            # No code to give: the phase does not ask for it again.
            idf.asks["ask_code"] = max(
                idf.asks.get("ask_code", 0), limits.get("ident_code_asks_max")
            )
        place = _address_in_turn(state) or reading.has("served_city")
        if waits and not place:
            # „Neturiu dabar, palaukit": the caller is looking for it — asked again.
            return _code_ask(asked)
        if no_code and not place:
            if idf.address_spent:
                return "nothing_found"  # the address was asked again and is not found either
            if _address_heard(state):
                return None  # no code, but an address is being built: its next part is asked
            return "not_client"
        said_yes = reading.kind == _K.YES or reading.has("yes_word")
        if not place and (reading.has("names_code") or said_yes):
            # „Taip, palaukit" or the code talked about without its digits: how it looks.
            return _code_ask(asked)
    elif asked in _PART_STEPS and reading.has("names_code") and not _address_in_turn(state):
        # „Aš diktuoju abonento kodą" while a part of the address is asked: the code is asked
        # for, not the house again. The caller offers it, so the phase's own code asks stay.
        rt.tracer.emit("identify", action="code_offered", asked=asked)
        return Step(
            "code_go",
            goal="The caller wants to give the account code: ask them to say it.",
        )
    city = reading.part("city_outside")
    if city:
        from ...contract.locale import lang

        _forget_turn_address(state)
        if not state.identity.city_not_served_said:
            state.identity.city_not_served_said = True
            rt.tracer.emit("identify", action="city_not_served", city=city)
            return Step(
                "city_not_served",
                vars={"city": lang().locative(city)},
                goal="We serve only Šiauliai city and district: say so, ask for an address here.",
            )
        if idf.asks.get("ask_code", 0) < limits.get("ident_code_asks_max"):
            return _code_ask()
        # The code was asked enough or the caller has none: an address being built goes on,
        # otherwise there is nothing to find the caller by.
        return None if _address_heard(state) else "not_client"
    return None


def _code_step(state: Any, answer: dict, progressed: bool) -> Step | None:
    """The account code is asked when the address brings nothing new: after
    `ident_code_after_stale` such turns, or when the caller stays with a city we do not
    serve. A question about it asks it again."""
    if progressed:
        return None
    idf = state.identify
    asked = (idf.asked or {}).get("step")
    if asked in _CODE_STEPS and answer["kind"] in ("question", "refusal"):
        return _code_ask(asked)
    if idf.asks.get("ask_code", 0) >= limits.get("ident_code_asks_max"):
        return None
    after = limits.get("ident_code_after_stale")
    answered = (
        idf.stale_turns >= after
        and sum(idf.asks.values()) >= after
        and not _offer_pending(state)
        and not any(
            ln.part == "street" and ln.state in ("found", "confirmed") for ln in card.lines(state)
        )
    )
    # „Tikrai Vilnius", „ne", „kito neturiu" to the served-area question: the code is next.
    stays = asked == "city_not_served" and answer["kind"] in ("no", "none")
    if stays or answered:
        return _code_ask()
    return None


def _again_step(state: Any, answer: dict, reading: Reading, progressed: bool) -> Step | str | None:
    """The address parts lead nowhere: the whole address is asked again, once. The same
    address again („tas pats", or nothing new in the registry) is said back and the account
    code is asked; when the code is not there either, the caller is asked for anything else
    (`more_info`), then the call ends."""
    idf = state.identify
    asked = (idf.asked or {}).get("step")
    kind = answer["kind"]
    if asked == "more_info":
        return _more_info_answer(state, kind, progressed)
    if asked == "address_again":
        held = (idf.asked or {}).get("held")
        missing = ((idf.resolution or {}).get("house") or {}).get("status") == "not_found"
        if _another_address(held, _snapshot(state), missing) if held else progressed:
            return None  # another address: the registry's answer leads on
        if kind in ("question", "refusal"):
            return _again_ask()
        if reading.has("same_address") or kind == "value" or answer.get("value"):
            return _code_or_end(state, same=True)
        if kind == "no":
            return _code_or_end(state)
        # A bare yes, a name, „nežinau": no address in it — asked again in other words.
        if idf.asks.get("address_again", 0) < limits.get("ident_address_again_asks_max"):
            return _again_ask()
        return _code_or_end(state)
    if progressed or not _address_heard(state):
        return None
    if idf.address_spent and asked in _CODE_STEPS and kind == "none":
        return _code_or_end(state)  # after the retry the code is the last path left
    if idf.fruitless_values < limits.get("ident_retry_after_stale"):
        return None
    return _code_or_end(state) if idf.address_again_done else _again_ask()


# --- the questions (D-29): the expectation and a handler per answer kind -----------------------

# The kinds the model alone may not act on, per family: a yes / no that confirms or drops, a
# goodbye, „no code" (D-23: the model gives a signal, the caller's own words act).
_IRREVERSIBLE = {
    "ident_confirm": [_K.YES, _K.NO, _K.FAREWELL],
    "ident_choice": [_K.YES, _K.NO, _K.FAREWELL],
    "ident_part": [_K.YES, _K.FAREWELL],
    "ident_code": [_K.YES, _K.NO, _K.REFUSAL, _K.FAREWELL],
    "ident_again": [_K.YES, _K.NO, _K.REFUSAL, _K.FAREWELL],
    "ident_city_unserved": [_K.YES, _K.NO, _K.FAREWELL],
}
_EXPECTS = {
    "ident_confirm": "yes_no_or_value",
    "ident_choice": "choice",
    "ident_part": "value",
    "ident_code": "value",
    "ident_again": "yes_no_or_value",
    "ident_city_unserved": "yes_no_or_value",
}


def _is_open(family: str):
    def is_open(state: Any) -> bool:
        step = (state.identify.asked or {}).get("step")
        return _phase_turn(state) and (family_of(step) or "ident_part") == family

    return is_open


def _expectation_for(family: str):
    def expectation(state: Any, rt: Any) -> Expectation:
        from ...dialog_utils import last_agent_question

        asked = state.identify.asked or {}
        step = asked.get("step")
        try:
            registry = rt.tools.address_registry()
            street_names, localities = list(registry.street_names), list(registry.localities)
        except Exception:  # pragma: no cover - a registry that did not load
            street_names, localities = [], []
        p = state.identity.profile
        choices = list(asked.get("choices") or []) if family == "ident_choice" else []
        return Expectation(
            question_id=family,
            expects=_EXPECTS[family],
            value_type="address",
            choices=choices or None,
            anchor=last_agent_question(state) or "",
            refusals=REFUSALS,
            irreversible=_IRREVERSIBLE[family],
            use_llm=os.getenv("IDENT_READER", "on").strip().lower() != "off",
            consensus=family == "ident_confirm",
            parts=MODEL_PARTS,
            context={
                "step": step,
                "spell": bool(asked.get("spell")),
                "address_reading": dict(state.turn.address_reading or {}),
                "house_known": bool(p.house.value),
                "city_known": bool(p.city.value),
                "note_names": [n.value for n in state.notes.items if n.kind == "name"],
                "street_names": street_names,
                "localities": localities,
                "anamnesis_open": not state.intake.anamnesis_raw,
                "locality_choice": step in FAMILIES["ident_choice"]
                and step not in ("choose_street", "choose_street_one"),
            },
        )

    return expectation


def _handlers() -> dict[AnswerKind, Any]:
    return {
        _K.YES: _turn,
        _K.NO: _turn,
        _K.VALUE: _turn,
        _K.QUESTION: _turn,
        _K.REFUSAL: _refusal,
        _K.FAREWELL: _farewell,
        _K.OTHER_ANSWER: _turn,
        _K.UNCLEAR: _turn,
    }


QUESTIONS = [
    Question(
        id=family,
        owner="identify",
        mixed=BY_KIND,
        # An address part is the phase's own question while no other step is out.
        standing=family == "ident_part",
        is_open=_is_open(family),
        expectation=_expectation_for(family),
        handlers=_handlers(),
        # The identify turns make no merged perception call; the phase reads its own answer
        # when the turn reaches it (no model call for a turn another rule takes).
        replaces_perception=False,
        lazy=True,
    )
    for family in FAMILIES
]
