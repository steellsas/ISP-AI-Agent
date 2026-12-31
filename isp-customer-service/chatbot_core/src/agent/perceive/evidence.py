"""Evidence ingest — the caller's words onto the evidence ledger: the understanding
pass, the keyword readers, the pending-question read, and the importance gates
(conflict, story flip) that park a doubtful fact for a confirm question."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any


def unasked_pending_cleared(state: Any) -> str | None:
    """The evidence key whose question is really OUT.

    A card step can be PLANNED and never spoken — the identification or ticket rule owned the
    turn — and its `pending_evidence_key` then waits for an answer the caller was never asked
    for. Live 2026-09-30: the caller answered „whose contract is it" and the pass mapped that
    onto the lights question nobody had asked, so the lights step counted as done and the
    agent went straight to the power lead.
    """
    key = state.diagnosis.pending_evidence_key
    if not key:
        return None
    case = getattr(state, "case", None)
    if case is not None and case.fault and case.awaiting == key and case.step_said != case.step:
        return None
    return key


@dataclass(frozen=True)
class CaseStep:
    """Kortelės žingsnis, kurio atsakymo laukiam — tiek, kiek jo reikia skaitymui."""

    id: str
    module: str
    detector: str | None


def step_perception_options(state: Any, rt: Any):
    """(options, step) for the merged perception call — the SAME routing-key
    meanings procedure.classify_confirm_and_route / classify_instruct_and_advance
    build for the standalone classifier, computed once at perception time.
    Returns (None, None) when no asked step awaits an answer (or CLASSIFIER=off,
    the deterministic test mode)."""
    if os.getenv("CLASSIFIER", "on").lower() == "off":
        return None, None
    # 7 banga. Gedimo kelią veda v2 Case, o šis skaitymas iki šiol klausė TIK v1
    # `resolution.procedure`, kurio Case nebepildo — tad kiekvienam kortelės žingsniui
    # variantai buvo `None`, ir modelis niekada nežinojo, ko ką tik paklausėme. Vienintelis
    # atsakymo skaitytuvas buvo žodynas, ir būtent iš to gimė 2026-10-01 radiniai: „Neturiu."
    # pasiūlymui nereiškė nieko, o „noriu registruoti gedimą" buvo perskaityta kaip sutikimas.
    case_options = _case_step_options(state)
    if case_options is not None:
        return case_options
    return None, None


def _case_step_options(state: Any) -> tuple[dict[str, str], CaseStep] | None:
    """Variantai TAM kortelės žingsniui, kurio klausimas tikrai nuskambėjo.

    `None` reiškia „ne Case ėjimas" — tada skaitymas elgiasi kaip anksčiau. Reikalavimas, kad
    klausimas būtų nuskambėjęs (`step_said == step`), yra tas pats, kaip ir žodyno skaitytuvams:
    planas gali būti sudarytas ir neištartas (ėjimą paėmė identifikacija ar tiketas), o tada
    kito ėjimo atsakymas yra ne į šį klausimą (6 bangos A radinys).
    """
    from ..contract import cards as catalog
    from ..detectors import glosses as detector_glosses

    case = getattr(state, "case", None)
    if case is None or not case.fault or case.solution is None:
        return None
    card = catalog.card(case.fault)
    if card is None:
        return None
    steps = card.solution[case.solution].steps
    if not (0 <= case.step < len(steps)):
        return None
    call = steps[case.step]
    spec = catalog.module(call.module)
    if spec is None or spec.kind not in ("ask", "instruct", "verify"):
        return None
    if case.step_said != case.step:
        return None
    handle = CaseStep(
        id=f"{case.fault}.{case.step}.{call.module}", module=call.module, detector=spec.detector
    )
    if spec.kind == "instruct":
        return detector_glosses("instruct_done"), handle
    # Kortelės / modulio savos reikšmės yra tiksliausios; be jų — universalios skaitytuvo.
    universal = detector_glosses(spec.detector or "yes_no")
    labels = list(spec.answers) or list(universal)
    options = {label: universal.get(label, label) for label in labels}
    return (options, handle) if options else None


def ingest_client_evidence(state, rt, user_input: str | None) -> None:
    """Ledger v1: read the caller's utterance into the evidence ledger (called
    from the diagnosis node, so BOTH the driven and the walker path see it).
    A contradicting canonical value flags a conflict -> ONE scripted
    clarification; the next answer for that key settles it (extraction, or a
    bare yes/no polarity read; nothing readable -> the pending value wins so
    the call never loops on the clarify)."""
    s = state
    # Persona: a fresh narrator directive per turn (a previous turn's "understood"
    # once leaked into the ticket dialogue's reply).
    state.turn.directives.evidence = None
    state.turn.directives.findings = None
    state.turn.directives.recap = None
    state.turn.directives.ticket = None
    state.turn.directives.ident = None
    if not user_input or not s.identity.customer_id or s.closing.case_closed or state.ticket.stage:
        return
    from ..evidence import extract_client_facts

    # The reading was taken ONCE, by perception.read_turn (wave 2a) — this consumes it.
    # (A caller that ingests without perceiving first gets the reading made here; it is
    # still one reading per turn, because read_turn records it on the turn.)
    if (state.turn.perception or {}).get("utterance") != user_input:
        from .perception import read_turn

        read_turn(state, rt, user_input)
    read = state.turn.perception
    facts: dict[str, str] | None = None
    if read:
        facts = {key: item["value"] for key, item in (read.get("facts") or {}).items()}
    # The deterministic keyword layer ALWAYS runs (2026-08-12): it used to be
    # a fallback only, so when the pass answered with EMPTY facts (the
    # confidence guard wipes low-confidence reads) the extractor never got a
    # chance — "Pabandžiau kitą rozetę, kiti įrenginiai veikia" lost
    # outlet_works and the hypothesis froze (live). Pass facts win on
    # overlap; keywords fill the keys the pass did not provide.
    from .detectors import not_there_yet, standing_words

    kw_facts = extract_client_facts(standing_words(user_input))
    if read:
        # A value the model heard taken back is not mined back from the same words.
        taken = read.get("cancelled") or {}
        kw_facts = {k: v for k, v in kw_facts.items() if taken.get(k) != v}
    kw_disagreements: dict[str, str] = {}
    if facts is None:
        facts = kw_facts
    else:
        for k, v in kw_facts.items():
            if k not in facts:
                facts[k] = v
            elif facts[k] != v:
                # The two readers DISAGREE on the SAME turn (live 2026-08-12:
                # the pass pinned "neveikia" on the OUTLET while keywords
                # read the correct "bandyta" — the silent pass win skipped
                # the recap and the announce). Neither wins silently: both
                # values go through set_fact below and the conflict clarify
                # settles it with the caller.
                kw_disagreements[k] = v
                rt.tracer.emit(
                    "evidence",
                    action="reader_disagreement",
                    key=k,
                    pass_value=facts[k],
                    kw_value=v,
                )
    heard = standing_words(user_input)
    kept = _not_said(state, facts, heard)
    if len(kept) != len(facts):
        rt.tracer.emit("evidence", action="not_said", keys=sorted(set(facts) - set(kept)))
    facts, kw_disagreements = kept, _not_said(state, kw_disagreements, heard)
    from ..decide.asked import case_owns_turn

    if state.turn.taken_back:
        rt.tracer.emit("evidence", action="taken_back", keys=sorted({*facts, *kw_disagreements}))
        return
    if not_there_yet(user_input) is not None and facts.get("reachable") == "no":
        facts = {k: v for k, v in facts.items() if k != "reachable"}  # on the way, not „cannot"
    if state.turn.step_held:
        # Still doing the step (#139, #151): heard, not the answer yet. Not handed to anyone
        # this turn; the step asked again checks it with them.
        from .overheard import overhear

        quotes = {
            k: (item or {}).get("quote") or ""
            for k, item in ((read or {}).get("facts") or {}).items()
        }
        overhear(state, rt, {**facts, **kw_disagreements}, quotes, user_input)
        return
    if not case_owns_turn(state):
        # The caller answered another phase's question (D-31, #121): what they said about the
        # fault is overheard — noted, never a fact the Case acts on until they confirm it.
        from .overheard import overhear

        quotes = {
            k: (item or {}).get("quote") or ""
            for k, item in ((read or {}).get("facts") or {}).items()
        }
        overhear(state, rt, {**facts, **kw_disagreements}, quotes, user_input)
        # Kept for the turn: the question that owns it may hand the answer to the Case.
        state.turn.overheard = {"facts": dict(facts), "disagree": dict(kw_disagreements)}
        return
    _commit_client_facts(state, rt, user_input, facts, kw_disagreements)


def adopt_overheard(state: Any, rt: Any) -> bool:
    """The question that owned this turn handed its answer to the Case (D-31): what was
    overheard is committed the way the Case's own turn would have committed it, then mirrored
    into the Case's facts. True when there was anything to adopt."""
    kept = state.turn.overheard
    state.turn.overheard = None
    if not kept or not state.dialog.last_heard:
        return False
    rt.tracer.emit("evidence", action="adopted", keys=sorted(kept["facts"]))
    _commit_client_facts(state, rt, state.dialog.last_heard, kept["facts"], kept["disagree"])
    from ..ledger import mirror_evidence

    mirror_evidence(state, rt)
    return True


