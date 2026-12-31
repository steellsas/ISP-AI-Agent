# Architecture Decisions — single-engine refactor

> Agreed 2026-09-14 by the project owner (Andrius) in a design discussion.
> This file is the **"why"** behind [REFACTORING_PLAN.md](archive/refactoring/REFACTORING_PLAN.md).
> Every milestone file references decisions by id (`D-xx`). If a milestone
> seems to contradict a decision here, the decision wins — stop and ask the owner.

Format per decision: **Context** (the problem) → **Decision** → **Rejected** (alternatives
considered) → **Consequences** (what it forces in code).

---

## Part A — Engine architecture

### D-01 · LangGraph is the only engine; `ReactAgent` is removed

- **Context.** Two state holders exist: `ReactAgent` (`agent/react_agent.py`) owns the real
  state (`AgentState` + ~60 private `_flags`) and the LLM loop; the LangGraph v2 graph
  (`agent/graph_v2/`) is an orchestration shell whose `GraphState` is a copy refreshed by
  `runtime.sync_updates` after each node. Nothing reads state back from the checkpoint.
  Nodes call `engine.*` and touch private attributes, so nodes cannot be tested alone and
  "why did the agent do X" has no single answer.
- **Decision.** `GraphState` is the single source of truth. Nodes are functions
  `(state, runtime) -> partial update`. `ReactAgent`, `agent/graph.py`, `agent/state.py`
  and the `AGENT_ENGINE=graph|legacy` rollback paths are deleted.
- **Rejected.** Keeping `ReactAgent` as a facade (keeps dual state); keeping legacy engines
  for parity comparison (owner: delete).
- **Consequences.** Persistent flags become named `GraphState` fields, per-turn flags go to
  `TurnScratch`, live objects (LLM client, tools, tracer, config) go to runtime context —
  never into state. Parity testing against the old engine disappears → a replay/eval safety
  net must exist first (D-20).

### D-02 · One decision per turn: `TurnPlan` ("decide → act → speak")

- **Context.** Today decisions are scattered: pre-turn guards, solver, walker guard chain,
  and even the narrator (stuck backstop, scripted identification, wait-ack, speculation).
- **Decision.** Each turn runs `perceive → decide → execute → speak`. `decide` emits one
  `TurnPlan` object: **who owns the turn**, **which action** (tool / procedure step / none),
  **what to say** (see D-15), plus hypothesis status and the awaited answer.
  The narrator/speaker never decides.
- **Rejected.** Turning each of the ~15 guards into a graph edge (unreadable graph).
- **Consequences.** The guard chain becomes an ordered, pure `plan_turn` policy inside
  `decide`; `TurnPlan` is traced and shown in the dashboard (D-21). `decide` is unit-tested
  without LLM wording: "these facts in → this plan out".

### D-03 · One driver: solver + procedures

- **Context.** Packs choose a driver (`vairuotojas: solveris|walker`): 4 packs solver,
  2 packs walker. Two mental models, hard to explain and document.
- **Decision.** `decide` (the solver) is the only driver. The former walker becomes a
  **procedure runner**: when `decide` selects a phone-solvable solution, the procedure walks
  its steps deterministically; new evidence hands control back to `decide`, which may stop
  the procedure and change the hypothesis (under D-05).
- **Rejected.** Walker everywhere (an executor, not an engineer; needs a tree per branch);
  keeping both drivers.
- **Consequences.** `meta.vairuotojas` disappears from packs. Walker-only packs
  (`crc_errors`, `link_down_local`) get `evidence`/`decisions` blocks so `decide` can drive them.

### D-04 · Closed action set — no improvisation

- **Context.** The old roadmap described the LLM solver as "filling gaps". Owner: the agent
  solves only what it knows.
- **Decision.** `decide` may choose only: actions/solutions/procedures declared in knowledge
  files, plus the standard set `ask`, `inform`, `register_ticket`, `append_ticket`, `close`.
  The gate rejects anything else. No knowledge for a fault → ticket "unclear fault".
- **Consequences.** Solver output schema is an enum of known action ids; gate validates
  membership, consent (D-16) and policies (D-17).

### D-05 · Hypothesis stability

- **Context.** An engineer does not jump between hypotheses on one ambiguous remark.
- **Decision.** Explicit state machine per hypothesis:
  `ACTIVE → DOUBT → CONFIRMING → CHANGED | ACTIVE`.
  A contradiction (telemetry recheck, client statement, analyst signal) only moves to
  `DOUBT`. The agent then asks a confirmation question **quoting what the client said
  earlier** ("You said the WAN light was on — is it off now?"). Only a confirmed
  contradiction changes the hypothesis. Only `decide` changes it.
- **Consequences.** State keeps: active hypothesis + reason, status, the contradiction,
  what the client said before (quote), awaited answer, current procedure step. When the
  client drifts, the agent answers briefly and **returns to the point** (anchor).
- **Status (`4db2729`).** The state machine was replaced by the Case (candidate cards as a
  function of facts); `decide/hypothesis.py` keeps only one open contradiction. The
  principle that one ambiguous remark does not change the hypothesis stands, but it is held
  where a fact gets in (telemetry ownership, quote grounding, hedged and uncorroborated
  facts, the conflict question): an accepted fact that rules the active card out drops it at
  once. One rule says whether the caller explained a changed value
  (`understanding/change.py`, asked by `ledger.record_client`): a correction, an answer and a
  change of state are taken; an unexplained change that matters to the cards is asked about
  once.

