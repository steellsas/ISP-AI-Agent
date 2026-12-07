"""Identification helpers around the identify phase (D-23): the identity reopen after an
address change, the problem gate (intake, before the phase takes the call), the account
code and spelling readers, the unserved city and the commit from the slots. The caller's
words reach the slots through agent/perceive."""

from __future__ import annotations

import logging
import re
from typing import Any

from ...closing import close_call
from ...contract import limits
from ...contract.locale import vocab
from ...trace import trace_note

logger = logging.getLogger(__name__)


def reopen_identification(state: Any, rt: Any, user_input: str) -> None:
    """The caller corrected the address AFTER identification — drop the identity and
    every per-account conclusion; keep only the conversation. The router sends the
    next turn back to address_validation (customer_id is None again)."""
    s = state
    trace_note(
        rt.tracer,
        state,
        "reopen_identity",
        f"caller says a DIFFERENT address; dropping {s.identity.customer_id}",
        level="warn",
    )
    s.identity.customer_id = None
    s.identity.customer_name = None
    s.identity.customer_address = None
    s.identity.service_profile = None
    s.identity.open_tickets = []
    s.identity.address_confirmed = False
    s.diagnosis.verdicts.clear()
    s.diagnosis.hypothesis = None
    s.diagnosis.failed_hypotheses.clear()
    s.diagnosis.rejected_hypotheses.clear()
    s.diagnosis.pivoted_from = None
    s.diagnosis.outage_reported = False
    # Ledger + its machinery (review 2026-08-07): the EVIDENCE belongs to the
    # dropped account — stale telemetry facts (the old verdict!) must never
    # survive an address correction. The ticket dialogue, ask counters and
    # deviation streak reset with it; the thinker gets a clean slate too.
    s.diagnosis.evidence.clear()
    s.diagnosis.conflicts_settled.clear()
    # A-2R (live 2026-09-07): the background telemetry read belongs to the
    # DROPPED account — after reopen it kept flooding the cleared diagnosis/
    # hypothesis back in and the narrator drove the old analysis question.
    # Thrown away with everything else.
    state.turn.bg_diagnosis = None
    # B-wave registry: the whole dialogue restarts — no question survives.
    state.dialog.active_question = None
    # A-2R follow-up (Andrius 2026-09-07): on an address change EVERYTHING
    # restarts — only the caller's name and the problem survive (plus the
    # caller's own story: it describes the REAL place). The old phone
    # candidate is not offered again (the ladder would re-offer the dropped
    # address), and the identification counters and the account-code mode
    # return to a clean slate.
    s.identity.phone_candidate = None
    s.identity.held_outage = None  # it belonged to the dropped candidate
    state.identity.address_resolve_failures = 0
    state.identity.suggested_city = None
    state.diagnosis.evidence_ask_counts.clear()
    state.diagnosis.pending_evidence_key = None
    state.diagnosis.contradiction = None
    state.turn.side_topic_active = False
    state.dialog.side_topic_streak = 0
    state.ticket.stage = None
    state.ticket.context = None
    state.resolution.bridge_offered = False
    state.resolution.drive_disabled = False
    state.resolution.drive_repeats = 0
    state.diagnosis.findings_announced = False
    state.diagnosis.pending_announcement = ""
    state.resolution.escalate_clarify_asked = False
    state.resolution.escalate_clarify_due = False
    state.ticket.resume_fix_note = False
    state.diagnosis.facts_recap_state = ""
    state.diagnosis.refute_confirmed = False
    state.turn.done_report_key = None
    state.resolution.bridge_plug_reported = False
    state.resolution.bridge_fail_stage = 0
    state.ticket.bridge_fail_note = None
    state.diagnosis.revived_evidence_keys = []
    from ...slots import ClientProfileState

    s.identity.profile = ClientProfileState()
    state.turn.db_address_note = None
    state.diagnosis.news_delivered = False  # a new address may carry different news
    state.identity.result_pending = False
    state.dialog.end_confirm_pending = False
    state.dialog.end_ticket_offer = False
    state.dialog.resume_hold_due = False
    state.resolution.bridge_bound = False  # a different account starts clean
    # Re-extract address parts from THIS utterance (the correction often carries
    # the new address: "ne, skambinu dėl Dainų 5").
    from ...perceive.slots import prefill_slots_from_text

    prefill_slots_from_text(state, rt, user_input)
    state.turn.reopen_note = True
    # D-23: the identify phase starts over for the new address (it was said now, in the
    # phase — no note to confirm, no counts carried over).
    from ...graph_v2.state import IdentifyState

    state.identify = IdentifyState(active=True)


