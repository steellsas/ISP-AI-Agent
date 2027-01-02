"""
GraphState — the single source of truth for a call (D-01).

Design:
- Pydantic so the whole state JSON-serializes losslessly — every checkpoint is
  a plain document (SqliteSaver: time-travel, state between turns).
- Grouped by concern: identity · intake · diagnosis · resolution · ticket ·
  dialog · closing · voice, plus `messages` (the LLM transcript) and `turn`.
- One-turn scratch lives in `turn: TurnScratch`, replaced at every graph
  invocation. It is carried inside the state for node-to-node hand-off within a
  single turn, but is NOT conversation history — checkpoints of past turns must
  never be interpreted through their stale `turn` value.

Live objects (tracer, LLM clients, tool registries) never go in here — they
stay in node closures / the runtime.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from ..config import AgentConfig
from ..evidence import Contradiction
from ..slots import ClientProfileState


class ActiveQuestion(BaseModel):
    """One asked question: who asked, what for, and which attempt this is."""

    owner: str  # "safety" | "ident" | "ticket" | "walker"
    key: str  # e.g. "reopen_confirm", "cannot_now_clarify", "ticket_phone"
    asks: int = 1  # attempt count for the SAME question (clarify limit)
    data: dict[str, Any] = Field(default_factory=dict)  # owner context


class AskedQuestion(BaseModel):
    """The question the engine last spoke (D-31): only it reads the caller's next answer."""

    id: str  # a layer Question id, or "case.<fact or step>" for a Case question
    owner: str  # "intake" | "identify" | "ticket" | "closing" | "inform" | "dialog" | "case"
    turn: int = 0  # the caller turns heard when it was spoken
    asks: int = 1  # how many times in a row this same question went out
    # The caller did not hear it: "cut" — the reply was cut before it, "dropped" — it did not fit
    # in the reply. A bare „taip" is then no answer to it.
    unheard: str | None = None
    # The words to say again when it was not heard.
    again: str | None = None
    # The whole reply it was asked in, and whether an earlier reply already let the caller hear it.
    text: str = ""
    known: bool = False


class IdentityState(BaseModel):
    """Who is calling and which account the call is about."""

    # Default so LangGraph can initialize the channels before the session seeds
    # the real number on the first invoke.
    caller_phone: str = "unknown"
    # Structured address slots — durable, typed identification memory.
    profile: ClientProfileState = Field(default_factory=ClientProfileState)
    customer_id: str | None = None
    customer_name: str | None = None  # the ACCOUNT holder's name from the CRM
    customer_address: str | None = None
    # Who is actually ON THE PHONE — call record only, NEVER compared to the
    # account name (holder, family, tenant or helper may call).
    caller_name: str | None = None
    # "holder" | "family" | "tenant" | "helper" | "unknown" — a record, never a gate.
    caller_relation: str | None = None
    # „Skambinu dėl tėvo" said before the question: used when the name is settled, instead of
    # asking whose the contract is. About the address the call is on now.
    stated_relation: str | None = None
    # Pre-flight phone lookup: an UNCONFIRMED candidate {customer_id, name, address}.
    phone_candidate: dict[str, Any] | None = None
    preflight_done: bool = False
    # Active outage for the phone CANDIDATE's street, found silently before the caller
    # is identified: {customer_id, street, eta, description}. Nothing is said about it
    # until that same customer is confirmed (D-09); any other outcome discards it.
    held_outage: dict[str, Any] | None = None
    # The caller explicitly confirmed the service address (a yes to "Ar skambinate dėl…").
    address_confirmed: bool = False
    # The identified customer's active services: [{type, technology, plan, status}] (D-10).
    service_profile: list[dict[str, Any]] | None = None
    # Their open tickets: [{ticket_id, ticket_type, problem_type, status, created_at}] (D-12).
    open_tickets: list[dict[str, Any]] = Field(default_factory=list)

    # --- identification ----------------------------------------------------------
    address_encouraged: bool = False
    # A city the lookup found the street in, offered back to the caller.
    suggested_city: str | None = None
    # Failed street readings across turns — the SAME transcript repeating means
    # "heard right, street absent" (honest not-exists).
    street_attempts: list[str] = Field(default_factory=list)
    city_not_served_said: bool = False
    # Spelling rung — armed after the spell ask went out.
    spell_mode: bool = False
    # The caller was identified this turn (one-shot, read by the narration).
    just_identified: bool = False
    # Identified mid-turn: the diagnosis result is deferred behind the caller intro.
    result_pending: bool = False
    # Re-identification confirm ("ne mano adresas"): the utterance, ask state, re-ask.
    reopen_confirm_utterance: str | None = None
    reopen_confirm_asked: bool = False
    reopen_confirm_asks: int = 1
    reopen_reask_due: bool = False
    # Holder-name clarification (privacy: the DB name is never spoken).
    holder_clarify_open: bool = False
    holder_clarify_asked: bool = False
    # Turns the clarification waited for a caller's question to be answered
    # (`holder_clarify_defer_max`); the result waits with it (D-23, T28).
    holder_clarify_deferred: int = 0
    # Patikslinimas, kuris NEPASIIMA ėjimo: klientas nesakė, kad sutartis jo — tik vardas
    # nesutampa. Tokiu atveju klausimas prisideda prie to atsakymo, kurį stato kita taisyklė
    # (avarijos žinia, „televizijos paslaugos sutartyje nėra", atviras tiketas), o ne jį
    # pakeičia. Eval 2026-10-01: scenarijai S8, S10 ir R2 liko be savo žinios būtent todėl,
    # kad patikslinimas atėmė visą atsakymą (wave 6).
    holder_clarify_soft: bool = False  # no longer used (2026-10-14: always its own turn)
    # „Ar teisingai išgirdau — jūsų vardas X?" (Andrius, 2026-10-14): a name that does not
    # match the contract is first checked as a mishearing, like the address.
    name_confirm_open: bool = False
    name_confirm_asked: bool = False
    # The caller's turn (`len(intake.heard_utterances)`) the holder's exact name was taken on with
    # no read-back (K8): the next turn may still object to it.
    name_exact_turn: int | None = None
    # „Tomo vardu sutartis" — the holder's name as the caller said it; the confirm asks „O jūs
    # pats — Tomas?" instead of „Išgirdau — …" (live 2026-11-24).
    name_confirm_holder: str | None = None
    # The caller just introduced themselves — accept warmly, once.
    caller_name_heard: bool = False
    caller_name_heard_turn: int = -1  # #78: the welcome belongs to this turn only
    # The name answer was unreadable once and asked again (A4, 2026-10-12): the second
    # unreadable answer is „nenurodyta", never a garbled word used as a name.
    caller_name_reasked: bool = False
    # Other readings (house, flat) of the digits the caller said, most likely first — tried
    # against the registry when the first reading is not an address.
    address_readings: list[tuple[str, str | None]] = Field(default_factory=list)
    # The registry wants the flat number: a bare number answer is the flat, not the house.
    apartment_needed: bool = False

    def set_customer(
        self,
        customer_id: str,
        name: str | None = None,
        address: str | None = None,
        services: list[dict[str, Any]] | None = None,
        open_tickets: list[dict[str, Any]] | None = None,
    ):
        """Commit the identified account (CRM lookup result)."""
        self.customer_id = customer_id
        self.customer_name = name
        self.customer_address = address
        self.service_profile = services
        self.open_tickets = open_tickets or []


