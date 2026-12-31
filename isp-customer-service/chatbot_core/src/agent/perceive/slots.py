"""Address slots from the caller's words — the deterministic NLU reading proposed
into the slots, re-validated against the registry every turn."""

from __future__ import annotations

import logging
from typing import Any

from ..contract.locale import vocab
from ..dialog_utils import last_agent_question

logger = logging.getLogger(__name__)


def _registry_streets_fold(state, rt) -> list[str]:
    """Folded registry street names (without the „g." suffix) — for the other-address
    signal."""
    try:
        from ..evidence import _fold

        names = rt.tools.address_registry().street_names
        return [_fold(str(n).replace(" g.", "")) for n in names]
    except Exception:  # pragma: no cover - best-effort
        return []


def short_address_part(state: Any, text: str | None) -> bool:
    """While the account code is awaited, a short number („5", „penki", „butas 25") is
    the missing house or flat, not the code: the code has five digits and the street is
    already known."""
    import re

    from ..contract.locale import lang

    if not state.identity.profile.street.value:
        return False
    digits = re.findall(r"\d+", lang().normalize_numbers(text or ""))
    return bool(digits) and all(len(d) <= 3 for d in digits)


def remember_utterance(state: Any, text: str | None) -> None:
    """Keep the caller's sentence verbatim, and the place of one that says nobody came
    („niekas neatėjo") for a repeat call's note (`open_ticket.note_kind`).

    Once per caller turn (perceive): the rules count the caller's turns by this buffer
    (`requests._answer_due`), and the decide rules that read an address again
    (`prefill_slots_from_text`) must not add the sentence twice. It also keeps every turn when
    VAD/STT splits an utterance into fragments (the speaker's context card)."""
    from ..contract.locale import vocab

    if not text or not text.strip():
        return
    state.intake.heard_utterances.append(text.strip())
    if any(m in text.lower() for m in vocab("repeat_nobody_came")):
        index = len(state.intake.heard_utterances) - 1
        state.intake.nobody_came_at = [*state.intake.nobody_came_at, index]


