"""What one caller turn was — ONE reading, in one shape (wave 2a).

The same utterance used to be read by three or four paths (the LLM pass, the keyword
extractor, the pending-key reader, the step classifier), each with its own shape, and
~8 arbitration guards decided whose answer counted. This module gives the reading a
single shape and two cheap rules that replace most of that arbitration:

**The fast path.** A closed answer to a standing question ("taip", "ne", "dega",
"palaukit") is read deterministically — no LLM call, no latency. Most voice turns are
exactly that.

**Quote grounding.** A fact the LLM reports must come with the caller's own words, and
the code checks that those words are really in the utterance. A hallucinated fact has no
quote to show (live 2026-08-10: five facts the caller never said poisoned the ledger).

The engine still decides what a reading MEANS — this module only reads.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from ..contract.locale import vocab

# How the reading was taken.
Source = Literal["fast_path", "engine", "llm", "keywords"]


class Fact(BaseModel):
    """One canonical fact value plus the caller's words that support it."""

    value: str
    quote: str | None = None
    grounded: bool = True  # False = the quote could not be found in the utterance
    # The caller's own doubt („lyg ir", „turbūt"): remembered, never used to skip or close.
    hedged: bool = False


class Perception(BaseModel):
    """One turn, read once."""

    source: Source = "keywords"
    turn_type: str = "answer"  # answer | question | deviation | confusion | contradiction
    facts: dict[str, Fact] = Field(default_factory=dict)
    # The answer to the step whose question is out: {label, is_answer, confidence, …}.
    step: dict[str, Any] | None = None
    # What the caller DID with the question that was out (answered | doing | asks_back |
    # pushback | not_now | refuses | off_topic) — 2026-11-06, replaces the model's step label.
    status: str | None = None
    understood: str = ""  # half-sentence the narrator may reflect back
    confusion: str = ""
    confidence: float = 0.5
    # What was read — a reading belongs to ONE utterance.
    utterance: str | None = None
    # The contact dialogue's answer, when one was asked: {value, type}.
    ticket: dict[str, Any] | None = None
    # What the caller's problem sounds like, when the call has none yet: {label, confidence}.
    problem: dict[str, Any] | None = None
    # Kurio žinių dokumento agentui reikia ŠIAM klausimui, jei jis ko nors klausė. Sprendimas yra
    # AGENTO: jis renkasi iš savo žinių žemėlapio, o ne ieško kliento sakiniu (išmatuota: 69 %
    # prieš 57 %). `None` reiškia „nieko nereikia" arba „ne mūsų sritis".
    knowledge: str | None = None
    # Every part of the sentence as read (D-32): {kind, about, value, quote, hedged}. The fields
    # above are made from them; a part no field takes is kept here and in the trace.
    parts: list[dict[str, Any]] = Field(default_factory=list)
    # The facts the caller took back in the same turn („dega… ai ne, čia televizorius").
    cancelled: dict[str, str] = Field(default_factory=dict)
    # A value of this turn was taken back by a later correction or „palaukit".
    taken_back: bool = False

    def values(self) -> dict[str, str]:
        """The facts as the ledger takes them (key -> canonical value)."""
        return {key: fact.value for key, fact in self.facts.items()}

    def as_understanding(self) -> dict[str, Any]:
        """The shape the rest of the engine already reads (`turn.understanding`)."""
        return {
            "facts": self.values(),
            "type": self.turn_type,
            "understood": self.understood,
            "confusion": self.confusion,
            "confidence": self.confidence,
            "step": self.step,
            "status": self.status,
            "knowledge": self.knowledge,
        }