class IntakeState(BaseModel):
    """What the caller reported: the problem, its history and symptoms."""

    problem_type: str | None = None  # internet_down, tv, …
    # The PRIMARY goal never flips mid-call; later mentions of OTHER problems
    # land here — asked about at the end, listed on the ticket.
    secondary_problems: list[dict[str, Any]] = Field(default_factory=list)
    problem_description: str | None = None
    anamnesis_raw: str | None = None
    anamnesis_when: str | None = None
    anamnesis_trigger: str | None = None
    # Categorical symptoms: {lights, connection, devices, frequency, services}.
    symptoms: dict[str, str] = Field(default_factory=dict)
    # Everything the caller said, verbatim — lets the LLM reconcile an address
    # split by VAD/STT into garbled fragments.
    heard_utterances: list[str] = Field(default_factory=list)
    # Where the answers about the identified address begin: the lengths of `heard_utterances`
    # and of the call's notes when the customer was committed ([utterances, notes]).
    address_from: list[int] | None = None
    # The places in `heard_utterances` of what was said about an address the caller then left
    # for another: kept for the turn counts, never read as facts about the new one.
    other_address_at: list[int] = Field(default_factory=list)
    # The places in `heard_utterances` of the sentences that say nobody came („niekas neatėjo").
    nobody_came_at: list[int] = Field(default_factory=list)
    # Raw tool observations.
    observations: list[str] = Field(default_factory=list)
    # Out-of-scope problem named by the caller (competence boundary), one-shot.
    boundary_problem: str | None = None
    # Tentative problem label awaiting the caller's confirmation.
    problem_guess: str | None = None
    # How many times the guess was asked (`problem_confirm_max_asks`).
    problem_confirm_asks: int = 0
    # The caller turn (`len(heard_utterances)`) the guess was last asked on: it is answered only
    # on the turn right after.
    problem_confirm_turn: int = 0
    # A guess the caller said no to: never asked to confirm again (a clear reading still counts).
    problem_denied: str | None = None
    ask_problem_count: int = 0
    # A greeting before any problem was answered once; another one counts toward the gate.
    greeted: bool = False
    # „Kas neveikia — internetas ar televizija?" (a fault named without its service): how many
    # times it was asked (`problem_service_asks_max`) and the caller turn it was last asked on —
    # it is answered only on the turn right after.
    service_asks: int = 0
    service_asked_turn: int = 0
    # The problem taken was said back to the caller (D-26), or needs no saying back (a confirmed
    # guess said it already). A corrected problem is said back again.
    problem_said_back: bool = False
    # The service stayed unclear after `problem_service_asks_max` asks: the line is checked.
    problem_line_check: bool = False


class DiagnosisState(BaseModel):
    """What we believe is wrong and the evidence behind it."""

    # Verdicts namespaced BY DOMAIN: {"network": {group, side, action, reason, signals}}.
    verdicts: dict[str, dict[str, Any]] = Field(default_factory=dict)
    # {"cause", "because": [..], "status": testing|confirmed|rejected, "settled_by"}
    hypothesis: dict[str, Any] | None = None
    # Evidence ledger: {key: {value, source, turn, history, conflict}} (agent/evidence.py).
    evidence: dict[str, Any] = Field(default_factory=dict)
    # Causes telemetry already disproved — never re-tried.
    failed_hypotheses: list[str] = Field(default_factory=list)
    rejected_hypotheses: list[dict[str, Any]] = Field(default_factory=list)
    # The just-rejected cause, carried for ONE reply so the rethink is said aloud.
    pivoted_from: str | None = None
    # An active outage was reported for the caller's street (does NOT close the case).
    outage_reported: bool = False

    # --- evidence dialogue ------------------------------------------------------
    # The diagnosis result was told to the caller (never repeated).
    news_delivered: bool = False
    # How many times each evidence key was asked.
    evidence_ask_counts: dict[str, int] = Field(default_factory=dict)
    # The evidence key whose question is out (a bare "taip/ne" maps to it).
    pending_evidence_key: str | None = None
    # The open contradiction of the working belief (D-05): its confirm question is due
    # (doubt) or out (confirming); None = the belief is active.
    contradiction: Contradiction | None = None
    # Fact key -> the values its settled contradiction weighed: the analyst does not raise
    # them again (a value not among them is a new contradiction).
    conflicts_settled: dict[str, list[str]] = Field(default_factory=dict)
    # The just-landed answer's declared meaning [label, value, meaning], one-shot.
    fact_meaning: list[str] | None = None
    # Keys whose give-up marker got its one revival ask.
    revived_evidence_keys: list[str] = Field(default_factory=list)
    # Facts recap sub-dialogue progress ("" = not started).
    facts_recap_state: str = ""
    # The refuting client fact got its one confirm question (once per call).
    refute_confirmed: bool = False
    findings_announced: bool = False
    # A finding to prepend to the next reply.
    pending_announcement: str = ""


class ResolutionState(BaseModel):
    """The solver and dead-router bridge bookkeeping (the fix itself is the Case's)."""

    # --- solver ---------------------------------------------------------------
    # Consecutive low-confidence solver decisions.
    solver_low_conf_streak: int = 0
    solver_internal_hops: int = 0
    # --- solver drive (the solver owns the whole turn) ---------------------------
    drive_turns: int = 0
    drive_repeats: int = 0
    drive_last_reply: str | None = None
    drive_last_action: str | None = None
    drive_disabled: bool = False
    # --- dead-router bridge (internet cable straight into the PC) ---------------
    bridge_offered: bool = False
    bridge_plug_reported: bool = False
    bridge_bound: bool = False
    bridge_fail_stage: int = 0
    # --- escalation --------------------------------------------------------------
    escalate_clarify_asked: bool = False
    escalate_clarify_due: bool = False