def _commit_client_facts(
    state: Any,
    rt: Any,
    user_input: str,
    facts: dict[str, Any],
    kw_disagreements: dict[str, str],
) -> None:
    """Commit the facts read from the caller's turn to the evidence ledger."""
    from ..evidence import CLIENT, extract_client_facts, polarity, set_fact
    from .detectors import standing_words

    user_input = standing_words(user_input)

    s = state
    # The JUST-ASKED evidence question gives short answers their meaning:
    # "Radau." to "Radote?" (no noun -> the general extractor is blind)
    # became a give-up live 2026-08-10. Context read fills ONLY the pending
    # key, and only when the general pass found nothing for it.
    open_doubt = s.diagnosis.contradiction
    answering = open_doubt is not None and open_doubt.asked
    state.turn.contradiction_answer = answering
    pending = None if answering else unasked_pending_cleared(state)
    # 2026-09-03 (eval S6 flake): the pack's FIRST question can go out from
    # the STEP HINT (the narrator, before the drive's own ask bookkeeping) —
    # then diagnosis.pending_evidence_key is still None and the deterministic answer
    # read was skipped, leaving the fact to the LLM pass's mercy. When no ask
    # is pending, the NEXT MISSING evidence key of the active pack stands in:
    # its conservative `answers` marks still have to hit, so an unrelated
    # utterance commits nothing.
    if pending is None and not answering:
        try:
            from ..evidence import next_missing as _next_missing
            from ..evidence import spec_for as _spec_for0

            _spec0 = _spec_for0(s.case.fault)
            if _spec0:
                _nm = _next_missing(s.diagnosis.evidence, _spec0, True)
                if _nm:
                    pending = _nm[0]
        except Exception:  # pragma: no cover - best-effort
            pending = None
    pending_entry = s.diagnosis.evidence.get(pending) if pending else None
    # DONE-report without a result (live 2026-08-11): "Mhm, patikrinau."
    # says the check happened, not what it FOUND — yet the pass invented
    # power_cable=atjungtas (echoed from the agent's own explanation) and
    # the hypothesis never confirmed. A pass fact for the pending key on
    # such a turn stands only if the utterance itself corroborates it
    # (the key's markers / the keyword extractor); otherwise it is dropped
    # and the drive asks WHAT was found ("clarify, don't invent").
    state.turn.done_report_key = None
    if state.turn.understanding is not None and pending and pending in facts:
        from .detectors import is_bare_done_report

        if is_bare_done_report(user_input) and (
            pending_entry is None or pending_entry.get("value") == "unknown"
        ):
            from ..evidence import read_pending_answer as _rpa
            from ..evidence import spec_for as _spec_for

            _spec = _spec_for(None)
            _item = (_spec.get("client") or {}).get(pending) if _spec else None
            corroborated = (
                _rpa(pending, user_input, _item) == facts[pending]
                or extract_client_facts(user_input).get(pending) == facts[pending]
            )
            if not corroborated:
                rt.tracer.emit(
                    "evidence",
                    action="done_report_value_dropped",
                    key=pending,
                    value=facts[pending],
                )
                del facts[pending]
                state.turn.done_report_key = pending
    # SUPPLEMENT, not just fallback (2026-08-10 round 2): the pass returned
    # type=answer with empty facts for "…sakiau, kad RADAU" and the
    # key was given up on. When the pass failed OR answered without the
    # pending key, the deterministic context read fills that ONE key —
    # conservative marks + the conflict machinery guard against misreads.
    # 2026-09-03 (eval S6 flake): the read no longer requires the pass to have
    # TYPED the turn as "answer" — gpt-oss occasionally mislabels a clean
    # answer ("Visuose įrenginiuose" while fail_scope is pending) and the
    # deterministic vocabulary hit was thrown away with it. The pack's
    # `answers` marks are the conservative floor: a hit on the PENDING key
    # is a hit, whatever the LLM called the sentence.
    # Not when the turn did not make sense (2026-10-14): ASR garbage the perception read as
    # confusion („Gekine matone") is re-asked, not mined for a keyword.
    confused = (state.turn.understanding or {}).get("type") == "confusion"
    if (
        pending
        and pending not in facts
        and not confused
        and (pending_entry is None or pending_entry.get("value") == "unknown")
    ):
        from ..evidence import read_pending_answer, spec_for

        spec = spec_for(None)
        spec_item = (spec.get("client") or {}).get(pending) if spec else None
        value = read_pending_answer(pending, user_input, spec_item)
        if value is not None:
            facts |= _not_said(state, {pending: value}, user_input)
    turn = s.dialog.turn_count
    # W1-2 importance gate — the ANSWER to a standing fact-confirm question
    # ("Tik pasitikslinsiu — supratau, kad rozetė neveikia. Ar teisingai?"): a confirmation
    # commits the parked value; anything else drops it (a correction lands as a normal
    # fact from THIS utterance below).
    from ..decide import hypothesis

    fca = hypothesis.answered(state, rt, "flip") if user_input else None
    if fca:
        g_key, g_value = fca.fact_key, fca.now_value
        if _confirms_flip(user_input, facts.get(g_key), g_value):
            set_fact(s.diagnosis.evidence, g_key, g_value, CLIENT, turn)
            rt.tracer.emit("evidence", action="fact_confirmed", key=g_key, value=g_value)
            facts.pop(g_key, None)
        else:
            if facts.get(g_key) == g_value:
                del facts[g_key]
            rt.tracer.emit("evidence", action="fact_withdrawn", key=g_key, value=g_value)
        weighed = s.diagnosis.conflicts_settled.setdefault(g_key, [])
        if g_value not in weighed:
            weighed.append(g_value)
    # A clarify is out — settle that key first.
    from ..understanding import guard

    conflict = hypothesis.answered(state, rt, "conflict")
    pending_key = conflict.fact_key if conflict else None
    if pending_key:
        value = facts.get(pending_key)
        if value is None and pending_key == "has_computer":
            value = polarity(user_input)
        if value is None:
            value = _settles(state, pending_key, user_input)
        entry = s.diagnosis.evidence.get(pending_key)
        if value is None and hypothesis.stay_open(
            s, conflict, waiting=guard.waits(user_input), asking=_asks(state, user_input)
        ):
            rt.tracer.emit("evidence", action="conflict_kept", key=pending_key)
        elif value is None:
            hypothesis.give_up(s, rt, conflict)
        else:
            if entry is not None and not entry.get("conflict") and entry.get("value") != value:
                entry["conflict"] = True  # their answer decides, whatever stood before
            set_fact(s.diagnosis.evidence, pending_key, value, CLIENT, turn)
            state.turn.settled_fact = pending_key
            hypothesis.weigh(s, pending_key, conflict.before_value, conflict.now_value, value)
            rt.tracer.emit("evidence", action="conflict_resolved", key=pending_key, value=value)
        facts.pop(pending_key, None)
    if pending and pending in facts:
        state.diagnosis.pending_evidence_key = None  # answered — later "taip" maps to nothing old
    # Contradiction corroboration (2026-08-10): an LLM fact that FLIPS an
    # already-established ledger entry needs the keyword extractor to read
    # the same flip from the utterance — otherwise it is dropped and the
    # established fact stands ("Neturi kompiuterio" hallucinated
    # device_present=nerado against a settled "rado" and forced a phantom
    # clarify). New facts (no entry yet) are accepted as before.
    if state.turn.understanding is not None and facts:
        kw = extract_client_facts(user_input)
        for key in list(facts):
            entry = s.diagnosis.evidence.get(key)
            if (
                entry is not None
                and entry.get("source") == CLIENT
                and not entry.get("conflict")
                and entry.get("value") not in ("unknown",)
                and entry.get("value") != facts[key]
                and kw.get(key) != facts[key]
            ):
                # Second corroboration source (live 2026-08-11): the general
                # extractor needs the TOPIC word in the sentence ("laidas"),
                # but the caller answers "Tai įkištas" without naming it —
                # the pass already says the utterance is ABOUT this key, so
                # the key's OWN answer markers corroborate the flip too.
                from ..evidence import read_pending_answer, spec_for

                spec = spec_for(None)
                spec_item = (spec.get("client") or {}).get(key) if spec else None
                if read_pending_answer(key, user_input, spec_item) == facts[key]:
                    continue
                if _detector_reads(state, key, user_input) == facts[key]:
                    continue
                rt.tracer.emit(
                    "evidence", action="uncorroborated_flip_dropped", key=key, value=facts[key]
                )
                del facts[key]
    for key, value in facts.items():
        # W1-2 importance gate (Andrius 2026-08-25, live: STT „rozetė NEVEIKĖ"
        # silently poisoned the journal and the solver got lost): a NEW fact with
        # a value the pack marks in `confirm_values:`, arriving NOT as the answer
        # to an asked question, is first CLARIFIED — not committed. When the
        # readers DISAGREE on this key, the conflict machinery owns it
        # (its scripted question is the same clarification).
        if key not in kw_disagreements and _story_flip_gate(state, rt, key, str(value), pending):
            continue
        entry = set_fact(s.diagnosis.evidence, key, value, CLIENT, turn)
        if not (entry.get("conflict") and _conflict_to_clarify(state, rt, key, entry)):
            rt.tracer.emit("evidence", action="fact", key=key, value=value)
            _note_fact_meaning(state, rt, key, str(value))
            # B-wave registry: the asked evidence question just got its
            # answer — close it (a different key's fact leaves it open).
            from ..decide.question import clear as _q_clear

            _q_clear(state, rt, f"evidence:{key}")
    # Reader disagreements land SECOND: on a fresh key this flags the
    # conflict (one scripted clarify settles it); if the flip guard dropped
    # the pass value above, the keyword read simply stands as the fact.
    for key, kw_value in kw_disagreements.items():
        entry = set_fact(s.diagnosis.evidence, key, kw_value, CLIENT, turn)
        if not (
            entry.get("conflict") and _conflict_to_clarify(state, rt, key, entry, misread=True)
        ):
            rt.tracer.emit("evidence", action="fact", key=key, value=kw_value)
            _note_fact_meaning(state, rt, key, str(kw_value))