### D-06 · Quiet context analyst = signals for `decide`

- **Context.** `agent/analyst.py` reads the whole conversation in a background thread
  (voice path only) and only shapes the narrator's wording.
- **Decision.** The analyst becomes part of the graph flow (text and voice), reads the full
  conversation and emits **signals**: contradiction with earlier statement, question already
  answered earlier, secondary problem mentioned, drifting off-topic, frustration.
  It never writes facts, never changes the hypothesis, never talks to the client. A signal
  can at most move the hypothesis to `DOUBT` (D-05).
- **Rejected.** Advisory-to-narrator only (too little); analyst writes facts (a background
  LLM error would become a "fact").
- **Consequences.** It may still run asynchronously for latency, but its output is a typed
  `signals` list in state consumed by the next `decide`.

---

## Part B — Facts, telemetry, identification

### D-07 · Telemetry beats client words — within its visible segment

- **Context.** Clients describe symptoms imprecisely; telemetry shows facts about the line.
- **Decision.** Telemetry is authoritative for what it sees (provider side → switch → port →
  line → router presence/traffic). The client is authoritative beyond the router
  (Wi-Fi, devices, cabling in the flat) and in time (intermittent problems, "yesterday
  evening"). Conflicts in telemetry's segment → telemetry wins, the agent clarifies gently.
- **Consequences.** Ledger rules keep "telemetry beats words"; docs state the boundary.

### D-08 · Telemetry early, in two levels, as one tool

- **Decision.** Right after confirmed identification:
  **level 1** (any intent): billing suspension, area outage, node/switch state, **open tickets**;
  **level 2** (per stated service problem): port/line/MAC/CRC/traffic.
  Missing information is asked afterwards — only what telemetry cannot know.
  Telemetry is one tool with modes `snapshot` (first picture) and `recheck` (verify a
  procedure step). Only `execute` calls it; results land in state as timestamped facts.
- **Consequences.** Today's scattered calls (`preflight_phone`, background diagnosis in
  `session.py`, `ensure_diagnosed`, walker rechecks) converge into this tool.

### D-09 · Identification gate

- **Context.** A phone number maps to an address, but the caller may call about another
  address; revealing account data to an unverified caller is a data leak.
- **Decision.** Before confirmed identification: listen to the problem and store it
  (intake), phone lookup yields only a **candidate**; **no telemetry, billing or account
  statements**. After confirmation: level-1 checks immediately, and do not re-ask what the
  client already said.
- **Exception handling for mass outages (option 2).** With a phone candidate the outage check
  may run **silently in the background**; nothing is said until identity is confirmed; then it
  is announced immediately. If the candidate is not confirmed, the result is discarded.
- **Consequences.** Current `PROACTIVE OUTAGE` behaviour
  (`narrator_flow.py` ~L517, `identification_flow.preflight_phone`) violates the gate and is
  changed. The outage contact is recorded against the confirmed customer/address.

### D-10 · Service profile comes from the customer's CRM plans

- **Decision.** After identification the agent loads a **service profile** (internet / TV /
  phone, and technology) from CRM plans. `decide` uses it: complaint about a service the
  client does not have → inform; dependency between problems; which telemetry to check.
  Dependency rules (e.g. IPTV depends on internet) are **knowledge in a file**, not code.
- **Consequences / data gap.** Demo DB `service_plans.service_type` has only
  `internet|tv|phone|bundle` — no technology (IPTV vs cable) and `bundle` hides its parts.
  A technology field is required (demo schema now; mandatory CRM field in integration docs).

---

## Part C — Call handling policies

### D-11 · Call intents catalog with policies

- **Decision.** Every call is classified into an intent from a catalog file (moved out of
  `faults.yaml`). Policies:

  | Policy | Behaviour |
  |---|---|
  | `solve` | identify → telemetry → decide → procedures (only if knowledge exists) |
  | `register` | identify → collect info → ticket with a **type** routed to the right department → "I registered your request, they will contact you" (billing, disconnection, service transfer/relocation, wishes) |
  | `answer` | identify → answer from data (ticket status, outage ETA, debt) |
  | `not_ours` | say we do not handle it (PC, other company) — no identification |
  | `chat` | warm reply + "how can I help?" |

  Known fault without knowledge → ticket "unclear fault". An identified customer can always
  get a ticket with a message.
- **Consequences / data gap.** Demo `tickets.ticket_type` lacks non-technical types; a
  ticket-type → department mapping belongs to integration docs.

### D-12 · Multiple problems in one call

- **Decision.** Dependent problems (IPTV over internet): fix the primary, then verify the
  dependent one recovered. Independent problems (TV on a separate cable): solve one after
  another. If a ticket is registered, **all** problems go into that one ticket.
  Repeat call with an **open ticket** → append to it (repeat call, what the client said:
  just checking / nobody came / new info) and tell the client its status. No duplicates.
- **Consequences.** New tool: append note to ticket. Open-ticket check is part of level-1.

### D-13 · Human handoff = ticket only

- **Decision.** No live transfer to an operator. Anything the agent cannot solve becomes a
  ticket and the client is told so.

### D-14 · Contact record for every call