class TicketContext(BaseModel):
    """The running contact dialogue before a registration."""

    # Appended to the final announce (e.g. the working-bridge note).
    note: str | None = None
    # Which scripted question went out last ("phone_intro", "retry_hours", …).
    last_kind: str | None = None
    intro_done: bool = False
    phone_asked: bool = False
    hours_asked: bool = False
    # One unclear answer earns one retry per stage.
    phone_retry: bool = False
    phone_retries: int = 0  # #80: a hidden number is asked for more than once
    hours_retry: bool = False
    # „Kada skambinsit?" to the hours question: how many times it was explained.
    hours_explained: int = 0
    # The hours on the ticket are the caller's words, unread past the retry (said back generally).
    hours_as_said: bool = False
    # The next scripted reply is a retry for this stage ("phone" | "hours").
    ask_retry: str | None = None
    # "registruoti, ar tikrai nereikia?" — due next reply / out / already asked once.
    ask_cancel_confirm: bool = False
    cancel_confirm_out: bool = False
    cancel_confirm_asked: bool = False
    # The model alone read a no / cancel to it: asked once more before resuming.
    cancel_confirm_reasked: bool = False
    # Cancel-confirm rounds opened so far (a model-only refusal opens no more past the limit).
    cancel_confirm_rounds: int = 0
    # A said number that is not the caller ID waits here until „Užrašiau … — ar teisingai?" is
    # answered; due next reply / out / one unclear answer already repeated it.
    phone_pending: str | None = None
    ask_phone_confirm: bool = False
    phone_confirm_out: bool = False
    phone_confirm_unclear: bool = False
    # A question came instead of the answer: the next yes counts only if the reply repeated
    # the read-back (the number was said again).
    phone_confirm_after_question: bool = False
    # The caller said the read-back number is wrong — the next reply asks for it again.
    ask_phone_reask: bool = False
    # The number waiting is one we propose („Skambinsime numeriu … – ar tinka?"), not one they
    # dictated: due / already proposed once.
    phone_offer: bool = False
    phone_offered: bool = False
    # „Kitu numeriu" with no number in it: asked which one, once.
    ask_other_phone: bool = False
    other_phone_asked: bool = False
    # Only the hours were said to the number question: told so once, the number is asked for.
    hours_noted_told: bool = False


class NotedContact(BaseModel):
    """What the caller said about calling them back before we asked („Skambinkite 868…"): the
    registration starts from it. Each value with the turn it was said on."""

    phone: str | None = None
    other: bool = False  # „kitu numeriu", the number not said
    phone_turn: int = -1
    hours: str | None = None
    hours_turn: int = -1


class TicketState(BaseModel):
    """The contact dialogue before registration and the registered ticket."""

    ticket_id: str | None = None
    # The registration system did not take it: the caller was told so and the call goes to the
    # review list (`call_record/outcome.py`). It is not tried again in the same call.
    failed: bool = False
    # None | "phone" | "hours" | "done" | "cancelled"
    stage: str | None = None
    contact_phone: str | None = None
    contact_hours: str | None = None
    context: TicketContext | None = None
    noted: NotedContact = Field(default_factory=NotedContact)
    # What the dead-router bridge attempt showed — the technician reads it.
    bridge_fail_note: str | None = None
    # WHY this call registers — a reason from knowledge/registracija.yaml (Andrius 2026-10-13:
    # only the engine registers, and only for a reason that is written down).
    reason: str | None = None
    # How many caller turns were heard when the contact questions began: the record tells what
    # they said about the problem from the answers to those questions.
    contacts_from: int | None = None
    # The record the ticket was written from (`call_record/history.py`); the summary keeps it.
    history: dict[str, Any] | None = None
    # The ticket dialogue was dropped back to solving: say so next reply.
    resume_fix_note: bool = False
    # A request outside the agent's knowledge, registered for the responsible person as
    # this ticket type (billing_request, …) instead of a fault ticket (D-11).
    request_type: str | None = None
    # The type the registered ticket got (knowledge/ticket_types.yaml) — the outcome reads it:
    # a review ticket is a colleague's call-back, not a technician on the way.
    ticket_type: str | None = None
    # What the caller said the request is about, when it is not the call's opening (a
    # disputed debt) — the ticket carries these words.
    request_note: str | None = None


class PersonState(BaseModel):
    """A request for a person or a technician and our questions about it
    (`decide/rules/person_request.py`)."""

    stage: str = ""  # "" | "why" | "choice": the question out
    kind: str = ""  # "person" | "technician"
    count: int = 0  # requests this call; the second one registers
    asked: bool = False  # the caller heard our question about it
    reason: str = ""  # why, in their words: the ticket carries it
    unclear: int = 0
    explained: int = 0
    reasked: int = 0
    due: str = ""  # the kind asked for before the caller was identified


class DialogState(BaseModel):
    """Turn control: repeat-guard, what we wait for, how the caller follows."""

    person: PersonState = Field(default_factory=PersonState)

    last_question: str | None = None
    # Consecutive question-turns with NO progress (drives nudge -> backstop).
    stuck_count: int = 0
    # What the caller said THIS turn ("" = silence / nothing usable).
    last_heard: str = ""
    # "standard" | "basic" — raised for the rest of the call once the caller is lost.
    clarity_level: str = "standard"
    # None | "client_answer" | "client_action" | "system_check"
    awaiting: str | None = None
    awaiting_turns: int = 0
    # SHADOW (STRUKTURA_V3 stage 2): the phase this turn ended in, how many turns in a row, and
    # the phases visited — traced for the dashboard, read by no rule (`agent/phase.py`).
    phase: str | None = None
    phase_turns: int = 0
    phase_path: list[str] = Field(default_factory=list)
    # Consecutive side-topic (deviation) turns.
    side_topic_streak: int = 0
    # resolution.detect_turn_intent of the last turn — only "answer"/"done" advance a step.
    last_intent: str = ""
    turn_count: int = 0
    max_turns: int = AgentConfig.max_turns
    # The ONE question that owns the next caller turn (agent/decide/question.py).
    active_question: ActiveQuestion | None = None
    # The question the last reply asked, and its owner (D-31, `agent/decide/asked.py`).
    asked: AskedQuestion | None = None
    # A farewell mid-process: the confirm question is out.
    end_confirm_pending: bool = False
    # The caller turn whose goodbye only the model heard, in the middle of a fix: our question was
    # said again. The next such turn in a row opens the confirm question.
    goodbye_unsure_at: int | None = None
    # F-27: the end is confirmed and the second question — register the fault? — is out.
    end_ticket_offer: bool = False
    end_ticket_offer_repeated: bool = False
    end_ticket_offers: int = 0  # rounds of it: „palaukit" takes the call back to the fix
    # Hold the process one turn after a detour / re-anchor from the ledger next reply.
    resume_hold_due: bool = False
    resync_note: bool = False
    # The last reply re-asked the previous question verbatim.
    last_reply_repeated: bool = False
    # Praeito ėjimo atsakymas — visas, ne tik klausimas. Gyvai 2026-10-01 tas pats tilto
    # pasiūlymas nuskambėjo žodis į žodį tris kartus, o sargas to nepamatė: pakartojimu buvo
    # laikomas tik KLAUSIMAS, o tam atsakymui klaustuką buvo nukirpęs srauto sargas (7 banga).
    last_reply: str | None = None
    # Paskutiniai atsakymai (naujausias pirmas) — pakartojimui reikia LANGO, ne vieno žingsnio:
    # gyvai 2026-10-02 ta pati instrukcija nuskambėjo du kartus, o tarp jų įsiterpė „laukiu jūsų
    # atsakymo", tad lyginimas tik su prieš tai buvusiu atsakymu to nepamatė (7c banga).
    recent_replies: list[str] = Field(default_factory=list)
    # Paskutiniai KLIENTO sakiniai (naujausias pirmas) — kad matytume, ar jis pasakė ką nors nauja.
    recent_heard: list[str] = Field(default_factory=list)
    # (doc, section, step) of the last injected playbook section (trace dedup).
    last_rag_injection_key: list[Any] | None = None