def fast_read(
    state: Any,
    utterance: str,
    options: dict[str, str] | None,
    step: Any = None,
) -> Perception | None:
    """A closed answer to a standing question, read without the model. None = this turn
    needs the full reading.

    Only SHORT utterances qualify (`short_utterance_max_words`): the moment a caller adds
    anything of their own, the meaning is no longer a lookup.
    """
    from ..contract import limits
    from .detectors import detect_yes_no, is_backchannel, is_real_question

    text = (utterance or "").strip()
    if not text:
        return None
    # „Bet kada" holds „kada" — a question word, not a question: in the contact dialogue the
    # content wins when no „?" was heard (the ticket rule reads it the same way, W0-C).
    if state.ticket.stage in ("phone", "hours") and "?" not in text:
        engine = _engine_read(state, text)
        if engine is not None:
            return engine
    if is_real_question(text):
        return None
    from ..fact_catalog import hedged

    if hedged(text) and state.case.fault:
        return None  # „lyg ir dega" — the caller's doubt is read in full, not looked up
    engine = _engine_read(state, text)
    if engine is not None:
        return engine
    if len(text.split()) > limits.get("short_utterance_max_words"):
        return _closed_answer(state, text, options, step)
    if is_backchannel(text):
        # "mhm", "gerai" — heard, nothing claimed: they are doing it (finding #52).
        return Perception(
            source="fast_path",
            turn_type="answer",
            confidence=1.0,
            status="doing" if options else None,
        )
    pending = _pending_fact(state, text)
    if pending is not None:
        key, value = pending
        step = _step_from(options, detect_yes_no(text)) if options else None
        return Perception(
            source="fast_path",
            turn_type="answer",
            facts={key: Fact(value=value, quote=text)},
            step=step,
            # The narrator reflects the answer back ("Gerai — lemputės nedega"): on this
            # path the half-sentence comes from the pack's own wording, not the model.
            understood=_said(key, value),
            confidence=1.0,
        )
    return _closed_answer(state, text, options, step)


def _engine_read(state: Any, text: str) -> Perception | None:
    """6b (2026-10-15, Andrius pritarė): the turn the engine's own reader has already read.

    Measured on the eval: the model was called on 221 of 255 turns, 123 of them 1–3 words —
    a name, „Bet kada", „Labas, neveikia internetas", „Aišku, ačiū" — which a deterministic
    reader of THIS phase reads anyway, and on „Bet kada" the model was even worse („other").
    Short (≤ `fast_read_max_words`), no question, no confusion, and the reader read it — then
    the model adds nothing but ~0,5 s. Everything else is read by the model as before.
    """
    from ..contract import limits
    from .detectors import detect_confusion

    if len(text.split()) > limits.get("fast_read_max_words") or detect_confusion(text):
        return None
    if state.ticket.stage in ("phone", "hours"):
        ticket = _ticket_read(state, text)
        if ticket is None:
            return None
        return Perception(source="engine", turn_type="answer", ticket=ticket, confidence=1.0)
    if not state.intake.problem_type:
        from .nlu import classify_problem

        label = classify_problem(text)
        if not label:
            return None
        return Perception(
            source="engine",
            turn_type="answer",
            problem={"label": label, "confidence": 1.0},
            confidence=1.0,
        )
    from ..phase import CLOSING, IDENTIFY, phase_of

    phase = phase_of(state)
    if phase == IDENTIFY and state.identity.customer_id:
        # The name, the relation, the address answer — the identification ladder reads them
        # itself; the model's reading of „Petras, nuomininkas" was never used.
        return Perception(source="engine", turn_type="answer", confidence=1.0)
    if phase == CLOSING and _closing_ack(text):
        return Perception(source="engine", turn_type="answer", confidence=1.0)
    return None


def _ticket_read(state: Any, text: str) -> dict[str, Any] | None:
    """The contact answer read by the ticket dialogue's own readers, or None."""
    import re

    from ..understanding.rules.ticket import hours_words, says_same_number

    if state.ticket.stage == "phone":
        digits = re.sub(r"\D", "", text)
        if len(digits) >= 6:
            return {"type": "answer", "value": digits}
        if says_same_number(text):
            return {"type": "answer", "value": "same_number"}
        return None
    clean = re.sub(r"[?!]", " ", text).strip(" .,")
    return {"type": "answer", "value": clean} if hours_words(clean) else None


def _closing_ack(text: str) -> bool:
    """„Aišku, ačiū", „Ačiū, viso gero", „Gerai, lauksiu" — nothing but thanks and goodbye."""
    from .detectors import detect_farewell

    if detect_farewell(text):
        return True
    words = [w.strip(".,!…") for w in text.lower().split()]
    return bool(words) and all(w in vocab("closing_ack_words") for w in words if w)