# The problem gate's prompts in order: ask, say why, say what happens without an answer.
_GATE_ASKS = (
    "identification.ask_problem",
    "identification.ask_problem_why",
    "identification.ask_problem_last",
)


def _problem_gate_reply(state: Any, rt: Any, s: Any, user_input: str) -> str | None:
    """Problem GATE with the classification cascade (DIALOGO_ETALONAS,
    2026-09-02). No identification until an in-scope problem is reached:

      1. a pending explicit-confirm guess: „taip" commits (problem_type set,
         caller falls through to the intake ladder THIS turn);
      2. an L1-recognized boundary type (not_ours/chat) gets its
         file-declared boundary reply — competence stated, no identification;
      3. L2: the LLM reads the CONTEXT against the catalog — solve with
         high confidence commits (implicit confirmation), medium asks the
         type's confirm question, a boundary type answers its reply;
      4. otherwise the old ladder: scripted ask x2, narrator directive, and
         only after ~5 fruitless exchanges the polite close. Reaching a
         problem at ANY rung reopens the flow — the counter never kills a
         conversation that is moving forward."""
    import os as _os

    from ...contract.locale import phrase
    from ...intents import (
        is_known_problem,
        problem_boundary_reply,
        problem_confirm_question,
        problem_policy,
    )
    from ...perceive.detectors import DETECTORS, is_real_question

    # 1) the caller answers last turn's "Ar gerai suprantu — …?"
    pg = state.intake.problem_guess
    if pg is not None:
        state.intake.problem_guess = None
        if DETECTORS["yes_no"](user_input) == "yes":
            s.intake.problem_type = pg
            rt.tracer.emit("decision", intent="problem_gate", action="guess_confirmed", value=pg)
            return None  # committed — the intake ladder continues this turn
        # a "ne"/correction falls through; a NAMED problem was already read
        # by the ingest (then this gate is not even entered)
    # 2) boundary type recognized by the trigger layer this turn
    bp = state.intake.boundary_problem
    if bp is not None:
        state.intake.boundary_problem = None
        state.intake.ask_problem_count = state.intake.ask_problem_count + 1
        if not s.identity.customer_id:
            s.closing.unidentified_reason = "not_a_customer"  # the contact record (D-14)
        rt.tracer.emit("decision", intent="problem_gate", action="boundary", value=bp)
        return problem_boundary_reply(bp) or phrase("identification.ask_problem")
    p_asks = state.intake.ask_problem_count
    state.intake.ask_problem_count = p_asks + 1
    asking = "?" in user_input or is_real_question(user_input)
    # N limit (Andrius 2026-09-03): not a customer / unclear situation — after
    # GATE_MAX_TURNS fruitless exchanges a polite close WITHOUT a ticket
    # (a ticket without customer_id is mechanically impossible). Configurable knob.
    gate_max = limits.get("problem_gate_max_turns")
    if p_asks + 1 >= gate_max:
        # The goodbye states the reason and IS the end (U1/U8): no further turn is waited for.
        close_call(state, rt, "declined", complete=True)
        if not s.identity.customer_id:
            s.closing.unidentified_reason = "not_a_customer"  # no problem of ours was named
        rt.tracer.emit("decision", intent="problem_gate", action="close")
        return phrase("identification.no_problem_goodbye")
    # 3) L2 — context classification against the file catalog. The LLM reads
    # the ACCUMULATED tail, not just this turn (2026-09-02, Andrius: "as the
    # information adds up, understanding comes" — VAD/STT splits a story into
    # fragments, but the meaning lives across them: „Oras kažkoks netoks." +
    # „gal dėl to neturiu interneto?" is ONE thought).
    if _os.getenv("CLASSIFIER", "on").lower() != "off":
        from ...perceive.nlu import classify_problem_llm

        tail = [
            u
            for u in getattr(s.intake, "heard_utterances", [])[
                -limits.get("problem_classifier_heard_tail") :
            ]
            if u
        ]
        ctx = " ".join(tail)[-400:] or (user_input or "")
        # Wave 2a: the problem label rides on THIS turn's one reading (it was taken
        # with the whole catalog in view); a turn read without it asks separately.
        read = state.turn.perception or {}
        guess = read.get("problem") if read.get("utterance") == user_input else None
        if guess and guess.get("label"):
            label, conf = str(guess["label"]), float(guess.get("confidence") or 0.0)
        else:
            label, conf = classify_problem_llm(ctx, model=rt.config.model)
        if label and not is_known_problem(label):
            # Not a type the catalog knows: never taken as the problem, the ladder asks again.
            rt.tracer.emit(
                "decision", intent="problem_gate", action="llm_label_unknown", value=label
            )
            label = None
        if label:
            pol = problem_policy(label)
            rt.tracer.emit(
                "decision",
                intent="problem_gate",
                action="llm_guess",
                value=label,
                reason=f"{pol}:{conf:.2f}",
            )
            if pol in ("solve", "register"):
                if conf >= limits.get("problem_llm_commit_confidence"):
                    s.intake.problem_type = label  # implicit confirmation — the
                    return None  # narrator acknowledges it naturally
                if conf >= limits.get("problem_llm_confirm_confidence"):
                    state.intake.problem_guess = label
                    q = problem_confirm_question(label)
                    if q:
                        return q
            elif conf >= limits.get(
                "problem_llm_confirm_confidence"
            ):  # not_ours / chat from context
                return problem_boundary_reply(label) or phrase("identification.ask_problem")
    # 4) the pre-cascade ladder — three prompts, each explaining more (U8, Andrius 2026-10-09)
    if p_asks < limits.get("problem_gate_scripted_asks") and not asking:
        return phrase(_GATE_ASKS[min(p_asks, len(_GATE_ASKS) - 1)])
    if _os.getenv("NARRATOR_QUESTIONS", "on").lower() == "on":
        state.turn.directives.ident = {
            "kind": "problem_gate",
            "adresas": None,
            "fallback": phrase("identification.ask_problem"),
        }
        return None  # the narrator words it (isolated directive turn)
    if asking:
        return None  # scripted mode: a question goes to the LLM
    return phrase("identification.ask_problem")