def prefill_slots_from_text(state: Any, rt: Any, text: str) -> None:
    """Deterministic NLU Track A: extract the address from the caller's turn and
    propose it into the slots BEFORE the LLM runs (docs/archive/chatbot_core/pokalbio_variklis.md §4).

    The reading is the high-confidence floor — registry-validated street +
    normalized numbers — so the slots get a reliable source independent of the
    LLM. Proposed as HEARD; resolve_address upgrades a confirmed hit to
    RESOLVED. Best-effort: any failure (DB, import) silently no-ops the turn.
    """
    s = state
    # Problem classification (R1) — a READING: what this utterance sounds like. What
    # the call's problem IS (the primary never flips; later mentions become secondary)
    # is a policy, decided in decide/rules/intake.py (wave 1c).
    try:
        from .detectors import names_a_fault
        from .nlu import classify_problem, extract_symptoms

        state.turn.problem_reading = classify_problem(text)
        state.turn.fault_named = names_a_fault(text)
        # №4 (reference dialogue 2026-09-03): the answer to the holder clarification
        # tells WHO is calling („žmonos vardu sudaryta" → family) — read here, committed
        # by decide (which also closes the clarification).
        if state.identity.holder_clarify_open and state.identity.holder_clarify_asked and text:
            from .caller import detect_caller_relation

            state.turn.caller_relation_reading = detect_caller_relation(text, holder_asked=True)
        else:
            from .caller import contract_is_mine, stated_relation

            mine = contract_is_mine(text)
            state.turn.stated_relation_reading = "" if mine else stated_relation(text)
        # Revisable: a clearer later mention overrides an earlier reading.
        s.intake.symptoms.update(extract_symptoms(text))
    except Exception:  # pragma: no cover - best-effort
        pass

    # Phase gate (Andrius 2026-08-13): once the caller IS identified, numbers
    # and street-like words are CONTENT ("nei 1 lemputė nedega"), never an
    # address — stop extracting entirely; an address CORRECTION reopens
    # identification through its own path (_reopen_identification) instead.
    if s.identity.customer_id:
        return

    # A spelling turn carries LETTERS ("K kaip Kaunas"), not an address — the fuzzy
    # reader would turn the anchor words into a city/street. Nothing sets `spell_mode`
    # today, so the phase's spelling answer is read here too (ROADMAP E5a).
    if state.identity.spell_mode:
        return
    # NLU wave D1 (live 2026-09-10: STT invented "Žeimių g.", the slot locked
    # at conf 1.0 and the ladder pushed Ginkūnai for THREE turns over "aš
    # apie Žeimių gatvę nieko NESAKIAU"): a denial naming the heard street
    # DROPS it — and counts as a real miss on the road to the spelling round.
    denied_street = None
    _low_d = (text or "").lower()
    if s.identity.profile.street.value and any(m in _low_d for m in vocab("street_denial")):
        from ..evidence import _fold as _fd

        _st = _fd(str(s.identity.profile.street.value).replace(" g.", ""))[:5]
        if _st and _st in _fd(text or ""):
            from ..slots import Slot as _Slot

            denied_street = _fd(str(s.identity.profile.street.value))
            s.identity.profile.street = _Slot()
            s.identity.profile.house = _Slot()
            state.turn.address_lookup_note = None
            rt.tracer.emit(
                "decision",
                intent="street_denied",
                action="slot_dropped",
            )
            # NO return: the sentence may also carry a CORRECTION ("nesakiau Žeimių,
            # sakiau TILŽĖS gatvė 60") — reading continues, we just no longer
            # offer the denied street (see propose below).
    # Address-evidence gate: only scan the turn for an address when it plausibly
    # CONTAINS one — a digit or an address word in the utterance, or the agent just
    # asked for the address. Without this, fuzzy street matching read an ADDRESS out
    # of the anamnesis answer ("po AUDROS" -> "Aušros g.") and the bogus street slot
    # blocked the phone-address offer, derailing identification (observed).
    # Locality suggestion WIRING (live T-5, Andrius: "the agent suggested and
    # the caller confirmed — another region is checked"): the resolver said
    # „Žeimių g. yra Ginkūnuose", the caller confirms (or names the village) —
    # the city slot switches and the next lookup runs THERE, not in Šiauliai.
    sug = state.identity.suggested_city
    if sug and text:
        from ..evidence import _fold as _fold_sug
        from .detectors import DETECTORS as _DET

        mentioned = _fold_sug(str(sug))[:5] in _fold_sug(text)
        if mentioned or _DET["yes_no"](text) == "yes":
            from ..slots import SlotStatus as _SS

            s.identity.profile.city.propose(str(sug), 0.95, _SS.RESOLVED)
            state.identity.suggested_city = None
            rt.tracer.emit("decision", intent="city_suggestion", action="accepted", value=str(sug))

    from ..contract.locale import lang

    low = lang().normalize_numbers(text or "").lower()
    has_addr_evidence = any(ch.isdigit() for ch in low) or any(
        w in low for w in vocab("address_words")
    )
    if not has_addr_evidence:
        q = (last_agent_question(state) or "").lower()
        asked_address = any(w in q for w in vocab("address_question_words"))
        if not asked_address:
            return  # no address in sight — do not fuzzy-match one into the slots
    try:
        from ..slots import SlotStatus
        from .nlu import extract_address

        registry = rt.tools.address_registry()
        streets, localities = registry.streets, registry.localities
        reading = extract_address(text, streets, localities)
    except Exception:  # pragma: no cover - best-effort, never break a turn
        logger.debug("NLU prefill failed", exc_info=True)
        return

    p = s.identity.profile
    conf = reading.street_confidence or 0.6
    # NLU wave block 3 (live 2026-09-07: resolve kept going out with the
    # stale 6/60 while the caller dictated the full correct address): a FULL
    # dictation — street AND house heard in THIS turn — is the caller's
    # authoritative statement and overrides earlier fragment readings.
    if reading.street and reading.house:
        conf = max(conf, 0.99)
    # D1: the street the caller just DENIED never comes back from its own
    # denial sentence ("apie Žeimių gatvę nesakiau" fuzzy-matches Žeimių) —
    # re-read the turn against the registry WITHOUT it, so a correction in
    # the same sentence ("…sakiau TILŽĖS gatvė 60") still lands.
    _denied = denied_street
    if _denied and reading.street:
        from ..evidence import _fold as _fd2

        if _fd2(reading.street) == _denied:
            streets2 = [st for st in streets if _fd2(st) != _denied]
            reading = extract_address(text, streets2, localities)
            conf = reading.street_confidence or 0.6
            if reading.street and reading.house:
                conf = max(conf, 0.99)
    # The registry asked for the flat and the caller says only a number („5", „trys"): that
    # number is the flat — it used to land in the house and replace it.
    if (
        state.identity.apartment_needed
        and p.house.value
        and not p.apartment.value
        and reading.house
        and not (reading.street or reading.apartment or reading.anchored)
    ):
        reading.apartment, reading.house, reading.alternatives = reading.house, None, []
    state.turn.address_reading = {
        "city": reading.city,
        "street": reading.street,
        "house": reading.house,
        "apartment": reading.apartment,
        "anchored": reading.anchored,
    }
    if reading.house or reading.apartment:
        state.identity.address_readings = list(reading.alternatives)
    if reading.city:
        p.city.propose(reading.city, conf, SlotStatus.HEARD)
    if reading.street:
        p.street.propose(reading.street, conf, SlotStatus.HEARD)
    # A bare number with NO street context is not an address (Andrius
    # 2026-08-13: STT wrote "Viena neveikia" as "1 neveikia" -> house=1 -> the
    # LLM fuzzy-matched a street the caller never said). House/apartment land
    # only when a street is known — said now or already in the slots.
    if reading.house and (reading.street or p.street.value):
        p.house.propose(reading.house, conf, SlotStatus.HEARD)
    if reading.apartment and (reading.street or p.street.value):
        p.apartment.propose(reading.apartment, conf, SlotStatus.HEARD)
    # The caller names a DIFFERENT street than the held outage's — it is not theirs.
    if (
        reading.street
        and s.identity.held_outage
        and reading.street != s.identity.held_outage.get("street")
    ):
        s.identity.held_outage = None

    rt.tracer.emit(
        "nlu",
        problem=s.intake.problem_type,
        city=reading.city,
        street=reading.street,
        house=reading.house,
        apartment=reading.apartment,
        confidence=round(reading.street_confidence, 2),
    )

    # DB-ground everything heard so far (any order, across fragments).
    revalidate_accumulated_address(state, rt)