def _note_fact_meaning(state, rt, key: str, value: str) -> None:
    """Turn grammar part 2 (reference dialogue, 2026-09-03): the pack's `reiskia:`
    field declares WHAT the answer means („dega tik pirma" → „gauna
    maitinimą, bet nemato tinklo") — the narrator's reaction then CARRIES the
    meaning instead of parroting the fact. One-shot note; declared per value
    in the ACTIVE pack's evidence item, so wording is a file edit."""
    from ..evidence import gloss_label, spec_for

    spec = spec_for(None) or {}
    item = (spec.get("client") or {}).get(key) or {}
    meaning = (item.get("meaning") or {}).get(value)
    if meaning:
        state.diagnosis.fact_meaning = [
            gloss_label(key),
            value,
            str(meaning),
        ]
        rt.tracer.emit("evidence", action="fact_meaning", key=key, value=value)


def _conflict_to_clarify(state, rt, key: str, entry: dict, *, misread: bool = False) -> bool:
    """Another value of a fact the caller told us before. `understanding/change.py` says whether
    they explained it: only an unexplained change that matters to the cards is asked about; the
    rest resolves to the newest reading without a turn spent, and history keeps both. `misread`:
    our two readers heard different values in the same words, so whatever the caller explained,
    what they said is unclear — unless a correction left one of them. Returns True when the
    conflict was consumed here (flagged for the question or settled)."""
    from ..decide import hypothesis
    from ..understanding import change
    from .detectors import correction

    before, now = entry["value"], entry["pending"]
    if misread and correction(state.dialog.last_heard) is None:
        ask = change.matters(state, key, str(before))
    else:
        ask = change.to_ask(state, key, before, now)
    if ask and hypothesis.doubt(state, rt, "conflict", key, before, now):
        rt.tracer.emit("evidence", action="conflict", key=key, old=before, new=now)
        return True
    old = entry["value"]
    entry["value"] = entry.pop("pending", old)
    entry["conflict"] = False
    # The newest reading is THIS turn's: what reads „said now" (the Case's `_works_now`) must
    # see it as now, not as the turn of the reading it replaced (S9c, 2026-11-11).
    if entry.get("history"):
        entry["turn"] = entry["history"][-1].get("turn", entry.get("turn"))
    rt.tracer.emit("evidence", action="conflict_silent", key=key, old=old, new=entry["value"])
    return True