def _looks_like_address(text: str | None) -> bool:
    """A reply that itself NAMES an address (street word or a digit) — counts
    as a yes to 'ar tikrai kitas adresas?'."""
    low = (text or "").lower()
    return any(ch.isdigit() for ch in low) or any(w in low for w in vocab("address_named_words"))


def has_code_prefix(text: str | None) -> bool:
    """The code said with its letters („AB 10104", „A, B, 1, 0…"): a code whatever was asked."""
    return _read_account_code(text)[1]


_CODE_TOKEN_RE = re.compile(r"\d+|[^\W\d_]+")


def _read_account_code(text: str | None) -> tuple[str | None, bool]:
    """(code, said with its letters). The words as written first, then with number words
    read as digits („vienas nulis…")."""
    from ...contract.locale import lang

    raw = text or ""
    found = _code_in_text(raw.lower())
    if found[0]:
        return found
    return _code_in_text(lang().normalize_numbers(raw).lower())


def _code_in_text(low: str) -> tuple[str | None, bool]:
    """After its letters the digits may be split by anything but a word. Bare digits are one
    group only when said apart by spaces („10 104") or one by one („1, 0, 1, 0, 4"): „25-45"
    and „25, 45" are a house and a flat."""
    found = list(_CODE_TOKEN_RE.finditer(low))
    tokens = [m.group() for m in found]
    letter_a, letter_b = vocab("account_code_letter_a"), vocab("account_code_letter_b")

    def digits_from(start: int) -> str:
        run = ""
        for tok in tokens[start:]:
            if not tok.isdigit():
                break
            run += tok
        return run

    for i, tok in enumerate(tokens):
        if tok == "ab":
            start = i + 1
        elif tok in letter_a and i + 1 < len(tokens) and tokens[i + 1] in letter_b:
            start = i + 2
        else:
            continue
        run = digits_from(start)
        if 4 <= len(run) <= 6:
            return f"AB-{run}", True
    nums = [i for i, tok in enumerate(tokens) if tok.isdigit()]
    if not nums or nums != list(range(nums[0], nums[0] + len(nums))):
        return None, False
    spaced = all(not low[found[i].end() : found[i + 1].start()].strip() for i in nums[:-1])
    one_by_one = all(len(tokens[i]) == 1 for i in nums)
    run = "".join(tokens[i] for i in nums)
    if (spaced or one_by_one) and 4 <= len(run) <= 6:
        return f"AB-{run}", False
    return None, False