def _slot_args(p: Any) -> dict[str, str]:
    args: dict[str, str] = {"street": str(p.street.value)}
    if p.city.value:
        args["city"] = str(p.city.value)
    if p.house.value:
        args["house_number"] = str(p.house.value)
    if p.apartment.value:
        args["apartment_number"] = str(p.apartment.value)
    return args


def _split_house(state: Any, res: dict) -> list[tuple[str, str]]:
    """„25, 45" heard as house 2545: the ways to cut one long number into a house and a flat, when
    the street has no such house and no flat was said. No part starts with a zero, a number said
    twice („40 40") is one number, and the account code's digits are never an address."""
    p = state.identity.profile
    house = str(p.house.value or "")
    status = (res.get("resolution") or {}).get("house") or {}
    if (
        p.apartment.value
        or not (house.isdigit() and 3 <= len(house) <= 5)
        or status.get("status") != "not_found"
        or status.get("found_elsewhere")
        or (state.identify.asked or {}).get("step") in ("ask_code", "code_go")
    ):
        return []
    cuts = [(house[:i], house[i:]) for i in range(1, len(house))]
    return [(h, a) for h, a in cuts if "0" not in (h[0], a[0]) and h != a]


def _note_refused_reading(state: Any) -> None:
    """Another reading said back that the slots no longer hold was not taken: a no, or another
    address said instead. It is remembered so it is not offered again."""
    other = state.identify.other_reading
    if not other.get("read_back"):
        return
    p = state.identity.profile
    pair = [other.get("house", ""), other.get("apartment", "")]
    if [str(p.house.value or ""), str(p.apartment.value or "")] == pair:
        return
    if pair not in state.identify.refused_readings:
        state.identify.refused_readings = [*state.identify.refused_readings, pair]
    state.identify.other_reading = {}