class ClosingState(BaseModel):
    """The END stage."""

    case_closed: bool = False
    closed_reason: str | None = None  # "resolved" | "outage" | "declined" | …
    # The confirmed end of an unfinished call: the scripted goodbye that says what is left (U10).
    declined_goodbye_due: str | None = None
    is_complete: bool = False  # the transport hangs up once True
    closing_turns: int = 0
    # Wrap-up: real content said after "Ar dar kuo padėti?" (capped) + its one-shot note.
    wrap_content_turns: int = 0
    wrap_react_note: bool = False
    # Every caller turn after the news that did not end the call (`wrap_turns_max`), whether
    # the speaker reacted, answered a question or the engine asked „anything else?".
    wrap_turns: int = 0
    # The cap was reached: the next „no" or unclear answer to the offer ends the call.
    wrap_capped: bool = False
    # The news said again on „Tai koks gedimas?" (once; then the question goes to the speaker).
    wrap_news_repeats: int = 0
    # „Kada sutvarkysit?" and „Atsiųskit meistrą" after the news: each answered by the engine
    # once, then the question goes to the speaker and the request to the registration offer.
    wrap_when_told: bool = False
    wrap_technician_told: bool = False
    # Offers to register the caller's wish for a person after the news, debt or outage
    # (`news_handover_offers_max`).
    handover_offers: int = 0
    # After the OUTAGE news the caller asked for a person: None | "asked" (the offer to register
    # is out) | "answered" (yes) | "declined" | "unanswered" (unclear past the cap).
    handover_offer: str | None = None
    handover_offer_unclear: int = 0
    handover_offer_explained: int = 0
    handover_offer_asked_turn: int = 0
    # A callback was agreed — the next reply is the callback goodbye.
    callback_goodbye_due: bool = False
    # The caller's secondary problems were asked about at the end.
    secondary_problems_asked: bool = False
    # A repeat call's note went onto this open ticket instead of a new one (D-12).
    appended_ticket_id: str | None = None
    # A disputed debt (D-11): None | "facts" (asking when/how/how much they paid) | "asked"
    # (the offer to register it is out) | "answered" (yes) | "declined" (a clear no) |
    # "unanswered" (unclear past `debt_offer_clarify_max`: nothing registered).
    debt_offer: str | None = None
    # The caller's payment as they told it — {"when", "how", "amount"}; the ticket carries it.
    debt_claim: dict[str, str] = Field(default_factory=dict)
    # The questions about it, one part at a time: how many times each was asked, the one that is
    # out, the caller's turn it was asked on, and the parts the caller does not remember.
    debt_part_asks: dict[str, int] = Field(default_factory=dict)
    debt_part_asked: str | None = None
    debt_part_asked_turn: int = 0
    debt_parts_unknown: list[str] = Field(default_factory=list)
    # The figures of the debt the caller asked for and heard ("amount", "last_payment"); the
    # context card gives the model no other (K11).
    debt_told: list[str] = Field(default_factory=list)
    # The caller's questions the agent could not answer — the responsible person answers them.
    debt_questions: list[str] = Field(default_factory=list)
    debt_offer_unclear: int = 0
    # Questions explained / details noted while the offer stands (`debt_offer_explain_max`).
    debt_offer_explained: int = 0
    # The caller's turn (`len(intake.heard_utterances)`) when the offer was asked: the answer is
    # read only on the turn right after it.
    debt_offer_asked_turn: int = 0
    # Why a call ended before the caller was identified ("stuck", "not_a_customer") —
    # the contact record's unidentified_reason (D-14).
    unidentified_reason: str | None = None


class VoiceState(BaseModel):
    """What the voice layer learned between turns (duplex hearing, barge-in, analyst)."""

    # The analyst's TONE signals for the next reply (off_topic, frustration) — the
    # deciding ones are applied when they arrive, never carried here.
    analyst_signals: list[dict[str, Any]] | None = None
    # This call has a background window (a voice transport): the analyst reads there and
    # no reply waits for it (F-24).
    background_reads: bool = False
    # After a barge-in: the reply tail the caller did not hear / an unheard question.
    undelivered_tail: str | None = None
    unheard_question: str | None = None
    # Required words (Say.required) the last reply carried — the delivery report checks them.
    required_said: list[str] = Field(default_factory=list)
    # Required words a barge-in cut off: the next reply says them first (PERZIURA §6 I-1).
    owed: list[str] = Field(default_factory=list)
    # Required sentences said again (one entry per repeat) — after `required_redeliver_max`
    # repeats they are not owed again (F1: no endless loop).
    redelivered: list[str] = Field(default_factory=list)
    # The owed words the engine has just said before an LLM reply — the narrator must not
    # say them a second time in its own words (F2). One-shot, read by the context card.
    just_said: str | None = None


class TurnDirectives(BaseModel):
    """Narrator directives composed this turn, consumed by the facts block."""

    evidence: dict[str, Any] | None = None
    findings: dict[str, Any] | None = None
    recap: dict[str, Any] | None = None
    ident: dict[str, Any] | None = None
    ticket: dict[str, Any] | None = None
    # Ką linija rodo PO veiksmo — kad patikra pirma pasakytų, ką pamatė, ir tik tada klaustų.
    proof: dict[str, Any] | None = None
    # Klientas tai jau užsiminė, bet klausimas per svarbus, kad eitume iš spėjimo — patikslinam.
    recheck: dict[str, Any] | None = None
    # Kas padaryta ir ką išsiaiškinom — išvada prieš registraciją ar prieš pabaigą.
    summary: dict[str, Any] | None = None
    # Ko nepavyksta išsiaiškinti — ir dar vienas šansas prieš registraciją.
    last_chance: dict[str, Any] | None = None