- **Decision.** Every call produces a contact record via a **guaranteed finalizer at
  `AgentSession` level** (runs on hang-up, disconnect, error, TTL — not only on graph
  END). Fields: `customer_id` (nullable), `address_confirmed`, `intent`, `verdict`,
  `outage_id`, `outcome` (`resolved | informed_outage | informed_debt | ticket |
  ticket_appended | unidentified | abandoned | error`), `unidentified_reason`
  (`address_not_found | not_a_customer | caller_refused | hung_up | stuck |
  technical_error`), `needs_review` + `review_reason`, links to trace/audio.
  Outcome and reasons are derived deterministically from state, not by an LLM.
  Mass outage → contact record linked to the outage (complaint counter), **no ticket**.
  Unidentified calls → **no tickets**, only contact records for review.
  (D-28 c1 spells out the mass-fault case.)
  Review UI: the dashboard's „Peržiūra“ tab (T49).
- **Consequences.** Audio retention for unidentified calls must be configurable (privacy).

---

## Part D — Behaviour mechanisms (content is written later, the mechanism now)

### D-15 · `say` = phrase key or directive

`TurnPlan.say` is either `phrase: <key>` (mandatory wording from the locale file — debt,
outage ETA, ticket registration, AI disclosure) or `directive: <goal>` (the LLM formulates
as an IT engineer). The speaker node renders; it never decides.

### D-16 · Consent per system action

Each system action in knowledge declares `consent: required | not_required`
(e.g. MAC bind, port reset). The gate refuses a `required` action without recorded consent.

- **Status (`4db2729`).** Changed: there is no `consent` field and no consent check in the
  gate. Consent is asked in the dialogue where a card or rule offers something, and read by
  the `*_consent` detectors (`bridge_consent`, `ticket_consent`; `knowledge/detectors.yaml`).
  Not every system action has such an offer: the `foreign_mac` card binds the new device (`bind`)
  and flaps the port (`port_reset`) right after the caller's answers about the router and the
  cable, without asking for consent.

### D-17 · Policies and limits in files

Forbidden actions/topics live in `policies.yaml` (gate + speak directives). Numeric limits
(procedure retries, re-ask count, when to ticket, gate thresholds now in
`gate.py DEFAULT_POLICY`, turn caps) live in a config file, not Python.

### D-18 · Step roles, not step ids

Pack steps declare `role:` (e.g. `recheck`, `verify_restored`, `bind_device`). The engine
matches roles; no pack step id (`rh_check`, `crc_recheck`, `dr_pick_cable`, …) may appear
in Python. Goal: **a new fault = YAML + Markdown, zero Python.**

---

## Part E — Language, process, scope

### D-19 · English code, prompts, schema and docs; customer language via locales

- **Decision.** All code, identifiers, YAML schema keys, prompts and documentation are
  English. Everything the customer hears (phrases, question texts, few-shot examples) and
  language-specific vocabulary (triggers, answer synonyms like "jo"/"nepadėjo",
  end-of-speech words) lives in `locales/<lang>/`. The agent speaks Lithuanian now;
  EN/PL/RU are a later stage that must require **no engine change**.
- **Consequences.** Pack keys are renamed (e.g. `vairuotojas`, `patvirtinta_kai`,
  `sprendimai`), customer text moves to `locales/lt/`, prompts are rewritten in English with
  `{output_language}`. Docs are English now; the presentation is translated to Lithuanian later.

### D-20 · Safety net before deletion; delete as you go

- **Decision.** Work on branch `refactor/single-engine`. Before removing the old engine:
  eval scenarios for uncovered verdicts (`crc_errors`, `link_down_local`) and a recorded
  baseline of current v2 outcomes. After that, **unused code and obsolete tests are deleted
  immediately in the milestone that makes them obsolete** — no separate cleanup phase.
- **Consequences.** Each milestone ends green (pytest + eval) and with its dead code removed.

### D-21 · Checkpoints and dashboard

- Checkpoints are used for debugging, replay and the dashboard for now; resuming a call
  after a server crash is out of scope.
- `TurnPlan` and hypothesis status are emitted as trace events and rendered in the
  dashboard "brain" panel (useful for the demo).

### D-22 · Order of work

Refactor first, presentation preparation afterwards.

---

## Part F — Phases

### D-23 · A phase owns its goal (agreed 2026-12-01, task T09)

- **Context.** The phase is derived from ~55 flags after each turn (`phase.py`, shadow only);
  rules move phases. Identification rules are gated by `intake.anamnesis_asked` and
  `problem_type`, so an address said in the first sentence skips the engine ladder and the LLM
  runs identification through `identification.free_reply` with no goal (live call 2026-11-30,
  findings #105–#110). Limits count attempts (`address_resolve_failures_max`,
  `ident_max_empty_turns`) and close the call even while the caller is still giving new
  information. What the caller said outside "its" phase is lost.