def _closed_answer(
    state: Any, text: str, options: dict[str, str] | None, step: Any
) -> Perception | None:
    """Atsakymas į UŽDARĄ klausimą, perskaitytas žingsnio paties skaitytuvu (L1, 2026-10-05).

    Variklyje žodynas jau yra PIRMAS (`case_rule`: *„Žodynas lieka pirmas — jis nemokamas ir
    tikslus"*), o modelis — antra eilė. Vadinasi, kai šio žingsnio skaitytuvas sakinį perskaito,
    modelio kvietimas tam ėjimui nieko neprideda, tik kainuoja ~1,6 s. Išmatuota 2026-10-05:
    `fast_path` suveikdavo 2 ėjimuose iš 53.

    Modelis paliekamas visur, kur jis tikrai reikalingas: klausimui (`is_real_question` —
    aukščiau), nesupratimui, kontaktų dialogui, nežinomai problemai ir ilgam sakiniui, kuriame
    be atsakymo gali būti pasakyta dar kažkas.
    """
    from ..contract import limits
    from ..modules import label_from
    from .detectors import INTENT_DONE, INTENT_IN_PROGRESS, detect_confusion, detect_turn_intent

    if not options or getattr(step, "module", None) is None:
        # Tik v2 Case kelias: ten klausimas yra modulio, jo skaitytuvas deklaruotas kortelėje,
        # ir variklis tuo skaitytuvu eina pirmas. v1 vedlio žingsnį kaip anksčiau skaito modelis.
        return None
    if state.ticket.stage in ("phone", "hours") or not state.intake.problem_type:
        return None  # kontaktų dialogą ir problemos atpažinimą skaito modelis
    if detect_confusion(text):
        return None  # „nesupratau" — ne atsakymas, o darbas narratoriui
    if len(text.split()) > limits.get("fast_read_max_words"):
        return None
    if set(options) == {"done", "waiting"}:
        # Nurodymo žingsnis: „padariau" ir „einu" žodynas skaito pats (INTENT_*), ir variklis
        # būtent tais signalais ir eina (`_reported_done`, `_model_says_still_working`).
        intent = detect_turn_intent(text)
        if intent == INTENT_DONE:
            label, is_answer = "done", True
        elif intent == INTENT_IN_PROGRESS:
            label, is_answer = "waiting", False
        else:
            return None
    else:
        label = label_from(getattr(step, "detector", None), text)
        if label is None or label not in options:
            return None
        from ..fact_catalog import content_words

        extra = content_words(text)
        if extra and label_from(getattr(step, "detector", None), extra) is None:
            # „Taip, dabar veikia": the „taip" answers the question, but „dabar veikia" says
            # something else — the whole sentence is read, not looked up (eval S9, 2026-11-06).
            return None
        is_answer = True
    return Perception(
        source="fast_path",
        turn_type="answer",
        status="answered" if is_answer else "doing",
        step={
            "label": label,
            "is_answer": is_answer,
            "internally_inconsistent": False,
            "confidence": 1.0,
        },
        # Patvirtinimo pusė sakinio („lemputės nedega") iki šiol atėjo iš modelio; be jos
        # atsakymas nustotų atliepti tai, ką klientas ką tik pasakė. Ji statoma iš pakuotės
        # pačios reikšmių, lygiai kaip kitame greitajame kelyje.
        understood=_said_from_step(state, label) or "",
        confidence=1.0,
    )


def _said_from_step(state: Any, label: str) -> str | None:
    """Ką ši etiketė reiškia pakuotės žodžiais — arba None, jei nieko."""
    from .. import modules
    from ..contract import cards as catalog
    from ..equipment import for_signals

    case = getattr(state, "case", None)
    if case is None or not case.fault or case.solution is None:
        return None
    card = catalog.card(case.fault)
    if card is None:
        return None
    steps = card.solution[case.solution].steps
    if not 0 <= case.step < len(steps):
        return None
    signals = ((state.diagnosis.verdicts or {}).get("network") or {}).get("signals") or {}
    call = steps[case.step]
    # Patvirtinam tai, kas yra KLIENTO („lemputės nedega"), ne tai, ką iš to supranta linija
    # (`wan_link=down`): be šito ėjo „Supratau — wan_link down".
    answer = modules.client_fact(call, state.dialog.last_heard) or modules.answer_from_label(
        call, label, device=for_signals(signals)
    )
    if not answer:
        return None
    key, value = answer
    from ..evidence import gloss_label, gloss_value

    if gloss_label(key) == key or gloss_value(value, key) == value:
        return None  # pakuotė šio fakto žmonių kalba neįvardija — tada geriau nieko
    return _said(key, value)