class TurnScratch(BaseModel):
    """Per-invocation scratchpad — replaced every turn, never history."""

    user_input: str | None = None
    # What the caller said beside the answer (`understanding/aside.py`): {kind, value, quote}.
    # `user_input` holds the words that answer, "" when nothing else was said.
    asides: list[dict[str, Any]] = Field(default_factory=list)
    asides_told: bool = False
    # „Atėjau": the step it stopped at is said again, after „Puiku, tęsiame."
    came_back: bool = False
    # The sentence as said, when `asides` left it: the history keeps it.
    whole_sentence: str | None = None
    reply: str | None = None
    side_topic_active: bool = False
    # The caller answered AND asked in one breath while the Case planned its step: the step
    # stays, and the question gets one short answer first (wave 9, T2).
    also_asked: bool = False
    # This utterance answered an IDENTIFICATION question (the holder clarification): it is not
    # an answer to whatever the Case was waiting for (live 2026-10-09: „Taip, kitas šeimos nario
    # vardu" was taken as „yes, I can reach the router").
    ident_answer: bool = False
    # This utterance answered the contradiction question (D-05): the Case's step and the
    # context reads of other pending facts do not take these words.
    contradiction_answer: bool = False
    # The fact it was about: `settled_fact` when they said how it is, `unsettled_fact` when that
    # stayed unclear and the fact is asked again from the start.
    settled_fact: str | None = None
    unsettled_fact: str | None = None
    active_node: str | None = None  # which graph node is running (trace/debug)
    # A background telemetry read that finished between turns (folded in at turn start).
    bg_diagnosis: str | None = None
    # The analyst's background read that finished between turns (voice), applied by
    # the perceive node to the checkpointed state (review finding C).
    analyst_signals: list[dict[str, Any]] | None = None
    # Identification notes for this turn's facts block.
    address_lookup_note: str | None = None
    # The identify phase's card and goal for the speaker (D-23): when set, it is the card.
    identify_goal: list[str] | None = None
    db_address_note: str | None = None
    # This utterance's address reading: {"house", "apartment", "street", "anchored"}.
    address_reading: dict[str, Any] | None = None
    # The address heard so far names one contract (the registry check this turn).
    address_found: bool = False
    reopen_note: bool = False
    # What this utterance sounded like (a problem label) — decide commits or files it.
    problem_reading: str | None = None
    # The turn says something is wrong: only then is another service named in it a second problem.
    fault_named: bool = False
    # Who the caller said they are, when the holder clarification is out ("family"…).
    caller_relation_reading: str | None = None
    # Whose contract the call is about, said unasked ("family" / "helper"; "" — taken back).
    stated_relation_reading: str | None = None
    # Perception of this turn: the understand pass and the step classifier.
    understanding: dict[str, Any] | None = None
    # The same reading in its own shape (wave 2a): source, turn type, facts + quotes.
    perception: dict[str, Any] | None = None
    perception_step: dict[str, Any] | None = None
    # D-29: the understanding layer's reading of the question that was out (a `Reading` dump).
    reading: dict[str, Any] | None = None
    # D-29: the readings of the free turns (`understanding/rules/free.py`), by question id — kept
    # apart from `reading`, which belongs to the question that was out.
    free_readings: dict[str, dict[str, Any]] = Field(default_factory=dict)
    # Atsakymas, kurį perskaitė modelis VIDUTINIU pasitikėjimu: užskaitom, bet atsakyme
    # pakeliui patvirtinam, kad klientas galėtų pataisyti („Supratau — lemputės nedega.").
    confirm_reading: str | None = None
    # L2: faktas, kurį klientas ką tik pasakė, jo reikšmės žodžiais („lemputės nedega") — kad
    # parašytas atsakymas galėtų jį patvirtinti be modelio.
    heard_said: str | None = None
    # The fact the Case counted as asked while planning this turn (`case.asks`): taken back when
    # another rule takes the turn (a goodbye), so the question still has its asks left.
    asked_fact: str | None = None
    # The clarifying ladder before this turn moved it ({clarify, confirming}).
    ladder_heard: dict[str, Any] | None = None
    # The evidence key the caller reported as done this turn.
    done_report_key: str | None = None
    # How the caller met the question that was out (perception, 2026-11-06): answered | doing |
    # asks_back | pushback | not_now | refuses | off_topic. The VALUE of an answer is never
    # here — it is a fact; this says only what the caller did with the question.
    reply_status: str | None = None
    # Facts the caller gave this turn that the engine says back („Supratau, Wi-Fi įjungtas"):
    # said out of turn, a correction, or several at once — never a plain yes to the question.
    said_back: list[str] = Field(default_factory=list)
    directives: TurnDirectives = Field(default_factory=TurnDirectives)
    # The caller asked an off-script question during the contact dialogue.
    ticket_offscript_question: bool = False
    # The debt figures that question asked for, said by the engine before the question again.
    ticket_debt_figures: str | None = None
    # Repeat-guard progress snapshot taken at the start of the turn.
    progress_key_at_start: list[Any] | None = None
    # The turn-head family that owned the head this turn (decide/rules/head.py).
    head_owner: str | None = None
    # A tool that did not answer this turn, as its manifest describes the fallback
    # (wave 2c-4). Set by the gateway, consumed ONCE by decide/rules/tools.py.
    tool_failure: dict[str, Any] | None = None
    # The same failure after decide handled it — what the card tells the narrator to say.
    tool_trouble: dict[str, Any] | None = None
    # The TurnPlan decide produced; execute and narrate carry it out.
    plan: dict[str, Any] | None = None
    # How many times this turn went back to decide after an action (redecide loop).
    plan_hops: int = 0
    # The words the plan's action composed (e.g. the ticket dialogue's first question).
    action_text: str | None = None
    # The question this decide pass puts to the caller (D-31): it becomes `dialog.asked` once
    # the reply is spoken.
    asking: AskedQuestion | None = None
    # A goodbye only the model heard, in the middle of a fix: our question is said again.
    goodbye_unsure: bool = False
    # A bare „taip" over a question the caller never heard: it is said again, nothing reads them.
    unheard_answer: bool = False
    # The reply ended before its question („cut" / „dropped", `AskedQuestion.unheard`).
    question_unsaid: str | None = None
    # The Case owns this turn's answer (D-31): set when the turn is perceived.
    case_owns: bool | None = None
    # The asked layer question that was out when the caller spoke (D-31).
    asked_out: str | None = None
    # The caller's last word on reaching the router says they can now (#126): read in perceive,
    # acted on by the Case's „Kada galėsite?" follow-up.
    can_now: bool = False
    # What the caller said about the fault while another question owned the turn (D-31): the
    # owner may still hand it to the Case this turn (`perceive.evidence.adopt_overheard`).
    overheard: dict[str, Any] | None = None
    # The caller is still doing the step („Taip, palaukit, tikrinu"): what this turn says about
    # it is held as heard, not written as the answer (#139, #151, contract 6.4). `step_held`:
    # the facts are held; `step_doing`: and the reply is only „Gerai, palauksiu." (not for a
    # question, which is answered).
    step_held: bool = False
    step_doing: bool = False
    # The caller took back what they said („dega… ai ne, čia televizorius") and gave nothing in
    # its place: the turn answers nothing, and none of it is kept.
    taken_back: bool = False
    # A fact that would take a one-way step, held by the guard (`understanding/guard.py`):
    # {"fact", "value", "why"}. The Case asks about it once.
    held_fact: dict[str, Any] | None = None
    # This turn answered „meistrą ar pabandome kartu?": a bare „taip" in it is no result.
    answers_offer: bool = False
    # The engine's own action ran this turn and the turn went on to the check (#152):
    # {"module", "device"} — the check says it in written words („Pririšau…").
    action_done: dict[str, Any] | None = None
    # Did the Case's tool action answer with success in this turn (tool name -> ok).
    tool_ok: dict[str, bool] = Field(default_factory=dict)
    # The words of the last action in this turn that had any („pririšiu, sekundėlę"): said
    # when the hop budget ends the turn at a later, silent action.
    action_say: dict[str, Any] | None = None


