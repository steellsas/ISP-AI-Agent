"""The identify phase that owns its goal (D-23, `PHASE_OWNED=identify`).

Until the customer is found and confirmed, every caller turn is this phase's: it reads the
answer to its own question, writes what was heard into the notes, asks the registry with
everything heard so far and picks the ONE next step from the registry's per-part answer:

    gather (notes, slots) → analyse (resolve_address) → decide (address card → next step)

A new or confirmed part is progress and resets the count; a partial address never ends the
call. Only many turns with nothing new (the safety cap), a second refusal or a goodbye end
it — with a callback request on the contact record (variant A) when there is something to
call back about. The speaker words the step; a reply that loses it or asks about something
else is replaced by the step's own words.
"""

from __future__ import annotations

from typing import Any

from ...contract import limits
from ...contract.locale import lang, phrase, phrase_or, vocab
from ...identify import card, notes, phase_owned
from ...identify.card import PARTS, Step
from ...slots import Slot, SlotStatus
from ..plan import Action, Say, TurnPlan

_RANK = {
    SlotStatus.EMPTY: 0,
    SlotStatus.HEARD: 1,
    SlotStatus.RESOLVED: 2,
    SlotStatus.CONFIRMED: 3,
}


def plan(state: Any, rt: Any) -> TurnPlan | None:
    """This turn's identify step, or None when the phase does not hold the call."""
    s = state
    if not phase_owned("identify") or s.identity.customer_id or s.closing.case_closed:
        return None
    text = s.turn.user_input
    if not text or s.turn.head_owner or s.ticket.stage:
        return None
    idf = s.identify
    _take_name(state, rt, text)
    if not idf.active:
        if not (s.intake.problem_type or _address_heard(state)):
            return None  # nothing to identify for yet: the intake gate asks the problem
        _enter(state, rt, text)
    elif not s.intake.anamnesis_raw:
        _capture_anamnesis(state, rt, text)
    heard = _read_code_or_city(state, rt, text)
    _undouble_house(state, rt)
    answer = read_answer(state, text)
    if answer["kind"] == "none" and heard is None:
        answer = _llm_reading(state, rt, text) or answer
    rt.tracer.emit("identify", action="answer", kind=answer["kind"], asked=idf.asked.get("step"))
    if answer["kind"] == "farewell":
        return give_up(state, rt, "farewell")
    if heard in ("not_client", "nothing_found"):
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
    committed = _read_reply(state, rt, text, answer)
    if committed:
        return None  # identified: the rest of the chain words the next step (the name)
    # A refusal read by the reader (LLM) is explained like any other, but only the caller's
    # own words, read by the rules, count towards ending the call.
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
    again = _note_step(state) or _again_step(state, answer, text, progressed)
    if again == "nothing_found":
        return give_up(state, rt, "nothing_found")
    step = again or _code_step(state, answer, progressed) or card.next_step(state)
    if step.kind == "house_again":
        step = _house_step(state, step, text)
        if step == "nothing_found":
            return give_up(state, rt, "nothing_found")
    else:
        _say_house_none(state, step)
    return _ask(state, rt, step, answer, text, progressed)


def _stale_end(state: Any) -> str:
    """The safety cap: when the address and the code were both tried, the honest end says
    what was not found; otherwise nothing new came for too long."""
    return "nothing_found" if state.identify.address_spent else "no_progress"


# --- entering the phase -------------------------------------------------------------------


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
    state.intake.anamnesis_asked = True  # the old ladder's "address phase is live" marker
    _capture_anamnesis(state, rt, text)
    rt.tracer.emit("identify", action="enter", notes=len(notes.heard(state, "address")))


def _capture_anamnesis(state: Any, rt: Any, text: str) -> None:
    """What the caller already said about when it broke is kept, as the old ladder did."""
    from ...perceive.nlu import extract_anamnesis

    read = extract_anamnesis(text)
    if read.get("when") not in (None, "unknown") or read.get("trigger"):
        state.intake.anamnesis_raw = text.strip()[:200]
        state.intake.anamnesis_when = read.get("when")
        state.intake.anamnesis_trigger = read.get("trigger")
        rt.tracer.emit("anamnesis", text=state.intake.anamnesis_raw, from_opening=True)