def _said(key: str, value: str) -> str:
    """How this answer reads back, from the pack's own labels ("routerio lemputės
    nedega") — the narrator reflects it, so it must read like speech."""
    from ..evidence import gloss_label, gloss_value

    return f"{gloss_label(key)} {gloss_value(value, key)}".strip()


def _pending_fact(state: Any, text: str) -> tuple[str, str] | None:
    """The evidence question that is out, answered by this short utterance."""
    from .evidence import unasked_pending_cleared

    key = unasked_pending_cleared(state)
    if not key:
        return None
    from ..evidence import read_pending_answer, spec_for

    spec = spec_for(None) or {}
    item = (spec.get("client") or {}).get(key)
    value = read_pending_answer(str(key), text, item)
    return (str(key), value) if value is not None else None


def _step_from(options: dict[str, str], outcome: Any) -> dict[str, Any] | None:
    """A yes/no the asked step branches on (only when the step offers that branch)."""
    if outcome is None:
        return None
    label = str(getattr(outcome, "value", outcome)).lower()
    if label not in options:
        return None
    return {"label": label, "is_answer": True, "internally_inconsistent": False, "confidence": 1.0}


def ground(perception: Perception, utterance: str) -> Perception:
    """Drop every fact the caller's own words do not support.

    Kiekvienas faktas turi turėti CITATĄ, ir ta citata turi būti tame sakinyje. Iki 7d bangos
    faktas BE citatos buvo praleidžiamas „variklio koroboravimo taisyklėms" — ir būtent taip
    prasilįsdavo haliucinacijos: gyvai 2026-10-02 į „Džiugiu, Girino." modelis grąžino
    `has_computer=no` su paaiškinimu „klientas džiaugiasi, bet neturi kompiuterio". Melas su
    citata buvo atmetamas, be citatos — ne.

    Saugioji pusė yra ta pati, kurios prašė Andrius: geriau paklausti, nei spėti. Uždavinio
    atsakymą ir toliau nešioja atskiras, patikimas kanalas (`perception.step`).
    """
    from ..evidence import _fold

    said = _fold(utterance or "")
    kept: dict[str, Fact] = {}
    for key, fact in perception.facts.items():
        quote = (fact.quote or "").strip()
        if not quote:
            kept[key] = fact.model_copy(update={"grounded": False})
            continue
        if _fold(quote) in said:
            kept[key] = fact
        else:
            kept[key] = fact.model_copy(update={"grounded": False})
    return perception.model_copy(update={"facts": kept})


def read_turn(state: Any, rt: Any, utterance: str | None) -> Perception | None:
    """Read this turn ONCE and put the reading on the turn scratch; a turn in which the caller
    is still doing the asked step, or takes the answer back, is held (`_hold_while_doing`) whoever read it, the model or
    nobody."""
    read = _read_turn(state, rt, utterance)
    if read is not None or not utterance or not utterance.strip() or state.turn.reading:
        return read
    active_step = _asked_case_step(state)
    if active_step is None:
        return None
    unread = Perception(source="engine", turn_type="answer", confidence=1.0)
    if _still_doing(unread, active_step, utterance) is None and not _took_it_back(
        unread, active_step, utterance
    ):
        return None
    return _record(state, rt, unread, active_step, utterance)