def _speak_code(code: str) -> str:
    """TTS-friendly form of the code for confirmation: "AB-10104" -> "A B 1 0 1 0 4"."""
    digits = "".join(ch for ch in code if ch.isdigit())
    return "A B " + " ".join(digits)


def _spell_prefix(text: str | None) -> str:
    """First letters from an anchor-word spelling. Two spoken forms exist:
    "K kaip Kaunas" (the letter BEFORE "kaip") and the caller's spontaneous
    "taip kaip tėtis, ir kaip Ignas" (the anchor AFTER "kaip" — live
    2026-09-10). Per pair: a single-letter token before "kaip" wins; else the
    first letter of the word after it. Without any "kaip", every word's
    first letter counts ("Kaunas Upė" -> "ku")."""
    toks = [t.strip(".,!?-").lower() for t in (text or "").split() if t.strip(".,!?-")]
    if not toks:
        return ""
    letters: list[str] = []
    anchor = vocab("spell_anchor")[0]
    if anchor in toks:
        for i, t in enumerate(toks):
            if t != anchor:
                continue
            before = toks[i - 1] if i > 0 else ""
            after = toks[i + 1] if i + 1 < len(toks) else ""
            if len(before) == 1 and before.isalpha():
                letters.append(before)
            elif after.isalpha():
                letters.append(after[0])
    else:
        letters = [t[0] for t in toks if t.isalpha() and len(t) >= 2]
    return "".join(letters)


def _street_by_prefix_and_garble(
    state: Any, rt: Any, prefix: str, garble: str | None
) -> str | None:
    """The letters as a FUZZY FILTER (Andrius 2026-09-10): the registry is
    narrowed to streets starting with the spelled prefix, and the HEARD
    garble is fuzzy-matched inside that small subset with a LOWERED bar —
    letter + garble together beat either alone. Without a garble, the
    shortest prefix match wins (the caller spelled the name itself)."""
    from ...evidence import _fold
    from ...perceive.nlu import street_match_score

    streets = rt.tools.address_registry().streets
    want = _fold(prefix)
    subset = [st for st in streets if _fold(st).startswith(want)]
    if not subset:
        return None
    if garble:
        best = max(subset, key=lambda st: street_match_score(garble, st))
        if street_match_score(garble, best) >= 0.4:
            return best
    return min(subset, key=len)


def find_by_code(state: Any, rt: Any, code: str) -> dict | None:
    """find_customer(account_code): the customer's primary address becomes the candidate
    offered to the caller (`identity.phone_candidate`); None when the code is not in the DB."""
    try:
        res = rt.tools.run(
            state, rt, "find_customer", {"account_code": code}, reason="account_code", apply=False
        ).data
    except Exception:
        res = {}
    if not res.get("success"):
        rt.tracer.emit("decision", intent="account_code", action="not_found", value=code)
        return None
    addresses = res.get("addresses") or []
    primary = next((a for a in addresses if a.get("is_primary")), addresses[0] if addresses else {})
    state.identity.phone_candidate = {
        "customer_id": res.get("customer_id"),
        "name": res.get("name"),
        "address": primary.get("full_address"),
        "city": primary.get("city"),
        "street": primary.get("street"),
        "house": primary.get("house_number"),
        "apartment": primary.get("apartment_number"),
    }
    rt.tracer.emit("decision", intent="account_code", action="found", value=code)
    return state.identity.phone_candidate


def city_outside_zone(text: str | None) -> bool:
    """A city outside the service area named as a city (Vilnius, Kaunas…), not Šiauliai.
    „Vilniaus gatvė" is a street in Šiauliai: a city word followed by a street marker is a
    street name."""
    import re

    low = (text or "").lower()
    named = any(
        re.search(c + r"\w*", low) and not re.search(c + r"\w*\s+(g\.|g\b|gatv)", low)
        for c in vocab("big_city_stems")
        if c in low
    )
    return named and not any(c in low for c in vocab("served_city_stems"))