def _story_flip_gate(state, rt, key: str, value: str, pending: str | None) -> bool:
    """W1-2 importance gate: should this NEW volunteered fact be parked for a
    confirm question instead of a silent commit? The pack DECLARES which
    values deserve it (`confirm_values:` on the evidence item — file-editable,
    like every behaviour), so only genuinely story-flipping, STT-garble-prone
    values gate (live 2026-08-25: 'rozetė NEVEIKĖ'). True only when ALL hold:
    no gate already open, the key is NOT the one just asked (direct answers
    are trusted; `pending` is snapshotted by the caller — the ingest clears
    the live attribute before the commit loop), and the ledger has no entry
    yet (existing entries belong to the conflict machinery)."""
    s = state
    if state.diagnosis.contradiction is not None:
        return False
    if value in s.diagnosis.conflicts_settled.get(key, ()):
        return False  # weighed already: said again, it is taken
    if key == pending:
        return False
    if s.diagnosis.evidence.get(key) is not None:
        return False
    from ..evidence import spec_for

    spec = spec_for(s.case.fault) or {}
    item = (spec.get("client") or {}).get(key) or {}
    gated_values = [str(v) for v in (item.get("confirm_values") or [])]
    if value not in gated_values:
        return False
    from ..decide import hypothesis

    hypothesis.doubt(state, rt, "flip", key, None, value)
    rt.tracer.emit("evidence", action="fact_gate", key=key, value=value)
    return True