def lookup_heard_address(state: Any, rt: Any, reason: str) -> tuple[dict[str, str], dict]:
    """The registry's answer for the address heard so far, read-only.

    When the slots are not an address, the other readings of the caller's digits are tried
    („5 5" heard as house 55 — house 5 flat 5 exists). Exactly one that names a contract
    replaces the house and flat in the slots and in this turn's reading, so what is confirmed is
    what was found; the read-back then names the house and the flat (`identify.other_reading`).
    Several that name a contract: none is picked — guessing between them is not confirming."""
    from ..slots import Slot, SlotStatus

    p = state.identity.profile
    args = _slot_args(p)
    res = rt.tools.run(state, rt, "resolve_address", args, reason=reason, apply=False).data
    if res.get("success") or not p.house.value:
        return args, res
    _note_refused_reading(state)
    refused = state.identify.refused_readings
    matches: list[tuple[str, str | None, dict, dict]] = []
    for house, flat in [*state.identity.address_readings, *_split_house(state, res)]:
        if [house, flat or ""] in refused:
            continue
        alt = {k: v for k, v in args.items() if k not in ("house_number", "apartment_number")}
        alt["house_number"] = house
        if flat:
            alt["apartment_number"] = flat
        found = rt.tools.run(state, rt, "resolve_address", alt, reason="other_reading", apply=False)
        if found.data.get("success"):
            matches.append((house, flat, alt, found.data))
    if len(matches) > 1:
        rt.tracer.emit(
            "decision", intent="address_reading", action="ambiguous", readings=len(matches)
        )
        return args, res
    if not matches:
        return args, res
    house, flat, alt, data = matches[0]
    p.house, p.apartment = Slot(), Slot()
    p.house.propose(house, 0.9, SlotStatus.HEARD)
    if flat:
        p.apartment.propose(flat, 0.9, SlotStatus.HEARD)
    state.identity.address_readings = []
    said = state.turn.address_reading
    if said and said.get("house"):
        # The phase applies what was said this turn: it must say the reading that was found.
        said["house"], said["apartment"] = house, flat
    state.identify.other_reading = {"house": house, "apartment": flat or ""}
    rt.tracer.emit(
        "decision", intent="address_reading", action="other", house=house, apartment=flat
    )
    return alt, data


def revalidate_accumulated_address(state: Any, rt: Any) -> None:
    """Check the ACCUMULATED address slots against the DB every turn and stash
    the DB's verdict for the facts block.

    The tools can always validate what is real — which streets exist, in which
    village, which house numbers are on a street — so we lean on that instead
    of the last (often garbled) fragment. resolve_address is called with ALL
    slots gathered so far, in any order; its `hint` already says the exact next
    step ("Radau sutartį adresu … — patvirtink", "Paklausk namo numerio",
    "Dainų ar Dailės?", "Namo 6 … nerandu"). Read-only: the id is committed only
    when the agent confirms with the caller (anchor rule), never here.
    """
    state.turn.db_address_note = None
    s = state
    if s.identity.customer_id or not s.identity.profile.street.value:
        return
    try:
        args, res = lookup_heard_address(state, rt, "revalidate_address")
    except Exception:  # pragma: no cover - best-effort, never break a turn
        return
    flat = (res.get("resolution") or {}).get("apartment") or {}
    state.identity.apartment_needed = flat.get("status") == "required"
    if res.get("success"):
        # Found: the engine asks the caller to confirm it in its own words (the turn head).
        state.turn.address_found = True
        return
    hint = res.get("hint")
    if hint:
        state.turn.db_address_note = (
            f"- DB CHECK (everything heard so far → {args}): {hint} "
            "Ask ONLY for that one part, in one short question — do not confirm the rest "
            "of the address. Do NOT read out a list of street names for the caller to "
            "pick from — if the street is unclear, ask them to repeat it."
        )