# The persisted groups, in declaration order (everything but the turn scratch).
STATE_GROUPS: tuple[str, ...] = (
    "messages",
    "identity",
    "intake",
    "diagnosis",
    "resolution",
    "ticket",
    "dialog",
    "closing",
    "voice",
)


class CaseState(BaseModel):
    """The diagnosis as the call carries it (wave 3): what the facts are, which fault the
    cards settled on, and how far its solution has run.

    It replaces `resolution.procedure` (a verdict plus a pointer into a pack's steps) —
    and, unlike it, the facts themselves are the state, so a new fact can reopen the case
    instead of "doubting" a single hypothesis.
    """

    # The fact ledger the cards reason over: telemetry readings and what the caller said.
    facts: dict[str, str] = Field(default_factory=dict)
    # Facts we tried to get and could not (an unanswered question, a probe that is down):
    # never asked twice, so a call cannot loop on a dead end.
    unavailable: list[str] = Field(default_factory=list)
    # Facts the CALLER told us, as opposed to the ones a probe filled in. The distinction
    # decides whether a question may be passed over: `check_lights` waits for `wan_link`,
    # which the line also produces, and on 2026-09-30 that skipped the whole lights / power
    # conversation — the agent never established that the router was alive (wave 6).
    said: list[str] = Field(default_factory=list)
    # Facts the engine worked out from another answer (a module's `answered_when`): recorded
    # as the caller's, yet not a choice they made — a summary never says they chose them.
    derived: list[str] = Field(default_factory=list)
    # The card just dropped ({fault, how: did_not_help | ruled_out}): the next narration says
    # it before the new direction (contract §2.5), then clears it.
    dropped: dict[str, str] | None = None
    # The fault whose solution is running, and where in it.
    fault: str | None = None
    solution: int | None = None
    step: int = 0
    # How many times each step's own words went out. A step that keeps being re-said is a
    # step that is not working: after the limit the card's `on_fail` runs, and failing that,
    # a technician — live 2026-09-28 the same reboot instruction went out six times (wave 6).
    repeats: dict[str, int] = Field(default_factory=dict)
    # How many times each step has been attempted (a retry is declared by the card).
    attempts: dict[str, int] = Field(default_factory=dict)
    # The step is waiting for this fact before the solution may move on.
    awaiting: str | None = None
    # Faults whose solution ran and did not work: never started again, so a card that
    # still matches cannot send the caller round the same fix twice.
    spent: list[str] = Field(default_factory=list)
    # DEMO: the tool that reflects the caller's physical action, due before the next read.
    reflect: str | None = None
    # A verification is out and its probe has not answered yet: until it does, the step is
    # WAITING. Judging the previous reading told a caller whose internet was already back to
    # power-cycle the router again (live probe, S6).
    awaiting_probe: bool = False
    # How many times this step's tool had run when the step was entered. A step is finished
    # when its tool has actually RUN — not when it was planned: a plan can be overridden by
    # a scripted reply, and the engine then walked past a bind that never happened.
    act_count: int = 0
    # Faults whose finding has been COMPUTED: it is worked out once.
    announced: list[str] = Field(default_factory=list)
    # The finding waiting to be said. A turn that the identification or the ticket dialogue
    # owns does not carry the Case's directive, and the finding used to die there: the caller
    # heard "telefonu neišspręsime" with no word of WHAT we found (live 2026-09-23). It waits
    # here until a reply actually carries it.
    finding: dict[str, str] | None = None
    # The step whose instruction has already gone out. Repeating it at a caller who just
    # said "gerai" is how an agent stops sounding like a person.
    delivered: int | None = None
    # The turn in which the caller's words last moved the solution. One utterance moves it
    # ONE step: the redecide loop re-reads the same words on every hop, and three hops once
    # walked past an instruction that was never given.
    moved_on_turn: int | None = None
    # How many times the "when you are back" agreement has been asked. Asking a third time is
    # pressure, not politeness: the caller has been told, and the call ends warmly.
    homework_asks: int = 0
    # The TURNS on which each fact was asked of the caller. Past the limit the fact counts as
    # unavailable: a caller who answers something else twice is not going to answer this, and
    # the honest move is to carry on without it (eval X — the same question four times). Turns,
    # not a counter: the redecide loop plans the same turn more than once.
    asks: dict[str, list[int]] = Field(default_factory=dict)
    # Facts nobody could tell us, carried forward by the card's `assume`. Kept apart from the
    # answers so the caller hears "we could not check this, we are assuming X" and the ticket
    # says the same — an assumption is never dressed up as an answer.
    assumed: dict[str, str] = Field(default_factory=dict)
    # Which step of a written procedure (`guide`) the call is on. The card names the document;
    # the engine walks it one step per turn, so this is the engine's own position (wave 4b).
    guide_step: int = 0
    # Which written step has actually been SAID. A caller's "taip, padariau" cannot finish a
    # step they never heard: the first step of the WAN procedure was skipped exactly so
    # (2026-09-23), because "taip, esu prie routerio" read as a done-report.
    guide_said: int = -1
    step_said: int = -1
    # What the last step mark replaced ({turn, step, guide, words, asked}): a reply cut before
    # the caller heard it gives the marks back (`execute/step.unsay_unheard_step`).
    said_mark: dict[str, Any] | None = None

    @property
    def in_progress(self) -> bool:
        """Ar ŠIUO METU vyksta gedimo sprendimas.

        v1 to klausdavo per `resolution.procedure`, o v2 Case jo nebepildo — todėl atsisveikinimo
        sargas ir telefono padėjimo tinklas 2026-09-30 nematė, kad skambutis dar viduryje:
        klientas atsisveikino, kai kortelė jau buvo pasakiusi „routeris sugedęs", ir skambutis
        baigėsi BE TIKETO (wave 6).
        """
        return bool(self.fault) and self.solution is not None

    # Kuris kortelės žingsnis iš tikrųjų NUSKAMBĖJO. Planas gali būti sudarytas ir neatsakytas —
    # tą ėjimą paėmus identifikacijai ar tiketui — o jo skaitytuvai tada perskaito visai kito
    # klausimo atsakymą: gyvai 2026-09-30 „Ne, tai mano vardu…" tapo `lights=off`, lempučių
    # klausimas praleistas kaip " jau atsakytas" ir agentas nušoko prie maitinimo (wave 6).
    # The modules that actually RAN in this call, in order. It answers two questions nothing
    # else could: has the phone work been done before a technician is sent (`only_after`), and
    # what does the technician need to know we already tried.
    did: list[str] = Field(default_factory=list)
    # A step the caller says was done before it was asked for: {fault, module, how}; how =
    # checking (the line is read), told (it showed nothing, they heard so), insisted.
    claimed: dict[str, str] | None = None
    # The step a „palaukit, darau" was said to: „jau perkroviau" after it is that step, done.
    waited_at: str | None = None
    # TUŠTI ėjimai iš eilės: klientas nei pridėjo informacijos, nei pasakė, kad daro. Andrius
    # (2026-10-05): *„skaičiuoti ėjimus neteisinga — vienam klientui routeriui perkrauti užtenka
    # vieno sakinio, kitam reikia dešimties klausimų, ir tai ne ciklas, o darbas. Klausimas, kaip
    # nepapulti į ciklą."* Tad skaičiuojam ne ėjimus, o TUŠČIUS ėjimus: viskas, kas ką nors
    # pridėjo (naujas faktas, kliento klausimas, „einu, darau", naujas sakinys), skaitliuką
    # nulina. Tyla čia neįeina — ji turi savo kelią (8 banga).
    stall: int = 0
    # Kiek ėjimų jau laukiam ŠIO žingsnio (ir kai klientas dirba, ir kai ne) — iš to statoma
    # agento repertuaro eilė: perfrazuoti -> mažiausia dalis -> kaip rasti + kodėl to reikia.
    waits: int = 0
    # Kiek kartų į tylą jau reagavom. Tyla nėra tuščias ėjimas: reikia suprasti, KODĖL klientas
    # tyli (nežino, ką pasakyti; nesuprato; dar ieško), tad pasitiksliname ir paaiškiname, kodėl
    # to reikia — kaip identifikacijoje (Andrius, 2026-10-05).
    silence_asks: int = 0
    # „Dar darau" turns in a row on this step, each answered „Gerai, palauksiu."; capped by
    # `step_doing_max`, reset by any other turn and by the next step.
    doing_turns: int = 0
    # What the line showed when an instruction was first given, for the facts the next engine
    # action needs (`requires`): {"step", "facts"}. A change the line shows later means the
    # caller did it (#150). Read only for the step it was taken on.
    line_at: dict[str, Any] | None = None
    # The fix step that was said and done („fault.solution.step"): the check after it runs
    # even when the fix changed what the check's `run_when` reads (#154).
    fix_said: str | None = None
    # Kuriems žingsniams „dar vienas šansas" jau duotas (vienam žingsniui vieną kartą).
    chances: dict[str, bool] = Field(default_factory=dict)
    # Kas IŠ TIKRŲJŲ buvo padaryta (ne pereita). `did` turi platesnę reikšmę — „įvykdyta ar
    # bent bandyta" — ir ja laikosi `escalate.only_after`, todėl į jį įrašomi ir praleisti bei
    # pasiduoti žingsniai. Išvada klientui ir tiketas meistrui privalo turėti tik darbus: gyvai
    # 2026-10-02 klientas kompiuterio neturėjo, tiltas buvo praleistas, o tikete rašė
    # „prijungėm kompiuterį, pririšom, perkrovėm prievadą" (7e banga).
    worked: list[str] = Field(default_factory=list)
    # The steps that actually ran, as `module:device` (stage 4, 2026-11-11): when the branch is
    # chosen again mid-fix, what was already done is not asked of the caller a second time.
    done_steps: list[str] = Field(default_factory=list)
    # How many times each card's branch was chosen again (stage 4): at most twice, then a new
    # fact is only recorded — the case cannot go round in circles.
    rebranched: dict[str, int] = Field(default_factory=dict)
    # The step skipped as already done after a rebranch: its own check is skipped with it.
    skipped_done: int = -1
    # Ar išvada („padarėm tai ir tai, todėl registruojam") jau pasakyta. Andrius (2026-10-02):
    # *„klientas atsimins galutinį pokalbį — svarbi informacija, ką agentas padėjo ir ko
    # nepadarė."* Ji sakoma VIENĄ kartą, savo ėjimu, prieš registraciją.
    summarised: bool = False
    # Why the fault happened, when a fix check found it (a phrase key; v3 stage 4).
    cause: str | None = None
    # A reading only the MODEL made (no word of the caller's backs it), parked until the caller
    # confirms it: {step, fact, value, turn}; fact None = „did you do it?" (Andrius,
    # 2026-10-12: patikslinti visada geriau nei spėti).
    confirming: dict[str, Any] | None = None
    # The branch („fault.solution") whose „veikia" said before the check was already asked about.
    guard_asked: str = ""
    # The clarifying ladder of the question that is out (`decide/rules/clarify.py`): {key,
    # question, rung, shown, value, reminded, seen, rounds, turn}.
    clarify: dict[str, Any] | None = None
    # What the ladder ended without, question -> „ar internetas jums dabar veikia": said to the
    # caller, written on the ticket.
    not_clear: dict[str, str] = Field(default_factory=dict)
    # The registration offer in the middle of a fix: unclear answers and questions to it so far.
    offer_unclear: int = 0
    offer_explained: int = 0
    # The analyst saw the fix going round in circles on this step (v3 D): one unclear turn for
    # the clarifying ladder.
    dead_end_step: int = -1
    # The analyst heard the caller would rather have a technician: None | "due" | "asked" —
    # the engine asks before it registers.
    technician_offer: str | None = None
    # Step refusals (2026-10-14): how often each step was declined, and the steps given up on —
    # {module, fact, how: wont|cant} — for the conclusion and the ticket.
    refused: dict[str, int] = Field(default_factory=dict)
    declined: list[dict[str, Any]] = Field(default_factory=list)
    # Pati išvada. Ji NEIŠTRINAMA ją pasakius, nes turi antrą adresatą: tą patį sąrašą gauna ir
    # tiketas — meistras turi matyti, kas buvo ir kas padaryta (Andrius, 2026-10-02: *„tuomet
    # tiketai bus informatyvūs ir meistrams bus aiškiau, kas ten įvyko"*).
    summary: dict[str, str] | None = None
    # Ar išvada jau NUSKAMBĖJO klientui (sakoma vieną kartą; duomenys lieka tiketui).
    summary_said: bool = False
    # The step is being retried, so the card's `on_fail` call is what runs — a retry that
    # repeats the identical instruction teaches the caller nothing.
    retrying: bool = False
    # What the caller said WITH their own doubt („lyg ir įjungtas", „turbūt dega"):
    # {fact: {value, quote, turn}}. Remembered, never written as a fact — it may not skip a check
    # or close the call; when its step comes, the caller is asked to LOOK (Andrius, 2026-11-06).
    hedged: dict[str, dict[str, Any]] = Field(default_factory=dict)
    # The step on the caller's own device asked again because of their doubt (the ladder's `key`):
    # what they say next is taken.
    doubt_asked: str | None = None