def _confirms_flip(text: str, said: str | None, parked: str | None) -> bool:
    """Did the caller confirm the parked value? A bare „ne" never does; a value read from
    these words decides; otherwise only a stated yes."""
    from .detectors import Outcome, detect_yes_no, is_bare_negation, statements_only

    if is_bare_negation(text):
        return False
    if said is not None:
        return said == parked
    return detect_yes_no(statements_only(text)) is Outcome.YES


def _detector_reads(state: Any, key: str, text: str) -> str | None:
    """A third corroboration for a flip: the reader of the module that asks for this fact
    („Įjungtas. Vafi įjungtas" for `wifi_on`). `restored` is a reading of NOW, whatever was asked.
    A bare „taip" or „ne" corroborates only the answer to that very question."""
    from ..contract import cards as catalog
    from ..contract.schema import ModuleCall
    from ..fact_catalog import content_words
    from ..modules import read_answer

    asked = getattr(state.case, "awaiting", None) == key
    for spec in catalog.modules().values():
        if not spec.detector or not any(
            stated.startswith(f"{key}=") for stated in (spec.answers or {}).values()
        ):
            continue
        words = text if asked or spec.kind == "verify" else content_words(text)
        read = read_answer(ModuleCall(module=spec.module), words)
        if read is not None and read[0] == key:
            return read[1]
    return None