def _take_name(state: Any, rt: Any, text: str) -> None:
    """A name said in passing, in any turn, goes into the notes; it is confirmed once the
    customer is identified (the name ladder says it back)."""
    from ...perceive.caller import name_in_passing

    try:
        streets = list(rt.tools.address_registry().street_names)
    except Exception:  # pragma: no cover - a registry that did not load
        streets = []
    name = name_in_passing(text, streets)
    if name:
        notes.add(state, "name", name, text)
        rt.tracer.emit("identify", action="name_noted", name=name)


# --- reading the answer -------------------------------------------------------------------


def read_answer(state: Any, text: str) -> dict[str, Any]:
    """What kind of answer this is: farewell, refusal, question, yes, no, value or none."""
    from ...perceive.detectors import (
        detect_address_confirm,
        detect_farewell,
        is_real_question,
    )
    from .head import refuses_to_continue

    low = text.lower()
    reading = state.turn.address_reading or {}
    has_value = any(reading.get(k) for k in ("city", "street", "house", "apartment"))
    if detect_farewell(text) or refuses_to_continue(text):
        return {"kind": "farewell"}
    if any(m in low for m in vocab("address_refused")):
        return {"kind": "refusal"}
    verdict = detect_address_confirm(text)
    if verdict == "yes" and not _says_yes(text):
        verdict = None  # „jo" inside „rajonas" is no yes
    if verdict == "no":
        return {"kind": "no", "value": has_value}
    if verdict == "yes" and not has_value:
        return {"kind": "yes"}
    if is_real_question(text) and not has_value:
        return {"kind": "question"}
    if has_value or verdict == "yes":
        return {"kind": "value", "yes": verdict == "yes"}
    return {"kind": "none"}


def _llm_reading(state: Any, rt: Any, text: str) -> dict[str, Any] | None:
    """The rules read nothing: the identification reader (LLM) gives signals — address parts
    with the caller's quote, the answer kind, a name. Parts land as HEARD only, so the
    registry checks them and the caller confirms them; a goodbye is never taken from it (the
    rules own the end of a call)."""
    import os

    if os.getenv("IDENT_READER", "on").lower() == "off":
        return None
    if len(text.split()) < limits.get("ident_reader_min_words"):
        return None
    from ...dialog_utils import last_agent_question
    from ...perceive.understand import understand_identity

    read = understand_identity(text, anchor=last_agent_question(state) or "", model=rt.config.model)
    if not read:
        return None
    rt.tracer.emit("identify", action="llm_read", answer=read["answer"], parts=read["parts"])
    p = state.identity.profile
    reading = dict(state.turn.address_reading or {})
    took = False
    for item in read["parts"]:
        if item["confidence"] < limits.get("ident_reader_min_confidence"):
            continue
        part, value = item["part"], item["value"]
        slot = getattr(p, part)
        if slot.value and slot.value != value and slot.status != SlotStatus.HEARD:
            # A part the registry found or the caller confirmed is never replaced by a model
            # reading — only the caller's own correction (read by the rules) does that.
            rt.tracer.emit("identify", action="llm_part_ignored", part=part, value=value)
            continue
        if slot.value != value:
            setattr(p, part, Slot())
            getattr(p, part).propose(value, 0.5, SlotStatus.HEARD)
        reading[part] = value
        took = True
    state.turn.address_reading = reading
    if read["name"]:
        notes.add(state, "name", read["name"].capitalize(), text)
    # The reader's yes confirms nothing: a commit, the offer or a choice takes the caller's own
    # yes, read by the rules. Its yes alone asks the same step again.
    if took:
        return {"kind": "value", "yes": False}
    if read["answer"] == "yes":
        rt.tracer.emit("identify", action="llm_yes_ignored")
        return {"kind": "none", "llm": "yes"}
    if read["answer"] in ("no", "question", "refusal"):
        return {"kind": read["answer"], "llm": True}
    return None


def _says_yes(text: str) -> bool:
    """A yes said as a word („taip", „jo", „mhm"), never a marker inside another word."""
    from ...evidence import _fold

    low = _fold(text)
    tokens = [t.strip(".,!?…") for t in low.split()]
    words = [_fold(w) for w in vocab("ident_yes_words")]
    return any(t == w or (len(w) >= 5 and t.startswith(w)) for t in tokens for w in words) or any(
        _fold(m) in low for m in vocab("ident_yes_phrases")
    )