def _read_turn(state: Any, rt: Any, utterance: str | None) -> Perception | None:
    """Read this turn ONCE and put the reading on the turn scratch.

    One call covers everything the turn needs read: the evidence facts, the asked
    step's answer, the contact dialogue's answer and — while the call's problem is
    still unknown — what the caller's problem sounds like. Before wave 2a those were
    three separate model calls in three different places.
    """
    from . import parts as _parts
    from . import understand as _und
    from .evidence import step_perception_options

    state.turn.perception = None
    state.turn.understanding = None
    state.turn.perception_step = None
    state.turn.reading = None
    state.turn.step_held = state.turn.step_doing = state.turn.taken_back = False
    if not utterance or not utterance.strip():
        return None
    layered = _layer_read(state, rt, utterance)
    if layered is not None:
        return layered
    options, active_step = step_perception_options(state, rt)
    quick = fast_read(state, utterance, options, active_step)
    if quick is not None:
        return _record(state, rt, quick, active_step, utterance)
    if not _und.enabled() or not _needs_reading(state):
        return None
    reader = _parts.read if _parts.enabled() else _und.understand
    data = reader(
        utterance,
        anchor=_anchor(state, rt),
        needs=_needs(state),
        ledger_summary=_ledger(state),
        history_tail=[m for m in state.messages[-5:] if m.get("role") in ("user", "assistant")],
        model=rt.config.model,
        allowed_extra=_allowed_extra(state),
        step_options=options,
        ticket_stage=state.ticket.stage if state.ticket.stage in ("phone", "hours") else None,
        problem_options=_problem_options(state),
        step_answers=_step_answers(active_step),
    )
    if data is None:
        return None
    from ..fact_catalog import hedged as _hedged

    doubted = set(data.get("hedged") or [])
    read = ground(
        Perception(
            source="llm",
            turn_type=data["type"],
            facts={
                key: Fact(
                    value=value,
                    quote=(data.get("quotes") or {}).get(key),
                    hedged=key in doubted
                    or _hedged((data.get("quotes") or {}).get(key))
                    or _hedged(utterance),
                )
                for key, value in data["facts"].items()
            },
            step=data.get("step"),
            status=data.get("status"),
            understood=data["understood"],
            confusion=data["confusion"],
            confidence=data["confidence"],
            ticket=data.get("ticket"),
            problem=data.get("problem"),
            knowledge=data.get("knowledge"),
            parts=data.get("parts") or [],
            cancelled=data.get("cancelled") or {},
            taken_back=bool(data.get("taken_back")),
        ),
        utterance,
    )
    for part in data.get("dropped") or []:
        rt.tracer.emit("evidence", action="part_ungrounded", **part)
    # A fact whose quote is NOT in what the caller said is dropped: a hallucination has
    # no words to show for itself.
    for key, fact in read.facts.items():
        if not fact.grounded:
            rt.tracer.emit(
                "evidence", action="fact_ungrounded", key=key, value=fact.value, quote=fact.quote
            )
    read = read.model_copy(update={"facts": {k: f for k, f in read.facts.items() if f.grounded}})
    read = _hold_hedged(state, rt, read, options, active_step)
    read = _drop_short_out_of_turn(state, rt, read, active_step, utterance)
    if read.parts:
        # Only what was taken: a value held for its question is not „understood".
        read = read.model_copy(update={"understood": _parts.understood(read.values())})
    return _record(state, rt, read, active_step, utterance)


def _layer_read(state: Any, rt: Any, utterance: str) -> Perception | None:
    """D-29: a question the understanding layer owns is read there. When its
    reading replaces this turn's perception (the contact dialogue), the merged model call is not
    made: the side facts come back as the turn's facts, with their quotes."""
    from ..decide.dispatch import read_turn as layer_read_turn

    question = layer_read_turn(state, rt, utterance, perceive=True)
    if question is None or not question.replaces_perception:
        return None
    reading = state.turn.reading or {}
    read = Perception(
        source="llm" if reading.get("source") == "llm" else "engine",
        turn_type="question" if reading.get("kind") == "question" else "answer",
        facts={
            f["key"]: Fact(value=f["value"], quote=f.get("quote") or None)
            for f in reading.get("side_facts") or []
        },
        confidence=float(reading.get("confidence") or 0.0),
    )
    return _record(state, rt, read, None, utterance)