def _asks(state: Any, text: str) -> bool:
    """A question of theirs instead of an answer."""
    from ..understanding import guard

    said = (state.turn.understanding or {}).get("type")
    return said in ("question", "confusion") or guard.asks_back(text)


def _settles(state: Any, key: str, text: str) -> str | None:
    """The value a short answer to „Kaip yra iš tiesų?" names: „Nedega" needs no topic word
    there. A bare „taip" or „ne" names neither value."""
    from ..evidence import read_pending_answer, spec_for
    from .detectors import bare_yes_no

    if bare_yes_no(text) or _asks(state, text):
        return None
    item = ((spec_for(None) or {}).get("client") or {}).get(key)
    value = read_pending_answer(key, text, item) or _detector_reads(state, key, text)
    return value if value is not None and _not_said(state, {key: value}, text) else None


def can_mean(state: Any, fact: str, value: str, text: str | None) -> bool:
    """Can these words carry this value of the fact?"""
    return bool(_not_said(state, {fact: value}, text or ""))


def _not_said(state: Any, facts: dict[str, str], text: str) -> dict[str, str]:
    """The facts without the values these words cannot carry: an answer ASR left unreadable („Net
    net dega") and a value taken from words about something else („neprisijungęs" is no
    switched-off Wi-Fi)."""
    from ..contract.locale import vocab_map
    from .detectors import garbled

    elsewhere = vocab_map("not_this_value")
    low = text.lower()

    def carried(key: str, value: str) -> bool:
        if garbled(key, text):
            return False
        marks = (elsewhere.get(key) or {}).get(value) or ()
        return not any(m in low for m in marks) or _detector_reads(state, key, text) == value

    return {k: v for k, v in facts.items() if carried(k, str(v))}