- **Decision.** Every phase — **intake → identify → analysis → solution** — has a **goal**,
  **notes** (what we have / what is missing), **paths** to the goal and an **exit** when the paths
  are exhausted. The loop is *gather → analyse → decide*; what was understood imprecisely is
  clarified. A phase keeps the turn until its goal is reached: no free reply, no question from
  another phase.
  - **Notes.** Anything said in any phase (address, name, symptoms) is written down with the
    caller's quote and **confirmed before use** („Minėjote Dainų gatvę — ar dėl šio adreso
    skambinate?").
  - **Progress, not counts.** A new or confirmed piece of information resets the counters. Only a
    safety cap — many turns with no new information — ends a phase.
  - **Intake:** asks until the reason for the call is clear; if not → an "unclear fault" ticket
    with what was heard.
  - **Identify:** locality → street → house → apartment, driven by the resolver's per-part
    `resolution` status (not its `hint` text). A part found unambiguously in the registry is
    echoed in the next question (not corrected = confirmed); a guessed part (fuzzy, picked from
    candidates, taken from notes) gets its own „— ar teisingai?"; the whole address is confirmed
    before commit. On failure → **variant A**: the contact record (D-14) is marked
    `unidentified_reason=callback_requested` with the phone number, the address as heard and the
    problem, `needs_review`, and the caller hears a summary. It is not a ticket; D-14 stands.
  - **Analysis / solution:** walk every card path; a missing fact is tried with another question,
    another wording or telemetry. Giving up → a summary to the caller ("we checked X, could not
    learn Y, likely Z"). A technician is registered **only with the caller's consent**. When it
    is unclear what a technician should do → an automatic ticket with done / found / unclear,
    support calls back the next day.
- **Where the LLM helps the engine understand.** The LLM returns a **signal with a confidence
  and a quote**; the engine verifies it (registry, telemetry, card) and confirms it with the
  caller. The LLM never chooses an action, never invents a fact and never says account data.
  1. address parts from garbled dictation → candidates for the registry;
  2. the answer kind of a free reply (yes / no / new value / question / refusal / farewell) when
     the rules cannot tell;
  3. the reason for the call and symptoms from a long story (intake);
  4. out-of-phase facts for the notes (a name at the start, an address with the problem);
  5. noticing a misunderstanding ("I don't understand") → another wording;
  6. wording the question for the engine's goal and card.
  Identification uses 1, 2, 4 and 6.
- **Rejected.** A separate graph node per phase (the rule chain already carries one plan per
  turn); keeping LLM-led identification with a stricter prompt (the engine still would not own
  the goal).
- **Consequences.** New state: `notes` (all phases) and `identify` (address card, goal,
  progress). Behind the flag `PHASE_OWNED=identify` an `identify.plan` rule owns every turn
  until the customer is committed; the old ladder stays until the eval shows the new path is not
  worse. Only identify is built now; intake, analysis and solution are separate tasks.
- **Status (`4db2729`).** Built, behind the flag (off by default): the identify phase, notes
  for address parts and names, confirm-before-use, the progress limit, variant A, LLM help 1,
  2, 4 (names) and 6. Not built: intake, analysis and solution as phases that own their goal,
  notes for symptoms, consent before a technician, the old ladder's removal, the flag on by
  default. Details: [ARCHITECTURE.md §4.2](ARCHITECTURE.md).
- **Status (T19, 2026-12-07).** One path: the identify phase leads every identification turn.
  The old ladder (policy row 9, the account-code and address rungs, the heard-address confirm),
  the `PHASE_OWNED` flag and its eval parts are deleted. Before the phase takes over the problem
  gate (intake) leads; the gate's commit and a reopened identification hand the same turn to
  the phase. Still not built: intake, analysis and solution as phases, notes for symptoms,
  consent before a technician.
- **Status (T21, 2026-12-08).** Agreed with Andrius:
  - **Symmetry of the LLM's yes and no** (with `UNDERSTANDING=layer`). The model's yes only asked
    again while its no was taken as the caller's (live call 20261207-144218: „Ai taip, … nes
    skambina" read as a no, the code's offer dropped). Now a yes or a no to a confirming question
    acts only on the caller's own word and only when the model does not say the opposite; a
    model-only yes or no, or the two disagreeing, asks again.
  - **The agent does not give up before the caller** (both paths). A customer found by the code
    is offered with its address as „ar paslauga neveikia šiuo adresu?"; a no asks where. Before
    the call ends for nothing found the caller is told what was not found and asked for more
    (`more_info`, at most `ident_more_info_max`); something new resets the counters (progress, not
    counts), nothing new ends. The ending says what was tried and that help is for subscribers
    only; variant A (the callback record, D-14) stays.
- **Refined 2026-12-10 (T28, Andrius).** The call order is: a clear reason → identification →
  result. Intake keeps the turn until the reason is clear; a fault without a named service asks
  „Kas neveikia — internetas ar televizija?" (options from the catalogue's services); after
  `problem_service_asks_max` unclear answers the line is checked (`internet_down`). An address
  heard before that is kept as a note. The clear reason is said back (D-26). **Identify's goal is
  the address + the caller's name (+ the holder clarification when the name is not the
  holder's)**; the result and the diagnosis are said only after all of them are closed. A silent
  telemetry check may run earlier. A name is taken in passing only from a sentence with a name
  marker. An address part read only by the model and not found in the registry is not a note.
- **Direction added 2026-12-04 (for now).** Rules common to all phases, plus per-phase rules
  for how the agent talks, behaves and takes knowledge; the shape is proved on intake
  (D-24, D-25).
- **Changed 2026-12-04.** “A technician is registered only with the caller's consent” → D-28.

---

## Part G — Phases, continued

> Agreed 2026-12-04 in a design discussion by the project owner (Andrius). **For now:** every
> decision below is checked again when its task is planned, and may be refined there. Nothing in
> this part is built yet. Order of work: intake → investigate → ticket and closing → voice.

### D-24 · The shape of a phase: a YAML file and a phase module behind a flag

*Agreed 2026-12-04 (discussion, Andrius) — for now, refined at planning.*

- **Context.** Intake today is not a phase but a problem gate spread over four files
  (`decide/rules/reply.py`, `decide/rules/identification.py`, `decide/rules/intake.py`,
  `perceive/perception.py`). Only identify has the D-23 shape.
- **Decision.** A phase is described in one YAML file with the fields `goal`, `done_when`, `reads`,
  `notes`, `behaviour`, `speak`, `knowledge`, `exit`, and run by one `<name>_phase.py` behind a
  flag, as identify is. The old path stays until the eval shows the new one is not worse. Fixed
  mechanics stay in code; what has to be adjusted, corrected or tuned lives in files.
  - **Intake** is built first (see D-26).
  - **Investigate** is one phase with one YAML; it is built after intake has proved the shape and
    the shared layer (D-25).
  - **Ticket** is a phase in the same shape, after investigate: the YAML says which contacts each
    ticket type needs; grounding and read-back mechanics stay in code.
  - **Closing** is a small phase of its own with a YAML: secondary problems from the notes, “can I
    help with anything else?”, goodbye.
- **Rejected.** Free logic in the YAML.

### D-25 · Overlapping phases and one shared layer of rules

*Agreed 2026-12-04 (discussion, Andrius) — for now, refined at planning.*

- **Decision.**
  - Phases overlap: each one takes a fact said out of turn into the shared notes, and asks its own
    question only while its goal is not reached.
  - The rules common to all phases (goodbye, refusal, question, hang-up, a fact out of turn) and the
    conversational behaviour (the caller doubts, cannot, refuses, is lost, is unclear) live in one
    shared layer: the kind of answer is recognised once, and the phase YAML names the reaction
    (phrase, limit, exit).
  - The phase YAML declares what the speaker sees; the context card only reads state.
- **Consequences.** The notes of D-23 become the notes of every phase, and the Case reads them. The
  places where `speak/context_card.py` writes state have to move out.

### D-26 · Intake: a label with notes, and the problem is said back

*Agreed 2026-12-04 (discussion, Andrius) — for now, refined at planning.*

- **Context.** Intake's only product is a problem label (`intents.yaml`); from the caller's story
  only when it started and what triggered it are kept. An LLM label is taken silently and is not
  checked against the catalogue on the merged reading path.
- **Decision.**
  - Intake collects the label **and notes** (when, what triggered it, symptoms, equipment, what was
    tried). The Case reads them and does not ask again.
  - The problem is **always said back** to the caller (“I understand, the internet is not working”);
    not denied means accepted. An LLM label is checked against the catalogue.
- **Consequences.** The old problem gate stays until the eval.

### D-27 · `case_rule.py` is changed in stages (variant V2)

*Agreed 2026-12-04 (discussion, Andrius) — for now, refined at planning.*

- **Context.** `decide/rules/case_rule.py` mixes understanding the caller, behaviour, step
  mechanics, the conclusion, Lithuanian texts and device handling.
- **Decision.** Code keeps a shared understanding layer (the answer kinds, for all phases), a
  reaction executor with a **fixed set of actions** (`say`, `reask`, `confirm`, `explain`,
  `assume`, `offer_homework`, `callback`, `escalate(reason)`, `exit(phase)`) and the mechanics
  (Case, steps, verify, conclusion). Files hold the phase YAML (answer kind → reaction, limits),
  phrases, vocabulary and limits. `case.py` does not change. Stages:
  1. split into files by responsibility (analysis, solving, conclusion, behaviour) with no change
     of behaviour, proved by the tests;
  2. understanding moves to the shared layer, used by intake, identify and ticket;
  3. behaviour moves to the phase YAML one reaction at a time; Lithuanian texts to `phrases.yaml`.
  Each stage is checked with the eval, and a moved reaction has a test from a live call. It starts
  after intake.
- **Rejected.** V3 (logic in YAML), V4 (an LLM leads the dialogue), V5 (move only the texts).

### D-28 · An unsolved fault is always registered; a visit only with consent

*Agreed 2026-12-04 (discussion, Andrius, variant J3 with a1, b1, c1) — for now, refined at
planning.*

- **Context.** D-23 says a technician is registered only with the caller's consent, while most
  reasons in `registracija.yaml` register without asking.
- **Decision.**
  - A problem that stays unsolved is **always registered**. What matters is the reason, not the
    consent.
  - Consent belongs to the conclusion of investigate (the solution) and decides only the ticket
    type: the caller agrees to or asks for a visit → `fault_technician`; does not want one → a
    review ticket for a support engineer (`fault_review`, a1 below).
  - The ticket dialogue always runs in the same order: say what is registered and why → phone
    number (read back), time only for a visit → registration (reason, description of the problem,
    what was done on the phone).
  - In `registracija.yaml`, `sutikimas` becomes “offer a technician” (`pasiūlyti_meistrą`) plus
    the ticket type when the answer is no (`tipas_jei_ne`). A reason is mandatory for every
    registration.
  - (a1) New ticket type `fault_review` (technical, medium).
  - (b1) The caller is always told what is registered, also without consent.
  - (c1) Mass fault. **D-14 does not change:** an incident the provider already knows → the contact
    record linked by `outage_id`, no new ticket. A note is appended (`append_ticket`) only when that
    incident already has an open `network_fault` ticket. A fault in our network with no incident →
    a new `network_fault` ticket.
- **Changes D-23.** “A technician is registered only with the caller's consent” now reads **“a visit
  is arranged only with the caller's consent; an unsolved fault is always registered”**. This also
  settles the disagreement between that sentence and `sutikimas: ne` in `registracija.yaml`
  (architecture review, item S7).
- **Unchanged.** D-14: unidentified calls get no ticket, only a contact record with review.
- **Built in T49** (Andrius, 2026-12-30). Every reason in `registracija.yaml` names who gets it
  (`grupe`: technician, network, review, department) and the ticket type (`tipas`); a gap stops the
  start. What stayed unclear — we could not understand each other, our systems did not answer, the
  caller cannot do the steps, it fails again after the fix, the line works and the caller says no —
  is a review by a colleague, not a technician. A review asks only for the number; the caller hears
  what is handed over and why (b1). Our own network's fault stays with the network team whatever
  the reason (c1).
- **Changed in T49.** (a1) No `fault_review` type: `call_unfinished` and `fault_unclear` are the
  review types.
- **Not built.** Consent deciding the type („ar tinka, kad atvyktų meistras?“, `pasiūlyti_meistrą`,
  `tipas_jei_ne`): `sutikimas` is still not read at runtime.

### D-29 · The understanding layer: the engine reads a typed Reading, not text

*Agreed 2026-12-07 (T20 plan, Andrius).*

- **Context.** `decide/` matches raw caller text in hundreds of places (`.lower()`, `vocab()`,
  `re.search`, detectors); most lessons about a missed answer kind or a word match (T01, T04, T07,
  T09, T11, T12, T16) come from it. Several LLM readers run per turn (`understand`,
  `understand_ticket`, `understand_identity`, `classify_problem_llm`, the identify phase's reader),
  each with its own output shape.
- **Decision.** Understanding lives in `agent/understanding/`. An engine question declares an
  `Expectation`; the layer returns a `Reading` (kind, value, quote, source `rule|llm`, confidence,
  side facts): rules first, then one LLM reader with a schema built from the expectation, then a
  validator (the quote is in the text and supports the value; an LLM-only reading that would open a
  one-way door becomes a clarifying question). Every question registers a handler for every
  `AnswerKind`; a missing one stops the service at start.
  - **Target:** `decide/` does not read text. Exception: a quote moved into notes without matching.
  - **D-23:** the LLM gives a signal with a quote, the engine checks it — the layer is where that
    check is done once for all questions.
- **Rejected.** Keep matching in `decide/`; lemmas only; LLM only (no rules, no validator).
- **Consequences.** Flag `UNDERSTANDING=legacy|layer`. Moved in T20: ticket contacts; T21:
  identification; N2–N4: head/closing/dialog/reply, Case steps, lemmas and a CI check.
- **Status (T21, 2026-12-08).** Identification reads through the layer: seven questions (families,
  the step in the expectation's context), `Reading.parts` with a quote each, checked one by one,
  the rule reader `understanding/rules/identify.py`, and a rule/model consensus for yes and no to a
  confirming question (D-23 symmetry). `identify_phase.py`, `identify_mech.py` and
  `name_confirm.py` read no text (inventory 0); the legacy path is `identify_phase_legacy.py` and
  `name_confirm_legacy.py`, unchanged in reading, until N4. One flag covers both moved areas.
- **Status (T22, 2026-12-08).** `layer` is the default: an unset or unknown `UNDERSTANDING` reads
  through the layer; `legacy` stays selectable (env, config page) as the way back until N4, when it
  is deleted. `ticket_cancel_confirm` reads with the model too (it replaces the turn's perception
  call; a no or a cancel only the model heard asks once more). `post_registration_phone` stays
  rules-only: it does not replace perception, so a model call would add one per closing turn, and
  a number the rules miss (under six digits) could never be grounded.
- **Status (T23, 2026-12-09).** The free turns read through the layer: `end_confirm`,
  `end_ticket_offer`, `reopen_confirm`, `caller_name`, `free_turn` (a turn mid-process no question
  owns) and `closing_turn` (`understanding/rules/free.py`, handlers in `head.py` / `closing.py`). No
  new answer kind: „dabar negaliu" is a REFUSAL `cannot_now`, „nebenoriu" a REFUSAL `stop`. They
  call no model of their own: where the rules found no kind, the turn's perception call may add a
  QUESTION (`understanding/free.py`); it carries no quote, so it gives no acting kind. The legacy
  path is `head_legacy.py` and `closing_legacy.py` until N4.
- **Status (T26, 2026-12-09).** The rest of N2: the debt dialogue (`debt_news`, `debt_facts`,
  `debt_offer`, `understanding/rules/debt.py`) and the wrap-up after the news (`inform_wrap`,
  `understanding/rules/inform.py`) read through the layer, rules only, no new model call (D2); the
  reply layer reads the free-turn reading's signals and the `caller_name` parts. „Ar dar kuo galiu
  padėti?" is known as a registered question, not by its words. An unclear answer to the debt
  offer is asked again `debt_offer_clarify_max` times, then the offer is left unanswered (never a
  no); a question passes the turn to the narrator only when the rules read it (Andrius). After N2
  `decide/` reads caller text only in `case_rule.py` (N3) and the legacy files (N4); the exception
  „a quote moved without matching" covers the spelled street prefix in `identification.py`. The
  legacy path is `requests_legacy.py` and `reply_legacy.py` until N4.
- **Status (T33, N4a, 2026-12-14).** The legacy path and the `UNDERSTANDING` flag are deleted: every
  moved question reads only through the layer; eval runs keep `versions.flags.understanding = layer`.

### D-30 · The conversation contract is the standard

*Agreed 2026-12-10 (K1–K7, Andrius), recorded in task T30; K8–K12 agreed 2026-12-21 after the T37
call round (built in T39–T41).*

- **Context.** The T27 live calls (#111–#132) showed that most errors share one cause: an answer is
  read by a question other than the one just asked. The rules for how the agent talks were spread
  over D-23–D-29 and the call reviews.
- **Decision.** `docs/design/POKALBIO_SUTARTIS.md` (Lithuanian) is the standard for the
  conversation: the one-turn form, the default reaction per `AnswerKind`, the always / never rules,
  „one question, one owner", the narration („what I checked → what I think → what we do and
  why"), the five phases (intake → identification → analysis → solution → closing) with their
  flows, and the decisions K1–K7. It joins D-23 (a phase owns its goal), D-24 (the phase shape),
  D-25 (the shared layer), D-26 (the problem said back), D-27 (the reaction executor), D-28 (a visit
  only with consent) and D-29 (the engine reads a Reading).
  - A task names the contract row it implements; a change that breaks a row is a review finding.
  - What the code does not do yet is marked **[trūksta]** in the contract; the finding map
    (section 7) ties each live-call finding to its row and the task that closes it.
- **Consequences.** N4a, T31, T32, the phase frame and N3 are planned and reviewed against the
  contract; a behaviour change updates the contract in the same PR.

### D-31 · One question, one owner: the engine records the question it spoke

*Agreed 2026-12-15 (T31 stage 1 plan, Andrius).*

- **Context.** `dispatch.open_question()` took the first question in precedence order whose
  `is_open(state)` was true; each question derived "open" from its own flags, so several were open
  at once and the answer went to whichever came first (#121 the Case read the name check's „Ne" as
  `lights=off` and registered a ticket; #122 the contact dialogue took the name correction). The
  Case read facts in perceive, before any rule knew whose question was out.
- **Decision.** The engine keeps a question book, `dialog.asked` (`id`, `owner` – a phase or
  `case`, `turn`, `asks`), in `agent/decide/asked.py`. An asker declares `ask(state, id)` while it
  plans (most askers through `decide/question.register`); the narrate node commits it once the
  reply is spoken. A reply that asks nothing new (it answered the caller's question) leaves the
  asked question out while its state still holds it open (contract 2.4: answer, then the same
  question); otherwise nothing is out. Who owns the answer is fixed when the caller speaks
  (`turn.asked_out`, `turn.case_owns`): a handler may close its question before it reads it.
  - Only the asked question reads the answer (`open_question`, `may_read`); `is_open` stays as its
    validity check. A **standing** question (`Question.standing`: `problem`, `ident_part`,
    `free_turn`, `closing_turn`, `debt_news`, `inform_wrap`, `post_registration_phone`) is open
    from its phase's state and reads a turn no asked layer question owns.
  - The Case is an owner without being a layer question (N3 moves it): it reads the answer when it
    asked, or when no other question was out (the caller's own story), fixed at the start of the
    turn (`turn.case_owns`). Otherwise what the caller says about the fault is **overheard**: a
    `state.notes` item (`kind="fact"`, `status="heard"`), never a Case fact – it moves its own
    question to the front, asked as a confirmation, and rules out no card and starts no
    registration (contract 2.4.4).
  - A phase working in the background (the contact dialogue) does not take a turn another phase's
    question owns (`foreign_open`).
  - Tests fail on `asked_mismatch`: a reply that leaves a non-standing question open without having
    asked it.
- **Rejected.** Reordering the precedence list again (each fix moved the problem); folding
  `dialog.active_question` into the book now (its readers – the analyst, ASR biasing – stay; a later
  cleanup); a new Case field for overheard facts (the D-23 notes already hold heard values).
- **Stage 2 (T31, agreed 2026-12-15).** A yes or no with more in the same turn is marked `mixed`
  by the reader; every question declares a mixed-turn handler (its own or `BY_KIND`) and
  `dispatch.check()` fails without one. At the end of the turn the book traces whether the question
  out was answered or asked again; a question asked more than `question_asks_max` times in a row
  fails the tests (`asked_over_cap`) – each question's own limit and phase exit come first. No
  runtime net past the cap (Andrius: option A; a net would need an exit per owner that no path
  reaches).
- **Consequences.** Every new question names its owner, declares its mixed turn and either is
  standing or has an asker that calls `ask`, and has its own limit below `question_asks_max`; a
  state built for a test sets the book with `asked.ask_now`.

### D-32 · A turn is read as a list of parts, and the engine guards every one-way step

*Agreed 2026-12-29 (Andrius), recorded in task T44; the reading, the guards and waiting are built in T45, the other reactions in
T48.*

- **Context.** The T43 calls (#160–#181): the reader returns one `status` and a closed set of facts, so a turn that says two
  things loses one. T44 labelled 123 turns (T37 for tuning, T43 for the final test) and measured gemma, 3 runs. On T43 the parts
  format reads every part of 64 % of the turns against 40 % (+25 points) with 2–5 invented parts against 15–16; turns of reversed
  meaning are almost as many, 4–5 against 5–6; the median latency is +53 ms, a turn costs +25 % (0.00108 USD).
- **The limits were not all met.** Agreed were ≥ 85 % and 0 reversed. Andrius goes on as a deliberate exception: the gain in
  what is read is large, and the harm of a reversal is in the action, not in the reading. The format does not remove reversals:
  the guards below are what protects the caller. Of the 41 wrong reactions
  in T43, 14 were the engine's on a turn read right: the format alone does not repair them.
- **Decision.**
  1. **Format.** The turn reader returns `parts`: `kind`, `about`, `value`, `quote`, optional `hedged`. A value is `key=value`
     when the catalogue has it, else a few words. A part whose quote the caller did not say is dropped. An exact fact under an
     unknown kind is an answer. Of two values of one fact the later stands.
  2. **Kinds (10).** answer, done, waiting, question, request, correction, problem, refusal, goodbye, unclear.
  3. **Guards before a one-way step** (register, close, count as solved), in the engine, not in the prompt:
     a. a later correction or waiting part of the same turn cancels the value said before it;
     b. an unclear answer is asked again: it is hedged, or the engine's word readers do not hear the same meaning in the quote;
     c. the value must fit the question's key and the part's `about` („Veikia televizorius“ is not `restored=yes`).
     A stopped value is a heard note (contract 2.4.4), never lost. Outside a one-way step (c) is not applied.
  4. **Reactions** follow the table below; every part is handled or noted, none is dropped silently.
- **Estimate of the guards** (recorded answers, no model; chosen after the T43 errors were seen, so not a test). T43, per run: all
  4–5 wrong one-way steps are stopped; 4 of 39–41 right values are held, among them 3 of the 6 right steps asked again, mostly a
  garbled goodbye. T37: no wrong step; 4 of 10 right steps asked again. Not stopped: „lietas internetas“ (slow) read as down;
  `device_ready=yes` from „Mhm, matau“, which takes no one-way step but can move a guide step too early.
- **Reactions (sketch; waiting is built in T45, the rest in T48).**

| Kind | Reaction | Contract 2.1 |
|---|---|---|
| answer | accept, next step; a fact for another question is noted and that question is not asked from zero | YES, NO, VALUE, OTHER_ANSWER |
| done | the step is done: ask for its result, do not repeat the instruction | VALUE |
| waiting | say „palauksiu“ once and hold the same question; no result is assumed; the cap is `step_doing_max` (3), then help with the step | **no row: new** |
| question | answer first, then the same question | QUESTION |
| request | say what will be done; a ticket only through its own rule (`registracija.yaml`) | **no row: new** |
| correction | drop the old value, say the new one back | NO + VALUE |
| problem | the same problem: nothing new; another one: say it back and confirm before changing course | OTHER_ANSWER |
| refusal | respect it, offer another way; the second one exits | REFUSAL |
| goodbye | close, or „Ar tikrai baigti?“ when something is still open | FAREWELL |
| unclear | ask in other words, up to the cap; never a no | UNCLEAR |

  Mixed turn, the order: correction → refusal → question or request → problem → answer or done → waiting → goodbye. The first
  leads the reply, the rest are applied or noted; a goodbye never hides what was said before it.
- **Limit for T45:** 0 wrong one-way steps (registered, closed, „solved“) because of a misread turn, in the labelled turns and in
  the new call round. It replaces „0 reversed meanings“ of the model. The share of right steps asked again is reported beside it.
- **Built in T45.** Reading: `perceive/parts.py` the only reader of a whole turn since T48 (the status reader
  before it is deleted). Guards: `understanding/guard.py`, for both readings. (b) and (c) read the caller's words, not the
  model's `about`: „veikia“ nobody asked for is taken at once only when it names the internet, the page or the fault, or a change
  („dabar veikia“). A value is asked about once; a second unclear answer registers nothing and solves nothing. Not guarded, because
  no answer of the caller decides them: the outage registration, the limits, silence, a failed tool, the end of a card.
- **D-29, D-30, D-31.** D-32 complements D-29: the engine still reads a Reading and rules still go first; the turn reader's output
  becomes parts, and the kinds D-29 left out (waiting, done, request, correction, problem) are added because T43 lost them.
  Contract 2.1 (D-30) gets the row waiting in the T45 change and the row request in the T48 change. D-31 stays: one question, one owner.
- **Rejected.** Keep the current format and repair only the engine (40 % and 15–16 invented parts stay); more tuning now (T43 has been
  seen, a fair test needs new calls); guard (c) on every fact (it also held 9–10 of 39–41 right values).
- **Open.** The prompt is tuned for gemma only; a new model is measured with `run.py --parts` first. Turns with several facts
  exceed the 200-token limit of that time in 3 of 210 calls, so T45 raises it.