def _drop_short_out_of_turn(
    state: Any, rt: Any, read: Perception, active_step: Any, utterance: str = ""
) -> Perception:
    """A fact that does NOT answer the question that was out needs the caller's words to say
    it — two words at least. One word („Prisijungiau") answers what was asked, nothing more:
    eval S9 2026-11-06, „Prisijungiau iš naujo" became `same_network=yes` for a later step."""
    from ..fact_catalog import ASKED_ONLY

    answers = _step_answers(active_step) or {}
    step_keys = {stated.split("=", 1)[0] for stated in answers.values()}
    asked = {state.diagnosis.pending_evidence_key, state.case.awaiting} | step_keys
    asked.discard(None)
    if not asked:
        return read
    kept: dict[str, Fact] = {}
    step = read.step
    for key, fact in read.facts.items():
        if key not in asked:
            short = len((fact.quote or "").split()) < 2
            # One word may still say it, when that fact's OWN vocabulary reads it the same
            # („veikia" = restored) — „Prisijungiau" is nobody's `same_network`.
            if key in ASKED_ONLY or (short and not _vocab_says(key, fact.value, fact.quote)):
                rt.tracer.emit(
                    "evidence", action="out_of_turn_short_quote", key=key, quote=fact.quote
                )
                continue
        elif (
            read.source == "llm"
            and key in step_keys
            and not _vocab_says(key, fact.value, utterance, active_step.module)
        ):
            # The answer to the question that was out, read by the model ALONE: the quote shows
            # the words were said, not that they mean this (eval S4b: „Vis tiek nedega" became
            # „the power lead was out"). It rides as the step's label — the engine asks „ar
            # teisingai?" before using it (Andrius, 2026-10-12: patikslinti, ne spėti).
            rt.tracer.emit("evidence", action="step_answer_model_only", key=key, value=fact.value)
            if step and step.get("label") not in (None, "unclear"):
                step = {**step, "confidence": min(float(step.get("confidence") or 0.6), 0.6)}
            continue
        kept[key] = fact
    if len(kept) == len(read.facts):
        return read
    return read.model_copy(update={"facts": kept, "step": step})


def _vocab_says(key: str, value: str, text: str | None, module: str | None = None) -> bool:
    """Does a module's own vocabulary read `key=value` from these words?"""
    from .. import modules
    from ..contract import cards as catalog

    if not text:
        return False
    wanted = f"{key}={value}"
    for spec in catalog.modules().values():
        if module and spec.module != module:
            continue
        if not spec.detector or wanted not in (spec.answers or {}).values():
            continue
        label = modules.label_from(spec.detector, text)
        if label is not None and (spec.answers or {}).get(label) == wanted:
            return True
    return False


def _step_answers(active_step: Any) -> dict[str, str] | None:
    """The asked module's `answers` (label -> "fact=value"): how the step's label is made from
    the facts the model read."""
    if active_step is None:
        return None
    from ..contract import cards as catalog

    spec = catalog.module(active_step.module)
    return dict(spec.answers) if spec is not None and spec.answers else None


def _hold_hedged(
    state: Any, rt: Any, read: Perception, options: dict[str, str] | None, active_step: Any
) -> Perception:
    """A fact the caller said with their own doubt is REMEMBERED, not written (2026-11-06).

    It goes to `case.hedged`; the ledger never sees it, so it cannot skip a check or close the
    call. When its step comes, the engine asks the caller to look („pažiūrėkite, prašau").
    """
    doubted = {k: f for k, f in read.facts.items() if f.hedged}
    if not doubted:
        return read
    turn = state.dialog.turn_count
    for key, fact in doubted.items():
        state.case.hedged[key] = {"value": fact.value, "quote": fact.quote, "turn": turn}
        rt.tracer.emit(
            "evidence", action="fact_hedged", key=key, value=fact.value, quote=fact.quote
        )
    kept = {k: f for k, f in read.facts.items() if not f.hedged}
    step = read.step
    if options and read.status:
        from .understand import step_from_status

        step = step_from_status(
            read.status,
            {k: f.value for k, f in kept.items()},
            {k: f.quote or "" for k, f in kept.items()},
            options,
            _step_answers(active_step),
        )
    return read.model_copy(update={"facts": kept, "step": step})


def _needs_reading(state: Any) -> bool:
    """Does this turn need the model at all?

    Only when something is waiting to be read: a fault is being diagnosed, the contact
    dialogue asked something, or the call still has no problem. An address turn with the
    problem already known is read by the deterministic slot layer (wave 2a: without this
    the reading ran on EVERY turn — 212 calls for 214 turns in the eval).
    """
    if state.ticket.stage in ("phone", "hours"):
        return True
    if not state.intake.problem_type:
        return True
    return bool(state.identity.customer_id) and not state.closing.case_closed