def _read_reply(state: Any, rt: Any, text: str, answer: dict) -> bool:
    """The answer to the phase's own last question. True when it identified the caller."""
    idf = state.identify
    asked = idf.asked or {}
    step = asked.get("step")
    kind = answer["kind"]
    p = state.identity.profile
    yes = kind == "yes" or answer.get("yes")
    # Parts echoed in the question and not corrected now are confirmed (aidas + taip).
    if kind not in ("no", "refusal") and idf.echoed:
        reading = state.turn.address_reading or {}
        for part in idf.echoed:
            slot = getattr(p, part)
            if slot.value and not reading.get(part) and slot.status != SlotStatus.CONFIRMED:
                slot.propose(slot.value, 1.0, SlotStatus.CONFIRMED)
                notes.settle(state, "address", "confirmed", part)
    idf.echoed = []
    if step == "address_confirm":
        if yes and kind != "value":
            return _commit(state, rt)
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
    if step in ("offer", "code_offer") or (_offer_pending(state) and _names_this_address(text)):
        if yes and kind != "value" and _offer_pending(state):
            return _accept_offer(state, rt)
        if kind in ("no", "value"):
            state.identity.phone_candidate = None
            idf.code_offer = False
            _apply_said(state)
        # Anything else (when it broke, a name) leaves the offer standing: it is asked again.
        return False
    if step in (
        "choose_locality",
        "ask_village",
        "locality_unclear",
        "locality_elsewhere",
        "house_elsewhere",
    ):
        chosen = _pick(text, asked.get("choices") or [], yes, asked.get("value"), locality=True)
        if chosen:
            p.city = Slot()
            p.city.propose(chosen, 0.95, SlotStatus.RESOLVED)
            idf.narrow_street = True
            rt.tracer.emit("identify", action="locality_chosen", value=chosen)
        elif kind == "no" and step in ("locality_elsewhere", "house_elsewhere"):
            idf.narrow_street = True
            _apply_said(state)
        elif kind == "value" or answer.get("value"):
            _apply_said(state)
        return False
    if step in ("choose_street", "choose_street_one"):
        chosen = _pick(text, asked.get("choices") or [], yes, asked.get("value"), locality=False)
        if chosen:
            p.street = Slot()
            p.street.propose(chosen, 0.95, SlotStatus.RESOLVED)
            rt.tracer.emit("identify", action="street_chosen", value=chosen)
        elif kind == "no":
            p.street = Slot()
            _apply_said(state)
        elif kind == "value":
            _apply_said(state)
        return False
    if asked.get("spell") and f" {vocab('spell_anchor')[0]} " in f" {text.lower()} ":
        _read_spelling(state, rt, text)
        return False
    if kind == "value" or answer.get("value"):
        # „Ne, Tilžės gatvė 60" to the house question: what is said now replaces what we held.
        _apply_said(state)
    placed = _read_place(state, rt, text)
    if not placed and step in ("ask_street", "ask_address") and kind == "none":
        _read_raw_street(state, rt, text)
    return False


def _accept_offer(state: Any, rt: Any) -> bool:
    """The caller's yes to the address their number is registered at."""
    cand = state.identity.phone_candidate or {}
    p = state.identity.profile
    for part in PARTS:
        if cand.get(part):
            getattr(p, part).propose(str(cand[part]), 1.0, SlotStatus.CONFIRMED)
    return _commit(state, rt)


def _names_this_address(text: str) -> bool:
    """„Taip, dėl šito adreso": the yes points at the address offered before."""
    from ...evidence import _fold

    low = _fold(text)
    return any(_fold(m) in low for m in vocab("offer_this_address"))


def _read_place(state: Any, rt: Any, text: str) -> bool:
    """„Šiaulių rajonas", „Ginkūnai": a place said alone is the locality — a district without
    a village makes the registry list the district's villages."""
    from .identification import _place_only

    if (state.turn.address_reading or {}).get("city"):
        return True
    place = _place_only(state, rt, state, text)
    if place is None:
        return False
    p = state.identity.profile
    locality = place.get("locality")
    if place.get("district") and (locality is None or locality == vocab("district_city")[0]):
        locality = vocab("district_name")[0]
    if locality and p.city.value != locality:
        p.city = Slot()
        p.city.propose(str(locality), 0.9, SlotStatus.HEARD)
        rt.tracer.emit("identify", action="place", value=locality)
    return True