def unserved_city(text: str | None) -> str | None:
    """The city outside the service area the caller named („Vilnius"), or None."""
    from ...contract.locale import vocab_map

    if not city_outside_zone(text):
        return None
    low = (text or "").lower()
    return next((name for stem, name in vocab_map("big_city_names").items() if stem in low), None)


def _place_only(state: Any, rt: Any, s: Any, text: str | None) -> dict | None:
    """The turn names only WHERE — a served city, a district, a village of the registry — and
    no street or number: {"locality": registry name or None, "district": bool}. None otherwise."""
    from ...evidence import _fold

    low = _fold(text or "")
    if not low or any(ch.isdigit() for ch in low):
        return None
    reading = state.turn.address_reading or {}
    if reading.get("street") or any(_fold(w) in low for w in vocab("street_kind_words")):
        return None
    district = any(m in low for m in vocab("district_words"))
    try:
        localities = rt.tools.address_registry().localities
    except Exception:  # pragma: no cover - a registry that did not load reads no place
        localities = []
    city = vocab("district_city")[0]
    found = [n for n in localities if _fold(n)[: max(4, len(_fold(n)) - 3)] in low]
    # A village wins over the district's city („Šiaulių rajonas, Ginkūnai").
    locality = next((n for n in found if n != city), found[0] if found else None)
    if locality is None and not district:
        return None
    return {"locality": locality, "district": district}


def engine_resolve_from_slots(state, rt) -> bool:
    """Deterministic identification commit from clearly-heard slots: the ENGINE
    calls resolve_address (+ the silent diagnose) itself — no LLM tool-call
    hesitancy, no confirm-round relapse. True when a customer committed."""
    from ...execute.diagnosis import ensure_diagnosed

    p = state.identity.profile
    args: dict[str, str] = {
        "street": str(p.street.value),
        "house_number": str(p.house.value),
    }
    if p.apartment.value:
        args["apartment_number"] = str(p.apartment.value)
    if p.city.value:
        args["city"] = str(p.city.value)
    try:
        rt.tools.run(state, rt, "resolve_address", args, reason="resolve_from_slots")
    except Exception as e:  # pragma: no cover - best-effort
        trace_note(rt.tracer, state, "engine_resolve", str(e), level="error")
        return False
    if not state.identity.customer_id:
        return False
    release_held_outage(state, rt)
    # B-wave registry: the identification question (address/code) got its
    # answer — a contract committed; the next question (the name) is
    # registered by its own owner.
    from ...decide.question import clear_owner as _q_clear_owner

    _q_clear_owner(state, rt, "ident")
    ensure_diagnosed(state, rt)
    return True


def release_held_outage(state: Any, rt: Any) -> None:
    """The identity just committed: the outage held for the phone candidate is released
    when this IS that customer, and discarded when the caller turned out to be calling
    about another address (D-09)."""
    held = state.identity.held_outage
    if not held:
        return
    if held.get("customer_id") == state.identity.customer_id:
        rt.tracer.emit("held_outage", action="released", street=held.get("street"))
        return
    state.identity.held_outage = None
    rt.tracer.emit("held_outage", action="discarded", street=held.get("street"))


def forget_heard_numbers(state: Any, rt: Any) -> None:
    """The caller said we heard their address wrong. The numbers they said in the same
    breath replace what we had („ne, butas 25" changes only the flat); with none, the
    house and flat are dropped so the next dictation is read fresh (the street usually
    stays right)."""
    from ...slots import Slot, SlotStatus

    p = state.identity.profile
    read = state.turn.address_reading or {}
    house, flat = read.get("house"), read.get("apartment")
    if house or flat:
        if house:
            p.house = Slot()
            p.house.propose(house, 0.9, SlotStatus.HEARD)
            if not flat:
                p.apartment = Slot()
        if flat:
            p.apartment = Slot()
            p.apartment.propose(flat, 0.9, SlotStatus.HEARD)
    else:
        p.house = Slot()
        p.apartment = Slot()
        # The street stays, but as heard only: if it was the wrong part, the caller's new
        # dictation must be able to replace it.
        for name in ("city", "street"):
            value = getattr(p, name).value
            setattr(p, name, Slot())
            getattr(p, name).propose(value, 0.6, SlotStatus.HEARD)
    rt.tracer.emit(
        "decision", intent="address_heard", action="corrected", house=house, apartment=flat
    )