# The model's reading of a turn that is not the caller still doing the step, whatever doing
# word it holds: each has its own rule (`case_rule._hear_cannot_now`, the refusal, the doubt).
_NOT_DOING = ("not_now", "refuses", "pushback")


def _readable(active_step: Any, words: str) -> bool:
    """Do these words answer the step, report a result, refuse or say goodbye?"""
    from .. import modules
    from .detectors import (
        detect_farewell,
        detect_step_refusal,
        says_done_action,
        says_it_fails,
        says_it_works,
    )

    detector = getattr(active_step, "detector", None)
    return bool(words) and (
        (detector is not None and modules.label_from(detector, words) is not None)
        or says_it_works(words)
        or says_it_fails(words)
        or says_done_action(words)
        or detect_step_refusal(words) is not None
        or bool(detect_farewell(words))
    )


def _took_it_back(read: Perception, active_step: Any, utterance: str) -> bool:
    """„Dega, žalia… ai ne, čia televizorius": the answer is taken back and nothing readable
    follows. Heard by the words, or by the model when it read the turn as parts."""
    from .detectors import correction

    found = correction(utterance)
    if found is None:
        return bool(read.taken_back) and not any(
            p.get("kind") == "waiting" for p in read.parts or []
        )
    if _readable(active_step, found[1]):
        return False
    # The model may have read a value in the words after the correction that no word reader knows.
    return not (read.parts and read.facts and not read.taken_back)


def _asks_to_act(active_step: Any) -> bool:
    """Does the asked step tell the caller to do something (an instruction, or a question whose
    answer comes after an action)?"""
    from ..contract import cards as catalog

    spec = catalog.module(active_step.module) if active_step is not None else None
    return spec is not None and (spec.kind == "instruct" or spec.acts_first)


def _agreement_is_no_result(read: Perception, active_step: Any) -> Perception:
    """„Sutariam, viskas ačiū" to „Pabandykite… Ar užsidega?": the model's yes that stands only
    on the agreement says nothing about the result."""
    from .detectors import only_agrees

    said = [p for p in read.parts or [] if p.get("value") == "yes"]
    label = (read.step or {}).get("label")
    if label not in ("yes", "done") or not said or not _asks_to_act(active_step):
        return read
    if any(p.get("kind") == "done" or not only_agrees(p.get("quote")) for p in said):
        return read
    return read.model_copy(update={"step": {**read.step, "label": "unclear", "is_answer": False}})


def _still_doing(read: Perception, active_step: Any, utterance: str) -> str | None:
    """Is the caller still on the asked step, with no result yet (#139, #151)? „doing", „asks"
    or None.

    A „still doing it" mark with nothing readable after it („Taip, palaukit, tikrinu"), or the
    model's `doing` on words no reader of the step takes. What follows the last mark may be the
    result („Palaukit… taip, įkišta", „Tuoje palaukite, veikia"), a refusal or a goodbye: then it
    is not. When it asks us something („Palaukite, nesupratau", „Tuoj, o kurią rozetę") the
    answer is held too, but the caller gets an answer, not „Gerai, palauksiu." („asks")."""
    from .detectors import (
        detect_cannot_now,
        doing_tail,
        looks_to_see,
        not_there_yet,
        only_agrees,
        tail_asks,
    )

    def readable(words: str) -> bool:
        return _readable(active_step, words)

    on_the_way = not_there_yet(utterance)
    if on_the_way is not None and not detect_cannot_now(utterance):
        # „Aš dar ne prie jo": on the way, whatever the model made of the „ne" (#162).
        if tail_asks(on_the_way):
            return "asks"
        return None if readable(on_the_way) else "doing"
    if _asks_to_act(active_step) and only_agrees(utterance):
        return "doing"  # „Gerai": they will try it, whatever the model made of it
    if read.status in _NOT_DOING:
        return None  # the model heard „not now", a refusal or a doubt: its own rule takes it
    tail = doing_tail(utterance)
    if tail is not None:
        if looks_to_see(utterance):
            return "doing"  # „Tuoj pažiūrėsiu, ar dega": what they will look at, not a result
        if tail_asks(tail) or read.status == "asks_back":
            return "asks"
        return None if readable(tail) else "doing"
    if read.status != "doing" or readable(utterance):
        return None
    return "asks" if tail_asks(utterance) else "doing"