def _read_raw_street(state: Any, rt: Any, text: str) -> None:
    """The street was asked and no registry street was read: the word the caller said is
    kept as heard, so the registry can be searched around it in the known locality
    („Žėmo" in Ginkūnai → „Žeimių g.?")."""
    from ...evidence import _fold

    reading = state.turn.address_reading or {}
    if reading.get("street") or any(ch.isdigit() for ch in text):
        return
    if not state.identity.profile.city.value:
        return  # no locality to search around: „Andrius" is not a street to look up
    if _introduces_caller(state, text):
        return
    if len(text.split()) > limits.get("short_utterance_max_words"):
        return  # a sentence, not a street said alone — the reader (LLM) reads those
    skip = tuple(_fold(w) for w in vocab("ident_not_a_street"))
    words = [w.strip(".,!?") for w in text.split()]
    words = [w for w in words if len(w) >= 4 and w.isalpha() and not _fold(w).startswith(skip)]
    if not words:
        return
    word = max(words, key=len)
    p = state.identity.profile
    p.street = Slot()
    p.street.propose(word, 0.4, SlotStatus.HEARD)
    state.identity.street_attempts = [*state.identity.street_attempts[-3:], _fold(word)]
    state.identify.narrow_street = True
    rt.tracer.emit("identify", action="raw_street", value=word)


def _introduces_caller(state: Any, text: str) -> bool:
    """„Petras, nuomininkas", „Jonas, aš sutartį sudaręs": the caller says who they are."""
    from ...contract.locale import vocab_map
    from ...evidence import _fold

    low = text.lower()
    marks = [m for group in vocab_map("caller_relation_marks").values() for m in group]
    if any(m in low for m in (*marks, *vocab("caller_not_holder"))):
        return True
    names = {_fold(n.value) for n in state.notes.items if n.kind == "name"}
    return any(_fold(w.strip(".,!?")) in names for w in text.split())


def _apply_said(state: Any) -> None:
    """Parts the caller states now replace what we held — a correction is never outranked by
    an older reading."""
    reading = state.turn.address_reading or {}
    p = state.identity.profile
    for part in PARTS:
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


def _pick(
    text: str, choices: list[str], yes: bool, value: str | None, *, locality: bool
) -> str | None:
    """The choice the caller named: by name, by position („antrą"), or a yes to the one offered."""
    from ...evidence import _fold
    from ...tooling.address_matching import locality_match_score, street_match_score

    if not choices:
        return value if yes else None
    low = _fold(text)
    for i, words in enumerate(vocab("choice_ordinals")):
        if i < len(choices) and any(_fold(w) in low for w in words.split("|")):
            return choices[i]
    score = locality_match_score if locality else street_match_score
    scored = []
    for choice in choices:
        best = max(
            (score(tok, choice) for tok in text.replace(",", " ").split() if len(tok) >= 3),
            default=0.0,
        )
        scored.append((best, choice))
    scored.sort(key=lambda x: x[0], reverse=True)
    if scored and scored[0][0] >= limits.get("ident_choice_match_min"):
        return scored[0][1]
    if yes and (value or len(choices) == 1):
        return value or choices[0]
    return None


def _read_spelling(state: Any, rt: Any, text: str) -> None:
    """„Ž kaip Žemaitija, E kaip Ema": the letters narrow the registry's streets (spell_mode)."""
    from .identification import _spell_prefix, _street_by_prefix_and_garble

    state.identity.spell_mode = False
    prefix = _spell_prefix(text)
    garble = (state.identity.street_attempts or [None])[-1]
    if len(prefix) < (1 if garble else 2):
        return
    street = _street_by_prefix_and_garble(state, rt, prefix, garble)
    if street:
        state.identity.profile.street = Slot()
        state.identity.profile.street.propose(street, 0.9, SlotStatus.HEARD)
        rt.tracer.emit("identify", action="spelled", prefix=prefix, street=street)


# --- the account code and the service area ------------------------------------------------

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