class ToolsState(BaseModel):
    """What the guards in knowledge/tools/*.yaml count: how often each tool ran in THIS
    call and when it last ran. Persisted with the call, so a checkpoint resume cannot
    hand the caller a second port reset."""

    calls: dict[str, int] = Field(default_factory=dict)
    last_at: dict[str, float] = Field(default_factory=dict)  # epoch seconds


class Note(BaseModel):
    """Something the caller said, kept with their words until it is confirmed (D-23)."""

    phase: str  # the phase it was heard in: "intake" | "identify" | …
    kind: str  # "address" | "name" | "problem"
    part: str | None = None  # for an address: "city" | "street" | "house" | "apartment"
    value: str
    quote: str = ""
    turn: int = 0
    status: str = "heard"  # "heard" | "confirmed" | "rejected"


class NotesState(BaseModel):
    """The call's notes: everything said, in any phase, before it is used (D-23)."""

    items: list[Note] = Field(default_factory=list)


class IdentifyState(BaseModel):
    """The identify phase, which owns its goal (D-23)."""

    # The phase has taken the call (a problem or an address part was heard).
    active: bool = False
    # The registry's last per-part answer (`resolve_address` resolution) and success.
    resolution: dict[str, Any] = Field(default_factory=dict)
    found_customer: str | None = None
    # The question out and what an answer to it is read against:
    # {"step", "part", "value", "choices"}.
    asked: dict[str, Any] = Field(default_factory=dict)
    # Parts echoed in the last question: not corrected in the answer = confirmed.
    echoed: list[str] = Field(default_factory=list)
    # How often each step was asked — the next ask uses other words.
    asks: dict[str, int] = Field(default_factory=dict)
    # Turns in a row that brought no new or confirmed part (the safety cap counts these).
    stale_turns: int = 0
    refusals: int = 0
    # The street was not found where the caller is: look only in that locality, looser.
    narrow_street: bool = False
    # The registry streets the caller's spelled letters fit, offered as a choice.
    spelled_choices: list[str] = Field(default_factory=list)
    # A locality the registry derived from the street (not said): it goes with that street.
    derived_city: str | None = None
    # The phase gave up: the contact record asks for a callback (variant A).
    gave_up: bool = False
    # The address on offer came from the caller's account code, not from their number.
    code_offer: bool = False
    # Account codes heard that are not in the database.
    code_misses: int = 0
    # Turns in a row the caller gave address parts and nothing new came of them.
    fruitless_values: int = 0
    # The whole address was asked again (once per call).
    address_again_done: bool = False
    # The address path is spent: the code was asked because the address led nowhere, and
    # nothing new came of it since. Only then does a missing code end the call.
    address_spent: bool = False
    # Per street: the house numbers the registry did not have, and how often a house was
    # asked again there.
    houses_missed: dict[str, list[str]] = Field(default_factory=dict)
    house_again_asks: dict[str, int] = Field(default_factory=dict)
    # The caller said the service does not fail at the address their account code holds: the
    # code was found, so the honest end never says it was not.
    code_declined: bool = False
    # The read-back repeated only in part, without a yes („Dainų 5" to „Dainų g. 5, butas 5"):
    # the next read-back asks the part left out ({"said": …, "missing": …}).
    missing: dict[str, str] = Field(default_factory=dict)
    # The house and flat the registry found in another reading of the caller's digits („5 5" →
    # house 5, flat 5): while the slots still hold them, the read-back names both.
    other_reading: dict[str, str] = Field(default_factory=dict)
    # Other readings read back and not taken („Ar … 12 namas, 5 butas?" — „Ne"): never offered
    # again, so the caller hears that the house they said is not found ([house, flat]).
    refused_readings: list[list[str]] = Field(default_factory=list)


class GraphState(BaseModel):
    """The single source of truth for a call, checkpointable end-to-end."""

    # dict[str, Any], not dict[str, str]: assistant tool-call messages carry a
    # `tool_calls` LIST (live 2026-08-13: the narrow type poisoned the checkpoint).
    messages: list[dict[str, Any]] = Field(default_factory=list)
    identity: IdentityState = Field(default_factory=IdentityState)
    intake: IntakeState = Field(default_factory=IntakeState)
    diagnosis: DiagnosisState = Field(default_factory=DiagnosisState)
    resolution: ResolutionState = Field(default_factory=ResolutionState)
    ticket: TicketState = Field(default_factory=TicketState)
    dialog: DialogState = Field(default_factory=DialogState)
    closing: ClosingState = Field(default_factory=ClosingState)
    voice: VoiceState = Field(default_factory=VoiceState)
    case: CaseState = Field(default_factory=CaseState)
    tools: ToolsState = Field(default_factory=ToolsState)
    notes: NotesState = Field(default_factory=NotesState)
    identify: IdentifyState = Field(default_factory=IdentifyState)
    turn: TurnScratch = Field(default_factory=TurnScratch)