def _asked_case_step(state: Any) -> Any:
    """The Case step whose question or instruction is out, whatever the model is told."""
    from .evidence import _case_step_options

    found = _case_step_options(state)
    return found[1] if found else None


def _hold_while_doing(
    state: Any, rt: Any, read: Perception, active_step: Any, utterance: str
) -> Perception:
    """The caller is still doing the step: nothing this turn says about the fault is the answer
    yet. The facts go to the notes as heard (they come back as a confirmation when the step is
    asked again), the step reads as not answered, and the Case only says it waits."""
    active_step = active_step or _asked_case_step(state)
    if active_step is None:
        return read
    state.turn.taken_back = _took_it_back(read, active_step, utterance)
    kind = _still_doing(read, active_step, utterance)
    if kind is None and not state.turn.taken_back:
        return _agreement_is_no_result(read, active_step)
    if read.facts:
        rt.tracer.emit(
            "evidence", action="step_doing_held", keys=sorted(read.facts), step=active_step.id
        )
    state.turn.step_held = True
    state.turn.step_doing = kind == "doing"
    from ..contract import cards as catalog

    spec = catalog.module(active_step.module)
    label = "waiting" if spec is not None and spec.kind == "instruct" else "unclear"
    step = {"label": label, "is_answer": False, "internally_inconsistent": False, "confidence": 1.0}
    status = {"doing": "doing", "asks": "asks_back"}.get(kind or "", "answered")
    return read.model_copy(update={"step": step, "status": status})


def _record(state: Any, rt: Any, read: Perception, active_step: Any, utterance: str) -> Perception:
    state.turn.step_held = state.turn.step_doing = state.turn.taken_back = False
    read = _hold_while_doing(state, rt, read, active_step, utterance)
    read = read.model_copy(update={"utterance": utterance})
    state.turn.perception = read.model_dump(mode="json")
    state.turn.reply_status = read.status
    # The contact dialogue speaks its own scripted lines — a narrator acknowledgement
    # of what was "understood" there once leaked a diagnosis half-sentence into it.
    if not state.ticket.stage:
        state.turn.understanding = read.as_understanding()
    if read.step and active_step is not None:
        state.turn.perception_step = {
            "step_id": active_step.id,
            "input": utterance,
            "obs": read.step,
        }
    rt.tracer.emit(
        "perception",
        source=read.source,
        turn_type=read.turn_type,
        understood=read.understood,
        confusion=read.confusion,
        confidence=read.confidence,
        facts=read.values(),
        step=read.step,
        status=read.status,
        ticket=read.ticket,
        problem=read.problem,
        parts=read.parts,
        cancelled=read.cancelled,
    )
    return read


def _anchor(state: Any, rt: Any) -> str:
    from ..dialog_utils import anchor_text

    return anchor_text(state, rt)


def _spec(state: Any) -> dict[str, Any]:
    """The client facts in play, from the CARDS (wave 3): the fault the Case settled on, or
    every open one while it has not."""
    from ..evidence import spec_for

    return spec_for(state.case.fault) or {}


def _needs(state: Any) -> str:
    """What the active fault still needs to know (empty outside a fault, and on a turn that
    answers another phase's question: the Case does not ask through it, D-31)."""
    from ..decide.asked import case_owns_turn

    if not case_owns_turn(state):
        return ""
    client = _spec(state).get("client") or {}
    return "; ".join(f"{k}: {item.get('goal', '')}" for k, item in client.items())


def _ledger(state: Any) -> str:
    from ..evidence import summary_lt

    return summary_lt(state.diagnosis.evidence) if state.diagnosis.evidence else ""


def _allowed_extra(state: Any) -> dict[str, set[str]]:
    """Fact values the ACTIVE pack declares beyond the built-in ones."""
    client = _spec(state).get("client") or {}
    return {
        key: set((item.get("answers") or {}).keys())
        for key, item in client.items()
        if item.get("answers")
    }


def _problem_options(state: Any) -> dict[str, str] | None:
    """The problem catalog, while the call has no problem yet."""
    if state.intake.problem_type:
        return None
    from ..intents import problem_catalog_options

    return problem_catalog_options() or None