def _read_code_or_city(state: Any, rt: Any, text: str) -> Step | str | None:
    """Read before the address: an account code („AB-10104") is never a house number, and a
    city we do not serve („Vilnius") is never Šiauliai's Vilniaus g. Returns the step this
    turn asks, "not_client" when there is no code and nothing to find, or None for the
    address card to go on."""
    from .identification import _read_account_code, find_by_code, unserved_city

    idf = state.identify
    asked = (idf.asked or {}).get("step")
    code, lettered = _read_account_code(text)
    # Bare digits are the code only when it was asked and no street came with them: „Žemaitės
    # 10103" is an address.
    bare = asked in _CODE_STEPS and not (state.turn.address_reading or {}).get("street")
    if code and (lettered or bare or _names_code(text)):
        _forget_code_digits(state, code)
        rt.tracer.emit("identify", action="code", value=code)
        cand = find_by_code(state, rt, code)
        if cand and cand.get("street"):
            idf.code_offer = True
            flat = f", butas {cand['apartment']}" if cand.get("apartment") else ""
            return Step(
                "code_offer",
                vars={"code": code, "address": f"{cand['street']} {cand.get('house')}{flat}"},
                goal="Say the account code heard and offer its address (yes / no).",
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
        waits = _has_marker(text, vocab("account_code_wait"))
        no_code = _says_no_code(text) and not waits
        if no_code:
            # No code to give: the phase does not ask for it again.
            idf.asks["ask_code"] = max(
                idf.asks.get("ask_code", 0), limits.get("ident_code_asks_max")
            )
        place = _address_in_turn(state) or _has_marker(text, vocab("served_city_stems"))
        if waits and not place:
            # „Neturiu dabar, palaukit": the caller is looking for it — asked again.
            return _code_ask(asked)
        if no_code and not place:
            if idf.address_spent:
                return "nothing_found"  # the address was asked again and is not found either
            if _address_heard(state):
                return None  # no code, but an address is being built: its next part is asked
            return "not_client"
        if not place and (_names_code(text) or _says_yes(text)):
            # „Taip, palaukit" or the code talked about without its digits: how it looks.
            return _code_ask(asked)
    elif asked in _PART_STEPS and _names_code(text) and not _address_in_turn(state):
        # „Aš diktuoju abonento kodą" while a part of the address is asked: the code is asked
        # for, not the house again. The caller offers it, so the phase's own code asks stay.
        rt.tracer.emit("identify", action="code_offered", asked=asked)
        return Step(
            "code_go",
            goal="The caller wants to give the account code: ask them to say it.",
        )
    city = unserved_city(text)
    if city:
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
    # Turns with nothing new that answered a question of the phase (the turn it entered on
    # asked nothing yet) — while the address still leads somewhere (a street the registry
    # found, the phone address on offer) that path is kept.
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


def _again_step(state: Any, answer: dict, text: str, progressed: bool) -> Step | str | None:
    """The address parts lead nowhere: the whole address is asked again, once. The same
    address again („tas pats", or nothing new in the registry) is said back and the account
    code is asked; when the code is not there either, "nothing_found" ends the call."""
    idf = state.identify
    asked = (idf.asked or {}).get("step")
    kind = answer["kind"]
    if asked == "address_again":
        # Compared with what was held when the question was asked: a street said again is
        # read as heard, so the turn's own progress would call the same street new.
        held = (idf.asked or {}).get("held")
        missing = ((idf.resolution or {}).get("house") or {}).get("status") == "not_found"
        if _another_address(held, _snapshot(state), missing) if held else progressed:
            return None  # another address: the registry's answer leads on
        if kind in ("question", "refusal"):
            return _again_ask()
        if _says_same(text) or kind == "value" or answer.get("value"):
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


def _says_same(text: str) -> bool:
    """„Tas pats", „jau sakiau" said as words — never „ne tas pats" nor inside other words."""
    from ...evidence import _fold

    tokens = [t.strip(".,!?…—-") for t in _fold(text).split()]
    for marker in vocab("ident_same_address"):
        words = _fold(marker).split()
        for i in range(len(tokens) - len(words) + 1):
            if tokens[i : i + len(words)] == words and (i == 0 or tokens[i - 1] not in _NOT):
                return True
    return False


_NOT = ("ne", "nebe")


def _again_ask() -> Step:
    return Step(
        "address_again",
        goal="The address parts led nowhere: ask the whole address once more, from the start.",
    )


def _code_or_end(state: Any, same: bool = False) -> Step | str:
    """The account code after the address — or the end, when it was asked enough."""
    if state.identify.asks.get("ask_code", 0) >= limits.get("ident_code_asks_max"):
        return "nothing_found"
    return Step(
        "ask_code",
        vars={"lead": "same", "spent": True} if same else {"spent": True},
        goal=(
            "The same address again, not found: say so and ask the account code."
            if same
            else "The address does not lead anywhere: ask the account code."
        ),
    )


def _code_ask(asked: str | None = None) -> Step:
    """The code asked again — the caller's own offer to give it is answered in its words."""
    if asked == "code_go":
        return Step(
            "code_go", goal="The caller wants to give the account code: ask them to say it."
        )
    return Step("ask_code", goal="The address does not lead anywhere: ask the account code.")


def _names_code(text: str) -> bool:
    """The caller speaks of the code („abonento kodas", „AB 10104"), not of „kodėl"."""
    from ...evidence import _fold
    from .identification import has_code_prefix

    low = _fold(text)
    if has_code_prefix(text):  # the code's own format: „AB" and digits
        return True
    stems = tuple(_fold(w) for w in vocab("account_code_words"))
    not_code = tuple(_fold(w) for w in vocab("account_code_not_words"))
    words = [w.strip(".,!?…") for w in low.split()]
    return any(w.startswith(stems) and not w.startswith(not_code) for w in words)


def _says_no_code(text: str) -> bool:
    """„Neturiu kodo", „ne": no code to give („neprisimenu" is not a no)."""
    low = text.lower()
    words = [w.strip(".,!?…") for w in low.split()]
    return any(m in low for m in vocab("no_account_code")) or any(
        w in words for w in vocab("no_account_code_words")
    )


def _has_marker(text: str, markers: tuple[str, ...]) -> bool:
    """One of the markers in the caller's words, accents ignored."""
    from ...evidence import _fold

    low = _fold(text)
    return any(_fold(m) in low for m in markers)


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


# --- the registry -------------------------------------------------------------------------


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
    if ask_caller() and not state.identity.caller_name:
        state.identity.result_pending = True
    state.identify.active = False
    state.identify.asked = {}
    state.turn.head_owner = "identify"
    rt.tracer.emit("identify", action="committed", customer_id=state.identity.customer_id)
    return True


# --- progress -----------------------------------------------------------------------------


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


# --- the house the registry does not have -------------------------------------------------


def _house_step(state: Any, step: Step, text: str) -> Step | str:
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
        said == house or (asked in ("house_again", "ask_house") and _says_said_before(text))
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


def _says_said_before(text: str) -> bool:
    """„Jau sakiau", „3 kartą jau sakau", „nebesakysiu": the caller already gave it."""
    return _says_same(text) or _has_marker(text, vocab("ident_said_before"))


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


# --- asking -------------------------------------------------------------------------------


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
    if no_house:
        words = phrase("identification.phase.house_none", ask=words, **no_house)
    if answer["kind"] == "refusal":
        words = phrase("identification.phase.why_address", ask=words)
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
    idf.asked = {
        "step": step.kind,
        "part": step.part,
        "choices": step.choices,
        "value": step.value,
        "parts": step.choices if step.kind == "note_confirm" else [],
        # The third street ask is the spelling one: „Ž kaip Žemaitija" is read as letters.
        "spell": step.kind == "ask_street" and _variant(step, n) == 2,
        "held": list(_snapshot(state)) if step.kind == "address_again" else None,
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
        return phrase("identification.phase.offer_2", address=step.vars["address"])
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


# --- giving up ----------------------------------------------------------------------------


def give_up(state: Any, rt: Any, why: str) -> TurnPlan:
    """The paths are spent (or the caller leaves): say what happens next and end. With
    something to call back about and a number to call, the contact record asks for a
    callback (variant A, D-23) — the record, not a ticket (D-14)."""
    from ...execute.ticket import caller_id

    s = state
    heard = _address_heard(state) and why not in ("refused", "not_client")
    if why == "not_client":
        # No code and no address we serve: only our subscribers are helped (U8).
        key = "identification.not_client_goodbye"
    elif why == "nothing_found" and caller_id(state):
        # The address and the code were both tried: say what was not found, call back (D-23 A).
        s.closing.unidentified_reason = "callback_requested"
        s.identify.gave_up = True
        key = "identification.phase.give_up_nothing_found"
    elif why == "nothing_found":
        key = "identification.phase.give_up_nothing_found_no_number"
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
        say=Say(kind="phrase", key=key, stage="intake"),
    )
