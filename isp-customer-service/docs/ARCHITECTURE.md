# Architecture — how the agent works

> State of `develop` @ `4db2729` (2026-12-02). Checked against the code at that commit: §2–§4,
> §5.2–§5.3, §6 (analyst and ticket grounding), §7 (skills, guards), §8–§11, §13 and §14; the
> rest dates from `6623c53` (2026-10-15). The parts of §4.2, §5.3, §6 and §8 that T11 changed are
> as of `e0b7ed2`. Paths are relative to `chatbot_core/src/` unless they start with
> another top-level folder. The *why* behind most choices is in [DECISIONS.md](DECISIONS.md)
> (D-01…D-28) and the live review [review/PERZIURA.md](review/PERZIURA.md) (principles P-1…P-9).

---

## 0. In one paragraph

The agent is a **deterministic engine with a model that listens and speaks** — not a model with
instructions. Code decides what to ask, what to check, what to tell and when to register a
technician, and it decides from **facts**. Facts come from telemetry, the CRM and the caller's
answers. The LLM does two jobs: it **reads** what the caller said (as a fact plus the caller's own
quote, which code verifies), and it **words** what the engine decided. Fault logic lives in **data**
— cards, modules, an equipment catalogue, phrases — so a new fault is usually new YAML, not new code.

---

## 1. Principles the code enforces

| # | Principle | Where it is enforced |
|---|---|---|
| 1 | **The engine decides, the model speaks.** The speaker has no tools; one plan per turn. | `decide/` builds a `TurnPlan`; `speak/` only words it |
| 2 | **No fact without a quote.** A fact the model reports must carry the caller's words, and code checks those words are in the utterance. | `perceive/perception.py` (`ground`) |
| 3 | **Telemetry is the arbiter.** A caller's claim never overwrites a fact telemetry owns. | `ledger.py` (`record_client`) |
| 4 | **Identity first.** Account, billing and telemetry tools run only for a committed customer; a phone-number match is only a candidate. | `tooling/gateway.py` (`requires: identified`), `execute/identification.py` |
| 5 | **Knowledge is data.** Cards, modules, equipment, phrases, limits, policies are YAML validated at startup. | `agent/knowledge/`, `agent/contract/` |
| 6 | **No improvisation on unknown faults.** No card fits → an “unclear fault” ticket, not a guess. | `case.py` fallback `unclear_fault` |
| 7 | **Every call leaves a record**, identified or not. | `call_record/finalizer.py` |
| 8 | **A human is reached only through a ticket.** | `execute/ticket.py`, `knowledge/registracija.yaml` |

---

## 2. System map

```mermaid
flowchart LR
  subgraph Browser
    MIC[mic + speaker<br/>static/js/app.js]
    DASH[dashboard<br/>brain / archive / scenarios]
  end
  subgraph App["FastAPI app (app/main.py)"]
    WS[WebSocket /ws/call]
    VP[voice pipeline<br/>ASR → session → TTS]
    SES[AgentSession<br/>agent/session.py]
    G[LangGraph turn<br/>graph_v2/]
    ADM[/admin: config, reload, db reset/]
  end
  ASR[(ASR<br/>Groq whisper-large-v3<br/>or local faster-whisper)]
  TTS[(TTS<br/>Piper local<br/>fallback edge-tts)]
  LLM[(LLM via litellm<br/>Scaleway Gemma 4 26B<br/>fallback gpt-6-luna)]
  TOOLS[ToolGateway<br/>agent/tooling/]
  DB[(SQLite demo world<br/>CRM + network)]
  KB[(knowledge base<br/>rag/knowledge_base/*.md<br/>files or Qdrant)]
  LOGS[(logs/ traces, audio,<br/>checkpoints)]

  MIC <--> WS --> VP --> SES --> G
  VP <--> ASR
  VP <--> TTS
  G <--> LLM
  G --> TOOLS --> DB
  G --> KB
  G --> LOGS
  LOGS --> DASH
  WS -. live trace events .-> DASH
```

Folders:

| Folder | What |
|---|---|
| `chatbot_core/src/agent/` | the agent: graph, engine, knowledge, prompts, locale |
| `chatbot_core/src/app/` | FastAPI service, Pipecat voice (WebRTC), dashboard, archive, admin |
| `chatbot_core/src/adapters/` | ASR, TTS, retrieval (Qdrant, embeddings), tracing |
| `chatbot_core/src/services/llm/` | the one LLM client (litellm), providers, fallback, rate limit, stats |
| `chatbot_core/src/rag/knowledge_base/` | Markdown documents the agent can read to the caller |
| `crm_service/`, `network_diagnostic_service/` | demo CRM and network systems (MCP servers + repositories) |
| `database/` | SQLite schema and seeds for the demo world (Šiauliai) |
| `shared/` | shared helpers for the two services |
| `scripts/` | DB setup, Piper voices, log pruning, trace analysis |

Modules the sections below do not otherwise name:

| Module | What |
|---|---|
| `app/sessions.py` | `SessionManager`: one `AgentSession` per call, a lock per session, the engine run in threads |
| `app/events.py` | `SessionEventHub`: tracer events fanned out to live subscribers, with a per-session ring buffer |
| `app/runtime_config.py` | the settings that may be changed at runtime, applied live and saved to `.api_config.json` |
| `app/call_audio.py` | caller audio before VAD: the phone-line filter, the raw call recording and its timeline |
| `agent/fact_catalog.py` | every fact a caller can state, built from modules, cards and built-ins (telemetry's facts excluded) |
| `agent/knowledge_need.py` | builds the knowledge-base search need, or refuses it |
| `agent/dialog_utils.py` | pure helpers: the last question, question comparison for the repeat guard, anchor text |
| `agent/db_path.py` | the one source of the SQLite path (`DATABASE_PATH`) |
| `agent/perceive/parts.py` | the turn reading: every part the caller said (D-32), projected to the shape the engine reads |
| `agent/understanding/guard.py` | whether the caller's words stand before a one-way step (D-32, §6) |
| `agent/understanding/aside.py` | what is said beside the answer (a robot question, „ką daryt?“, a request for a person, a number to call, a move): taken out of the turn before the readers, which read the rest (contract 2.1, T50) |
| `agent/decide/rules/react.py` | the short reaction to an aside, said before the reply; `person_request.py`, `contact_note.py` and `moving_note.py` own what each one leaves in the state |
| `agent/perceive/in_passing.py` | facts said in passing, only for needs a card marks `heard_anytime` |
| `agent/perceive/payment_claim.py` | when, how and how much was paid, in a debt dispute |
| `agent/decide/rules/clarify.py` | the clarifying ladder: rung, reminder and rounds of one open fault question (T48, §5.4) |
| `agent/decide/rules/case_questions.py` | every fault question with its reaction per `AnswerKind`; checked by `dispatch.check()` at start |
| `agent/perceive/clarify_answer.py` | the answer to the ladder's choice and third question, in the words they offer |
| `agent/decide/rules/requests.py` | D-11 `register` / `answer` intents and the debt-dispute dialogue (called from other rules, not a row in §5.2); its three questions read through the layer (T26) |

---

## 3. One call

```
 browser connects ─► AgentSession created (new_call: empty GraphState + AgentRuntime)
        │
        ▼
 greeting()  ── rule dialog.greeting → fixed phrase + preflight_phone (caller-ID lookup = candidate only)
        │
        ▼
 ┌─► handle_turn(text) ── one LangGraph run (§4) ── reply streamed sentence by sentence to TTS
 │      │
 │      ▼   between turns (voice): analyst reads in background · telemetry re-check · delivery report
 └──────┘
        │  caller hangs up / agent closes / socket lost (30 s grace)
        ▼
 end_session() ─► finalizer: hang-up nets → outcome → contact record row → session_end
```

- **`agent/session.py`** — owns one call. Builds the graph with a checkpointer
  (`graph_v2/checkpoint.py`: one SqliteSaver per process at `logs/graph_checkpoints.sqlite`;
  in-memory for tests and eval), `thread_id` = session id. Between turns it writes through
  `graph.update_state` (delivered sentences, background inbox).
- **`agent/runtime.py`** — `AgentRuntime`, the per-call context passed to every node: config,
  tracer, tool gateway, cancel event (barge-in), ended event, LLM stats, clock.
- **`call_record/finalizer.py`** — runs exactly once however the call ends. It registers a promised
  but missing ticket, closes a hang-up on a homework step as a callback, derives the outcome
  deterministically (`call_record/outcome.py`), writes one row to `conversations`, and for an
  unidentified call stores the reason, `needs_review` and an audio retention date. A hang-up keeps
  the reason the engine had already said (`_escalate_why`).
- **`call_record/history.py`** — what an identified call leaves behind: the complaint, what was
  found and done, what helped, where it stopped, what is clear and unclear, what the caller did not
  give, their last words and what the colleague asks. One record from state feeds the review
  ticket's text, the summary (`istorija`) and the review list; the caller and the context card never
  get it.

How the outcome of a call **without a committed customer** is derived (first match wins):

| Condition | `outcome` | `unidentified_reason` | review |
|---|---|---|---|
| an error was traced during the call (checked first, identified or not) | `error` | `technical_error` (only without a customer) | yes |
| the engine asked for a callback (§4.2) | `unidentified` | `callback_requested` | yes |
| `stuck` / `not_a_customer` | `unidentified` | the same | yes |
| closed as declined, no street or house heard | `unidentified` | `caller_refused` | no |
| a street or house was heard | `unidentified` | `address_not_found` | yes |
| the case was not closed (the caller left) | `abandoned` | `hung_up` | yes |
| otherwise | `unidentified` | none | yes |

---

## 4. One turn — the graph

There is exactly one graph: `graph_v2/graph.py`.

```mermaid
flowchart LR
  P[perceive<br/>read the caller] --> D[decide<br/>one TurnPlan] --> E[execute<br/>run the action]
  E -- "redecide_after_action<br/>or tool failure<br/>(both capped by plan_redecide_max)" --> D
  E --> N[narrate<br/>phrase or LLM] --> X((end))
```

| Node | File | Does | LLM |
|---|---|---|---|
| **perceive** | `perceive/node.py` | applies analyst signals from the inbox; turns the utterance into facts, a step answer, a problem label, a side topic; mirrors facts into the Case | **sometimes** (§6) |
| **decide** | `decide/node.py` | runs the rule chain, returns one `TurnPlan`, passes it through the gate | no |
| **execute** | `execute/node.py` → `execute/actions.py` | runs the plan's action: tool, register/append ticket, close | no |
| **narrate** | `execute/node.py` → `execute/say.py` | speaks: a fixed phrase, pre-written text, or an LLM-worded directive | only for a directive |

Every node is wrapped in `timed()` (`graph_v2/runtime.py`), which traces its duration. The engine
part (decide + execute) takes ~2–10 ms; the time is in the LLM, ASR and TTS (§12).

### 4.1 State

`graph_v2/state.py` — one Pydantic `GraphState`, the only truth between nodes (D-01). Groups:

| Group | Holds |
|---|---|
| `messages` | the conversation |
| `identity` | caller, CRM match, `customer_id` (committed only by `set_customer`), address slots |
| `intake` | problem type, secondary problems, heard utterances |
| `diagnosis` | evidence ledger v1, verdicts, the open contradiction |
| `case` | **the live diagnosis**: facts, active fault, solution step, asks, summary |
| `ticket` | contact dialogue (phone, hours) and the ticket context |
| `dialog` | active question, repeat guard, phase (shadow), turn count |
| `closing` | closing flags (written by `closing.py`, with exceptions such as the card builder, §14) |
| `voice` | analyst tone signals, background mode, what was said and what is still owed |
| `tools` | per-call tool counters |
| `notes` | what the caller said outside its turn (address part, name), with the quote and a status: heard / confirmed / rejected (D-23) |
| `identify` | the identify phase's own state: active, address resolution, what was asked and echoed, turns without progress, gave up |
| `resolution` | mostly legacy counters (see §14) |
| `turn` | scratch for this turn only: plan, perception, tool failure |

### 4.2 Phases

`phase.py` defines six phases — **greeting → intake → identify → investigate ⟲ → ticket →
closing** — and an allowed-transition table (design: [review/STRUKTURA_V3.md](review/STRUKTURA_V3.md)).
Today the phase is **derived** from state after each turn (`phase_of`) and traced; an unexpected
transition is flagged. Rules still own the real transitions. The phase is already *read* for three
things: skipping the LLM reader (identify: only once the customer is committed and the utterance is
at most 6 words; closing: pure thanks or goodbye), choosing the
speak prompt block, and the hang-up note.

**A phase that owns its goal (D-23).** The identify phase is the first one built this way
(`decide/rules/identify_phase.py`, `agent/identify/`) and the only identification path (T19: the
old ladder and its `PHASE_OWNED` flag are gone). It is policy row 3.5, ahead of the head guards.
The phase's numeric limits are `ident_*` in `knowledge/limits.yaml`.

- **Takes over** on the first caller turn with a known problem (T28: an address part alone no
  longer starts it — it waits in the profile and becomes a note on entry), while no customer is
  committed, the case is open and no ticket dialogue runs. Its first step is led by the problem
  said back (D-26, `problem_gate.say_back`: „Supratau — neveikia internetas.", „abu" names both,
  a line check says so).
- **Goal (D-23 refined, T28):** the address, then the caller's name and — when the name is not the
  holder's — whose the contract is. The address commit hands the name to the reply layer; the
  result (`result_to_procedure`, `inform.*`) waits while `name_confirm_open` or
  `holder_clarify_open` (`identification.result_waits`). The holder question waits only for a
  caller's question, at most `holder_clarify_defer_max` turns. Nothing about the check is said
  before the name: the result opens with „Patikrinau…". A model-only locality or street the
  registry does not find, heard before the phase asked anything, is dropped (`note_dropped`), so
  the phone's offer keeps its place; a model's name part needs a name marker in the sentence.
- **Ends** with the commit (a yes to the whole address, or to the phone-address offer, and a
  successful registry resolve), with a give-up, or when the case is closed otherwise.

```
caller turn ─► answer kind (farewell · refusal · no · yes · question · value · none)
   │           name in passing ─► notes (confirmed after the commit, by the name ladder)
   ▼
read the reply to the phase's own question
   offer       „Ar skambinate dėl <telefono adresas>?" yes → commit │ no / new value → dropped │
               anything else (when it broke, a name) → kept, the offer asked again
               (`ident_offer_asks_max`); a later bare yes is checked by the offer again,
               „taip, dėl šito adreso" takes it
   note_confirm „Minėjote X — ar dėl šio adreso?"   yes → part confirmed │ no → dropped
   choose_*    (locality / street from 2–3 offered)   name, „antrą", or yes to the one offered
   address_confirm                                     yes → engine_resolve_from_slots → commit
   read-back / offer said back in the caller's words    the whole, or a part with „taip" → yes │
               a part without „taip" → the part left out asked (`confirm_missing`) │ another part
               → checked, read back │ „ne" + the same address → asked again
               (`identify_mech.confirm_by_repeat`; an address only the model read never counts)
   echoed parts not corrected in the answer            → confirmed
   ▼
read before the answer kind: an account code („AB-10104", „A, B, 1, 0, 1, 0, 4", „ą bė vienas
   nulis…"; after the letters anything but a word separates the digits; bare digits only after
   a code question, with no street in the turn, and split only by spaces or said one by one —
   „25-45" and „25, 45" are a house and a flat) → find_customer → „Išgirdau kodą A B 1 0 1 0 4. Radau adresą — ar skambinate dėl …?"
   (`code_offer`; its digits are never a house number) │ not in the database → said back
   (`code_miss`; any number of the turn made of the code's digits, and the other readings of
   them, are taken back and the house held before returns), after `account_code_miss_max` → `not_client`, or `nothing_found` when the
   address path is spent (`identify.address_spent`) │ a city we do not serve
   (`big_city_stems` without a street marker) → `city_not_served` at once, this turn's address
   reading dropped („Vilnius" is never Vilniaus g.) │ the code talked about without digits while
   a part of the address is asked (never to a yes / no question such as the read-back) („Aš diktuoju abonento kodą") → `code_go` („Gerai — diktuokite…"), a
   code step of its own that does not use up `ident_code_asks_max`
the account code is asked (`ask_code`) after `ident_code_after_stale` answers with nothing new
   while no registry street and no phone offer is left, or when the caller stays with the city
   we do not serve; „neturiu kodo" → the address card's step if a part is held (when the
   address path is spent: `nothing_found`), else `not_client` │ „taip" or the code
   talked about → asked again in other words │ an address → the address way
the whole address is asked again (`address_again`, once a call) after `ident_retry_after_stale`
   turns in a row in which the caller gave address parts and nothing new came of them („99",
   „99"; „nežinau" does not count). Compared with what was held when it was asked: the same
   address (a city added to the street held is the same), or „tas pats" said as words, never
   „ne tas pats" (`ident_same_address`) → `ask_code` led by `address_same`
   („Išgirdau tą patį — tokio adreso neradau. …") │ another address → the registry again │
   „ne" → `ask_code` │ a question / refusal → explained, asked again │ a bare yes, a name, a fact
   out of turn → asked in other words, at most `ident_address_again_asks_max` times, then the
   code │ a code, a city we do not serve, a goodbye → their own paths. After it, parts that lead
   nowhere again, or „nežinau" to the code, → the code once more, then `nothing_found`. The code
   asked this way marks the address path spent until something new is heard
   ▼
resolve_address(apply=False) with every part heard (no street and no locality: not asked) ─► address card (per part: confirmed /
   found / heard / choices / not found / needed) ─► next step from the `resolution` statuses (§10):
   city ambiguous → which village / locality │ city not_found → closest served ones,
     none close → say what is served (`locality_unserved`)
   street not_found → the locality │ not_in_city → „radau X kitur — ar ten?" or the street again
   street unclear (or narrowed: `loose_street` in the known locality) → offer 2–3
   house / flat not given → ask │ not found → ask digit by digit (`house_again`,
     `apartment_again`) │ found → read back, yes/no
   house not found again: the same number on the same street (`identify.houses_missed`, per
     street; „4040" to the house question is 40), „jau sakiau" (`ident_said_before`), or
     `ident_house_again_asks_max` asks on that street (`identify.house_again_asks`)
     → the next path, led by `house_none` („Namo 40 gatvėje Žemaitės g. nėra — tokio namo
     neradau."): `address_again` → `ask_code` → `nothing_found`. Any move from the house
     question to another path while the house is not found has the same lead. A flat added to
     that house („Žemaitės 40, butas 2") is the same address. The street's other houses are
     never listed (the caller did not say them)
   nothing else applies and no customer at the address → ask the exact numbers (`no_contract`)
   a word kept as the street only in a known locality and never a name or a relation
   („Petras, nuomininkas")
```

Steps (`rule` = `identify.<step>`): `offer`, `note_confirm`, `ask_code`, `code_go`, `code_offer`, `code_miss`,
`city_not_served`, `address_again`, `more_info`, `ask_service_address`, and from `identify/card.py`
`address_confirm`, `ask_address`, `ask_locality`, `ask_village`, `choose_locality`,
`locality_unclear`, `locality_unserved`, `locality_elsewhere`, `ask_street`, `choose_street_one`,
`choose_street`, `ask_house`, `house_elsewhere`, `house_again`, `ask_apartment`,
`apartment_again`, `no_contract`.

Progress (a part added, changed or surer) resets `identify.stale_turns`; a partial address never
ends the call. The phase gives up on a goodbye, a second refusal in the caller's own words, or
`ident_no_progress_max` turns with nothing new (`nothing_found` when the address and the code were
both tried, `identify.address_spent`; else `no_progress`). A refusal read only by the LLM reader is explained
but not counted; a yes read only by it commits nothing (a pending phone offer is asked again).
The same holds for a no (D-23 symmetry, T21): a yes or a no to a
confirming question (`ident_confirm`: the read-back, a noted part, the phone's or the code's
offer) acts only on the caller's own word („taip", „ne"; „nes", „nesgi" are not a no) and only
when the model, asked because the answer is longer than `fast_read_max_words`, does not say the
opposite; a model-only yes or no, or the two disagreeing, asks again.

**Not giving up before the caller (T21, both paths).** A customer found by the code is offered
with its address („Pagal jį radau adresą X — ar paslauga neveikia šiuo adresu?"); a no asks where
the service fails (`ask_service_address`) and the code found is remembered
(`identify.code_declined`). Before `nothing_found` ends the call the caller is told what was not
found and asked for anything more (`more_info`: another address or the code), at most
`ident_more_info_max` times; something new (a part, a code) resets the counters and the search
goes on, nothing new ends the call with words that say what was tried.
The call then ends with one of these phrases:

| Give-up | Phrase | Record |
|---|---|---|
| an address part heard, not refused, caller ID known | `identification.phase.give_up` | `unidentified_reason=callback_requested`, review (variant A; not a ticket, D-14) |
| an address part heard, not refused, no caller ID | `identification.phase.give_up_no_number` | derived as in §3 |
| the address asked again and not found, and no code (none, not found, or asked enough), and `more_info` brought nothing new — `nothing_found` | `identification.phase.give_up_nothing_found` („{found} Pagalbą teikiame tik mūsų abonentams…"; `{found}` says what was tried: `found_neither`, `found_no_address`, or `found_code_declined` when the code found a customer whose address the caller declined); no caller ID: `…_no_number` | `callback_requested` as above; no caller ID: derived as in §3 |
| nothing heard, or the caller refused | `identification.no_location_goodbye` | derived as in §3 |
| no account code and nothing to find, or the code not found `account_code_miss_max` times | `identification.not_client_goodbye` | derived as in §3 (no callback) |

The step goes out as a directive whose written words are also its `fallback`: the speaker sees
only the address card and the goal (no case, no knowledge base — `_kb_answer` is off before
identification), and a reply that loses the step or asks about the fault, the equipment or the
name (`ident_offgoal_words`) is replaced by the written words (`speak/step_check.off_goal`).

**Who leads the turns around the phase.** Before it takes over (no problem and no address part
yet) the problem gate leads (`identification.free_reply` → `ask_problem` / `problem_gate`, intake,
D-26): it asks only for the problem; a name said meanwhile goes to the notes. A fault said
without its service („dėžutė neveikia", vocabulary `problem_fault_verbs`; bare „neveikia" is no
internet trigger) asks the choice `problem_service` „Kas neveikia — internetas ar televizija?"
(options: the `service` of the catalogue's solve types, words `problem.service.*`; the type taken:
`service_default`). The model's service guess for such words is set aside. A service named is
taken; „abu" takes the first and files the others as secondary; anything else (a yes, „nežinau",
an address — noted —, a name) asks once more, then after `problem_service_asks_max` the line is
checked (`internet_down`, „Gerai — žiūrėsime visą jūsų liniją."). The choice is answered only on
the turn right after it; a goodbye or a refusal goes to the end-confirm. A greeting is answered
once; one said again counts toward `problem_gate_max_turns`, so the gate ends with its own goodbye
(`no_problem_goodbye`). The stuck backstop (row 18) stays silent while the gate leads: no address
was asked, so it neither offers the account code nor says a contract was not found. The turn in which
the gate commits the problem (the classifier's label, or a yes to its guess) is planned by the
phase at once: its first step (`identify.offer` or `identify.ask_*`) goes out in that turn. A yes
to „another address?" (row 3.4) reopens identification and leaves the turn to the phase, which
asks its first step (one `identify.address_confirm` when the new address was named) in the same
turn.

**A change of address starts the diagnosis over** (`reopen_identification`): the Case is a new
`CaseState`, and the line's action counts (`update_mac`, `reset_port`, the simulations) start again,
because the „once per call" guards protect one customer's line. The news dialogue (`ClosingState`:
a debt dispute, an offer to register) and a request's ticket type start over too. What the caller said between the
identification and the change is about the address they left (`intake.other_address_at`,
`agent/intake_story.py`): it stays in `heard_utterances`, which the rules count turns by, but gives
no fact, symptom or ticket word. The problem, the caller's name, the anamnesis and what was said
before the first identification survive; so does the conversation text the model sees. The name is
known, so the new address's result (a debt, an outage, a finding) goes out in the turn that confirms
the address.

---

## 5. Decide — one plan per turn

### 5.1 The TurnPlan (`decide/plan.py`)

```
TurnPlan
 ├─ owner      intake | identification | inform | side_topic | diagnosis | procedure | ticket | closing
 ├─ rule       which rule fired, e.g. case.ask, ticket.capture_phone
 ├─ action     tool | register_ticket | append_ticket | close | none   (+ name, args)
 ├─ say        phrase (locale key or engine text) | directive (English goal for the speaker) | none
 ├─ awaiting   the fact / step / question we now wait for
 └─ redecide_after_action   look, then decide again in the same turn
```

The plan is shown live in the dashboard's “brain” panel and traced as `turn_plan`.

### 5.2 The rule chain (`decide/policy.py`)

Before the chain, `rules/intake.apply_readings` turns what perceive heard into decisions (the
holder clarification; the primary problem, boundary types, a secondary problem). It plans nothing.
Then the first rule that returns a plan wins:

| Row | Rule | Owns the turn when |
|---|---|---|
| 1 | `dialog.greeting` | the first turn: greeting, AI disclosure, `preflight_phone` |
| 1.5 | `dialog.unheard` | a bare yes or no over a question the caller never heard: the unheard words are said again, once |
| 1.7 | `dialog.react` | the turn was only asides: the reaction, then the question that is out; no limit is spent |
| 2 | `closing` | the case is closed: reopen, read back a new phone number, goodbye |
| 2.5 | `tools.unavailable` | a tool failed: its manifest fallback (ticket / end the call) |
| 2.8 | `dialog.wait` | „palaukit“ and no answer to a contact or identification question: the question stays out (`step_doing_max`) |
| 2.9 | `person` | a request for a person or a technician: why, then go on together or register (`person_*_max`) |
| 3 | `ticket` | the contact dialogue (phone, hours) is open |
| 3.4 | `identification.reopen_confirm_answer` | head guard: answer to the address-change question; a yes reopens identification and row 3.5 takes the turn |
| 3.5 | `identify` | the phase holds the call (§4.2) |
| 4 | `dialog.end_confirm_answer` | head guard: answer to “really end?” / “register the fault?” |
| 7 | `dialog.farewell_mid_process` | head guard: goodbye or refusal mid-process (arms a confirmation, never closes); one only the model heard during a fix first repeats our question (`dialog.not_heard`) |
| 7.5 | `identification.name_confirm` | head guard: answer to “did I hear your name right?” |
| 8 | `identification.caller_intro` | head guard: the caller's name and relation |
| 10 | `identification.address_correction` | head guard: an identified caller names another address |
| 20 | `stage` | always plans (below) |

**Head guards (rows 3.4 and 4–10) return no plan.** They change state and mark `turn.head_owner`; later
guards then skip, and row 20 plans the turn. They and row 2 read the caller through the
understanding layer (§6, free turns).

```
stage.plan   not identified → identification.free_reply
             identified     → ensure_diagnosed (telemetry) → side topic → inform news close →
                              case_rule.plan → else free reply
             then the scripted reply layer (rules/reply.py), unless the words are committed;
             on case.* plans its diagnosis.* and procedure.* scripts are discarded
```

Rule files: `decide/rules/*.py`. `case_rule.py` is where the diagnosis runs (§5.4).

### 5.3 Gate, question, contradiction

- **Gate** (`decide/gate.py`) drops an action that is forbidden by `policies.yaml` (the list is
  empty today), calls a tool that has no manifest (and is not `preflight_phone`), or closes with an
  unknown reason. The words stay; the rule id gets `.gated`. It checks **neither the registration
  reason nor consent**.
- **Registration reason** is checked at the entry: `execute/ticket.request_ticket(reason)` →
  `contract/registration.check` refuses a reason not in `knowledge/registracija.yaml`. Paths without
  the contact dialogue use `registration.mark`. A registration that reaches `register_ticket_from_state`
  without a reason is traced as a warning, marked `nebaigtas`, and the ticket still goes out.
  Each reason names its `grupe` and `tipas`, a review reason also its phrase (`klientui`) and
  question (`paklausti`); `loader.validate` checks them at start.
  The `sutikimas` field of that file is not read at runtime: consent is obtained in the
  dialogue (offer modules and `*_consent` detectors, D-16).
- **One open question per call** (`decide/question.py`), owned by safety > ident > ticket > walker;
  re-asks are counted.
- **The question book** (D-31, `decide/asked.py`): the asker calls `ask(state, id)` while it plans,
  the execute node commits it once the reply is spoken (`dialog.asked`: id, owner – a phase or
  `case`, turn, asks). Only the asked question reads the next answer (`dispatch.open_question`,
  `may_read`); a standing question reads a turn no asked question owns; the Case reads only its own
  turns, other turns' fault facts are overheard notes. At the end of the turn the book traces
  whether the question out was answered or asked again (`asked answered / asked_again`). Tests
  fail on `asked_mismatch` (a question open but not asked) and `asked_over_cap` (one question
  asked more than `question_asks_max` times in a row: its own limit and phase exit are missing).
  A question cut off or trimmed out of the reply is marked `unheard`: a bare yes or no is not its
  answer. The Case asks its step again; any other question is said again by `dialog.unheard`, once,
  without spending its own limit, and not at all when the caller heard it in the reply before
  (`AskedQuestion.known`). A Case question that did not fit is added to the reply
  (`postprocess._question_left_out`), so it counts as heard.
- **Contradiction** (`decide/hypothesis.py`): one open doubt at a time, confirmed with the caller
  before anything changes. Two kinds are asked by the reply layer (`decide/rules/reply.py`):
  `conflict` quotes both readings (“you said X, now Y — which is it?”), `flip` checks a volunteered
  story-flipping fact (“just to check — X. Is that right?”). It is written off, unasked, when
  another engine question is open, there are no prepared words, or (`flip`) the ledger has the
  fact by then.
  - **On the fault path** the Case holds its question or instruction while a doubt is due and takes
    back the standing step's marks, so the reply layer asks the doubt. Engine actions, escalation,
    closing moves and a technician demand go on; if such a Case move discards the question,
    `stage.plan` marks it due again. `asked` therefore means the question is in the reply.
  - **The turn after**, the words answer the doubt only: neither the Case's step nor the context
    read of another pending fact takes them.
  - **A `flip` answer** commits the parked value on a stated yes or the same value said again; a
    no, another value (that one lands), an unclear answer, a question or a goodbye leaves it out.
    A weighed value is not raised again; said once more, it is taken.

### 5.4 The Case — how a fault is diagnosed (`case.py`, `decide/rules/case_rule.py`)

The Case is a **pure function of facts over cards**.

```
              facts (telemetry · CRM · caller · modules)
                               │
                               ▼
     judge every card:  matched │ possible (a fact unknown) │ ruled_out
                               │
             ┌─────────────────┼──────────────────────────────┐
             ▼                 ▼                              ▼
   a matched NEWS card   exactly one matched,          several possible
   (outage, debt, …)     none possible                 → learn the fact that
   → INFORM              → SOLVE: first solution        splits most candidates
                           branch whose `when` holds     (cheapest source first:
                                                          probe → module → ask)
             nothing open / nothing left to learn → ESCALATE (unclear_fault ticket)
```

- An **unknown fact never counts as false**.
- **Facts are learned cheapest first**: a telemetry probe (`knowledge/signals.yaml`), a module that
  produces it, or a question from the card's `needs`.
- **Solving** runs one module step per turn (`modules.py`). Each step can be skipped when already
  achieved (`done_when`), not applicable (`skip_when`) or gated (`run_when`); `verify` steps re-read
  telemetry and must agree with the caller's own answer.
- **Re-check every turn**: a new fact that rules out the active card drops it.
- **The step cycle** (contract 6.4, T39): one instruction, then the caller's turn decides.

  ```
  instruction out ── note what the line shows for the next action's `requires` (case.line_at)
        │
        ▼ the caller's turn
  „palaukit, tikrinu" / model status doing ─► no step fact written (perceive: step_held),
        │                                     written „Gerai, palauksiu.", step stays open;
        │                                     step_doing_max 3 → the step's usual help
  the line changed after the instruction ───► step done even if the words read as a side
        │                                     question (stage keeps the Case's turn)
  a said fix whose run_when stopped holding ► the fix took (fix_took); the check after it runs,
        │   on a fact the fix `changes`          reading past those facts only (case.fix_said)
        ▼
  own action (bind) → port reset → check, in ONE turn (redecide_after_action, plan_redecide_max 5);
  written „Matau linijoje jūsų kompiuterį — pririšau…" only when the tool answered success
  (turn.tool_ok); with no traffic yet it goes first in whatever reply the turn ends with. A hop
  budget that ends the turn at a silent action says the last action words (turn.action_say)
  ```

  The agent speaking first while the caller is silent (K9) is not built: a change on the line is
  seen at the caller's next turn.
- **The clarifying ladder** (contract 2.1, T48, `rules/clarify.py`): one way to ask again after an
  unclear answer to any fault question, in the engine's written words (`case.clarify.*`).

  ```
  answer ─┬ clear ───────────────► the fact, the next step; the ladder closes
          ├ „palaukit" / a question ► waited for / answered; no rung climbed
          ├ news ─────────────────► written; the ladder starts over (clarify_rounds_max 3)
          └ unclear ─► 1 remind ─► 2 choice ─► 3 another way ─► 4 out
                       (only what they said)                    ├ the card can go on: its assumption,
                                                                │   the ticket says what is unclear
                                                                └ neaiskus_rezultatas | nesusikalbame
  ```

  `case.clarify` is the only counter. Its key is customer + fault + solution + step + guide step +
  question, so no other question inherits it; `clarify.close` also drops the reminder
  (`case.confirming`) and runs on every way out (next step, card dropped, another address, a call
  reopened after „solved"). What stayed unclear is kept in `case.not_clear` for the last words and
  the ticket. The reason per question and the patient steps (the caller's own device, which keep
  `_guided_variant` and the `guided_*` limits) are in `knowledge/clarify.yaml`. Silence has its own
  path (`silence_repeat_max`, `silence_before_last_chance`). `case_questions.problems()` stops the
  service at start when a fault question lacks a reaction or a text.
- **Module question with context** (`ask_first`): a module may carry a second question key used
  when the card step before it did not run — the bridge consent carries the conclusion itself
  when „Ar turite kompiuterį?" was not needed.
- **Failure**: `on_fail` once, then the fault is marked spent and the Case reopens — another card
  may still fit.
- **Patience**: a fact asked twice without an answer is assumed (`needs.assume`), explained
  (`critical`) or marked unavailable; an unclear answer goes up the ladder. Limits are in `knowledge/limits.yaml`.
- **Escalation**: `escalate.only_after` forces phone work first (e.g. reboot before a technician);
  the conclusion is spoken on its own turn, then `execute/ticket.request_ticket(reason)` with a
  reason from the closed list in `knowledge/registracija.yaml`.
- **Narration** (contract §2.5, T32): the engine composes what the agent tells about the Case and
  passes it as a directive; the model only words it.

  | When | What (`state.turn.directives`) | Source |
  |---|---|---|
  | a card is settled | the engine's own sentence before the first question („Patikrinau liniją — … Panašu, kad …“), said as written and owed after a barge-in; `findings` for the model only when a card has no such words | `_announce_finding`, `verdict.<fault>.told`, `execute/say.py` (T40) |
  | several cards open, first question | `findings`: the line facts, no conclusion | `knowledge/narration.yaml` `line_facts` |
  | a card dropped (spent or ruled out), next narration | `findings.anksciau`: „Tai nepadėjo, vadinasi, bėda ne X.“ | `case.dropped`, `verdict.<fault>.not` |
  | before a step | „Why this step“ on the card | `step_why.<module>` or `needs.<fact>.why` |
  | before a ticket | `summary`: done, meaning, not done, why a technician | `_summary_words`; reasons not done from `narration.yaml` `missed` |

  After the bridge the line facts are about the computer: a bound computer is recorded as
  `line_device=computer` and the glosses `fact_on.computer.*` are used (#153).

  A `missed` rule with `chosen: <fact>` („you chose …“) holds only when the caller gave that fact
  to its own question: a value a module's `answered_when` worked out is in `case.derived` (#131).

---

## 6. Perceive — reading the caller

Reading is a ladder: **cheap and certain first, the model only when needed** (stage 6b cut LLM
reads by 65 %).

```
utterance
   │
   ├─ 1. engine readers (perceive/perception.py  fast_read / _engine_read)   no LLM
   │      ≤ 6 words, no confusion: phone & hours in the ticket dialogue, problem keywords,
   │      identification answers, thanks/goodbye, backchannels (“mhm”), a module step's own
   │      closed answer set (detectors + vocabulary.yaml)
   │
   ├─ 2. one merged LLM read                                                  LLM, JSON
   │      perceive/parts.py – every part of the turn {kind, about,
   │      value, quote, hedged}; parts without the caller's words dropped, a value taken back later
   │      in the turn left out, the rest projected to the shape below (`Perception.parts` keeps all)
   │      facts {key: value, quote}, type (answer/question/deviation/confusion/contradiction),
   │      step answer, knowledge document pick, ticket answer, problem label
   │      → values checked against the allowed sets; facts without a verified quote dropped
   │
   └─ 3. ingest (perceive/evidence.py → ledger.py → case.facts)
```

**Ticket contacts are grounded.** A ticket-answer value (phone, hours) reaches the ticket only
when the caller's own words carry it: a phone's digits must be in the utterance (as said or after
`normalize_numbers`). For the hours, a clock time read from the caller's words (`hours_words`) is
final; a „bet kada" or part of the day may be narrowed by the reading only when it is made of the
caller's words (its numbers said, its words sharing their stems). A said number other than the caller ID is read back
(„Užrašiau {phone} — ar teisingai?") and lands on the ticket only on a yes; a no asks for it again.
The same read-back runs after the registration (`decide/rules/ticket_amend.py`): a new number
said after „Užregistravau" is appended to the ticket only on a yes; the number already on the
ticket (or the caller ID) changes nothing; a goodbye or a hang-up at the read-back leaves it on the
ticket as an unconfirmed note (the finalizer writes it) and the contact stays. A question at
either read-back is answered and the read-back repeated (the context card carries it); a yes
counts only if the last reply said the number again, otherwise the read-back is asked once more.

A `same_number` reading from the LLM takes the caller ID only when the caller's own words say so
(`understanding/rules/ticket.says_same_number`; a question never agrees); otherwise the number is
asked again. An LLM `refusal` of the registration only asks for confirmation; cancelling takes the
caller's own words.

**The understanding layer (D-29; the one way callers' answers are read since T33, N4a).** An engine question
declares an `Expectation` (what it waits for, the refusals it tells apart, the kinds that would
open a one-way door here, what the caller may say out of turn); the layer returns a `Reading`
(`AnswerKind`, value, quote, source, confidence, side facts). The engine acts on it through the
question's handler, one per kind, and does not read the text.

```
perceive: dispatch.open_question(state) ──► understanding.read(expectation, text)
            ① rule readers (understanding/rules/)    strong → final, no model call
            ② one LLM call, role `reader`             only when the rules were not sure
            ③ validator (understanding/validate.py)   quote in the text, value from the
               caller's words, choices; an LLM-only kind in `irreversible` or a low
               confidence → UNCLEAR (the engine asks instead of acting)
            ④ guard (understanding/guard.py)          a kind in `irreversible` on words that do
               not stand → UNCLEAR with the reason in `notes`
          state.turn.reading  (trace `understanding_reading`)
decide:   reading_for(state, question) ──► dispatch(question, reading) ──► handler[kind]
                                                                         (mixed → question.mixed)
```

**The guard before a one-way step (D-32, `understanding/guard.py`).** Registering, ending the call and
„it is fixed" are taken only on words that stand: not taken back later in the turn (a correction, a
„palaukit"), not doubted, heard by the word readers, about the same thing. It reads the words, never
the model, so it holds for both turn readings.

| Step | Where the words are checked | Held → |
|---|---|---|
| solved (`restored=yes`) | `ledger._held`: the fact is not written, nor shown on the speaker's card; `turn.held_fact`, trace `facts held=…` | the clarifying ladder (§5.4): asked what they mean, then the ticket `neaiskus_rezultatas` with what stayed unclear; said out of turn: `case.confirm` once per branch (`case.guard_asked`) |
| paid help, call back later (`fix_wanted`, `later_agreed`) | the same | the question again, up to its cap |
| register, from an offer in a fix | `guard.read_offer` (`case.phone_work_offer`, the away offer) | asked once more (`case.offer_unclear`), then the step the offer left |
| register or end, from a layer question | `irreversible` of its `Expectation`, `guard.check` in `reader.read` | the question's UNCLEAR handler and its cap |

`tests/contract/test_one_way_calls.py` lists every call that registers or ends a call and fails on a
new one: it is guarded, or no answer of the caller decides it.

**Waiting.** „Palaukit", „einu", „dar ne prie jo" (`detectors.doing_mark`, `asks_us_to_wait`, a `waiting`
part) holds the open question: `turn.step_held`, no fact, no step moved, no `stuck_count`; said once
(`case.wait_doing`), then `case.wait_still`, up to `step_doing_max`. A contact or identification question
waits in its own row, `dialog.wait` (§5.2). An agreement alone („gerai") to an instruction, or to a
question that asks for an action first (`acts_first` in its module), is a wait too. A `case.confirm` the
caller left with a wait is answered only by a bare yes or no; other words are read afresh.

A yes or a no with more in the same turn („Ne, Tomas", „Taip, turiu dar klausimą") carries the
signal `mixed` (`reader._mixed`, `detectors.carries_more`). Every question declares its mixed-turn
handler: its own (`closing_turn`, `inform_wrap`: the caller has more, no goodbye) or `BY_KIND`
(its kind handler reads the rest); `dispatch.check()` refuses a question without one, as it
refuses one without a handler per kind.

Moved so far (T20): the ticket contacts — `ticket_phone`, `ticket_hours`, `phone_readback`,
`ticket_cancel_confirm` (`decide/rules/ticket.py`) and `post_registration_readback`,
`post_registration_phone` (`decide/rules/ticket_amend.py`). On a contact turn the reading
**replaces** the merged perception call: the side facts come back as the turn's facts, and a
finding among them reopens the fix (`case_rule.reopen_on_facts`) before the handler runs. Since T22
`ticket_cancel_confirm` reads with the model like the other contact questions (a no, a refusal or
a cancel only the model heard is never acted on: the question is asked once more, then the
registration resumes). `post_registration_phone` stays rules-only: it does not replace the
perception call, so a model call would be one more per closing turn, and a number the rules miss
has fewer than six digits, which the model's reading could never ground.

Moved in T21: identification. Its questions are families, the step is the expectation's context:
`ident_confirm` (address_confirm, note_confirm, offer, code_offer), `ident_choice` (a locality or
a street from those offered), `ident_part` (a part of the address asked), `ident_code`,
`ident_again` (address_again, more_info), `ident_city_unserved`, and `name_confirm` (the name read
back, `decide/rules/name_confirm.py`; the holder's exact name given to the name question is not
read back, K8 — `perceive/caller.holder_name_exact`, and an objection on the next turn opens the
read-back). A house number the registry does not know is tried as a house and a flat („25, 45"
heard as 2545, `perceive/slots._split_house`) and taken only when one split finds a contract. A reading carries `parts` (city, street, house, apartment,
account_code, name, with their quotes; the validator checks each part and drops one the caller's
words do not carry) and `signals` (`same_address`, `said_before`, `spelling`, …). The rule reader
is `understanding/rules/identify.py` (the language helpers moved there: yes / no words, the
account code, places, spelling); the mechanics stay in code (`decide/rules/identify_mech.py`:
the registry resolve, the card's next step, the commit, give-up). The identification questions do not replace perception and are read when
the phase takes the turn (`lazy`, `dispatch.read_now`), with the one reader call only when the
rules were not sure (`IDENT_READER=off` keeps it rules-only).
A sound-only yes with a hesitation („Mhm nu", `perceive/detectors.is_hesitant_yes`) confirms
nothing: the address, the name and the number read-back are asked again; a bare
„Mhm" and „Nu taip" stay a yes. A reply about the fault („Lemputės dega",
`perceive/caller.reports_the_case`) is no new name at the name read-back.
Moved in T23: the free turns — the turns that answer no engine question of their own or cut
across any of them. `end_confirm` („Ar tikrai norite baigti?"), `end_ticket_offer` („Ar užregistruoti
gedimą?"), `reopen_confirm` (another address), `caller_name` (who is calling), `free_turn` (a turn
mid-process: a goodbye, a REFUSAL `stop` or `cannot_now`, a question) and `closing_turn` (after the
case is closed). The rule reader is `understanding/rules/free.py`; the handlers are in
`decide/rules/head.py` and `closing.py`. Signals carry what a turn says in passing: `works`,
`other_address`, `ticket_demand`, `still_down`, `goodbye` (with a question), `names_self`,
`address`, `not_a_name`. These questions call no model: their readings (`dispatch.read_free`,
cached per turn in `turn.free_readings`, apart from `turn.reading`) are the rules', and where the
rules found no kind (`rules_nothing`) the turn's perception call may add a QUESTION
(`understanding/free.py`) — it carries no quote, so it never gives a kind that acts. A question
said with the fix's result („Gerai, ačiū, veikia. Alio, kada …?") keeps the Case's turn and is
answered alongside (`stage._result_with_a_question`, eval S4b).
Moved in T25: the problem gate — `problem` (what the call is about, before identification) and
`problem_confirm` („Ar gerai suprantu – …?"). The rule reader is `understanding/rules/problem.py`
(the catalog's triggers; a denied problem is a weak NO the model may read past; a yes / no read as
words, both ways alike), the handlers are in `decide/rules/problem_gate.py` (named rules
`problem_gate.guess`, `.boundary`, `.limit`, `.read`). The model's word on the problem is this
turn's perception label when the merged call read this utterance (D2), else one classifier call
(`classify_problem_llm`, its own prompt, over the last `problem_classifier_heard_tail`
utterances) — the family's `model_read`, called by `read()` in place of the reader call. The
validator turns the model's confidence into a kind (D1): at or above
`problem_llm_commit_confidence` a value taken, at or above `problem_llm_confirm_confidence` a value
with the note `confirm` (the type's confirm question is asked), below it UNCLEAR; a type outside
the catalog is OTHER_ANSWER. An unclear answer to the confirm question is asked once more
(`problem_confirm_max_asks`); a no lets the guess go and it is not asked to confirm again in the
call (`intake.problem_denied`). Both questions are `lazy`: read when the turn reaches the gate.
Moved in T26 (the rest of N2): the debt dialogue (`decide/rules/requests.py`) and the reply
layer (`decide/rules/reply.py`). Four questions, rules only, `lazy`, read through
`dispatch.read_free`: `debt_news` (a turn after the debt news: a dispute or a request for a person
is the VALUE), `debt_facts` (one missing detail at a time: „Kada mokėjote?", then the sum,
then the way; the detail asked is `closing.debt_part_asked`), `debt_offer` („Ar užregistruoti?") and `inform_wrap` (the turns
after the news). The rule readers are `understanding/rules/debt.py` (parts `when`, `how`, `amount`,
`bare_amount`, `first_amount`, `said` — the caller's words for the ticket note; signals `dispute`,
`handover`, `paid`, `asks`) and `understanding/rules/inform.py` (signals `asks_news`, `asks_fault`, `handover`,
`wants_more`, `content`, `question`; reader `wrap_handover` for the outage offer). A question
after the news that is not about the fault is passed through with its knowledge-base card
(`dialog.question_passthrough`) and still counted toward `wrap_turns_max`. Each open state has its asker, its closer and its cap: each detail is asked
`debt_part_asks_max` times and all of them `debt_claim_asks_max` times, then the offer reads back
what is known; the offer is answered only on the caller's next turn (`debt_offer_asked_turn`) —
after a turn another rule took („Dėl kokio adreso?") it is asked again (not counted toward the
cap); a detail corrected with the yes („Ne, 49 mokėjau. Taip, registruoti") is recorded first; questions and details to the offer are answered up to `debt_offer_explain_max`, then count as
unclear; past `debt_offer_clarify_max` unclear answers the offer is left `unanswered` (nothing
registered, the wrap-up goes on). The sum of the debt and the last payment are said by the engine when asked
(`inform.debt_figures`) and only then are on the narrator's card (`closing.debt_told`, K11). After
the news the engine also answers a request for a technician (`inform.technician`: explained once,
then the registration offer) and the time of the repair (`inform.when`, once), from the
`technician_key` and `when_key` of `knowledge/inform.yaml`; an answer to „Ar dar kuo galiu padėti?"
that is a „ne" or a thanks with a few garbled words (`wrap_garbled_words_max`) ends the call.
A yes means „more" only while the engine's „Ar dar kuo galiu padėti?" is the
registered question (`wrap/anything_else`, layer only; its owner is outside the contradiction
rule's yield list), not by the words of the last question. After the news (T29,
`decide/rules/wrap_handover.py`, layer only) a request for a person („sujunkite su žmogumi", the
`inform_wrap` VALUE with the `handover` signal, ahead of a question or a wish for more) is the
engine's: after the debt news the debt dialogue offers to register it, after the outage news the
`wrap_handover` question does (yes → registration reason `zmogaus_prasymas`, ticket
`call_unfinished`; no, unclear, a question and a turn another rule took handled as in the debt
offer, with `handover_offer_clarify_max` and `handover_offer_explain_max`); fresh offers after the
news are capped by `news_handover_offers_max`, a later request is told a person is reached only
through a registration. Every wrap-up turn that does not end the call is counted
(`closing.wrap_turns`) — the narrator's reaction, a question (no longer passed to the narrator
ahead of the wrap-up), a wish for more, „anything else?" and the news said again (the engine's
reminder once; a later question about the news is answered by the narrator from the facts); past
`wrap_turns_max` the engine offers to register once — goodbye only after an offer was turned down
or the offers are spent — and turning that offer down ends the call. A silence goodbye
the caller spoke over leaves the wrap-up one turn. The reply
layer reads the free-turn reading's signals (`asks_address`, `bare_negation`, `question` — rules
only, the perception call's question passes no turn to the narrator —, `spelled`, `help_request`,
`asks_news`) and, for a name given unasked, the `caller_name` reading's parts `introduced` and
`relation` (`dispatch.read_quiet`: earlier sentences, no trace). „Niekas neatėjo" is noted by
perceive (`intake.nobody_came_at`).
At start
(`contract/loader._check_questions`) every question must have a handler for every kind, or the
service does not start.

**Analyst** (`analyst/`) reads the whole conversation and returns typed **signals**. It never
writes facts and never talks to the caller; each signal passes guards before it has an effect
(confidence at least `analyst_confidence_floor`, not stale). No signal is checked against a quote.

| Signal | Effect |
|---|---|
| `contradiction` | opens a doubt, if the fact is in the ledger and passes the filter below |
| `already_answered` | opens a doubt of kind `flip` (§5.3), if the value is one a caller can state and was not weighed before |
| `secondary_problem` | the quote is added to the secondary problems; closing asks about it once |
| `off_topic`, `frustration` | tone only, once, on the speaker's card |
| `dead_end` | marks the current Case step as a dead end |
| `wants_technician` | makes a technician offer due: the engine asks first |

**Conflict filter (T07).** A `contradiction` or `already_answered` signal is dropped when the fact
or value is not one a caller can state, the value is the same, or the conflict was already settled.
The question itself is dropped when another question is open or there are no prepared words for its
values, so an internal key or value is never spoken.

It runs only when due (stuck or repeating, ticket or debt turns, or every
`analyst_every_turns`-th turn). `ANALYST_MODE`: `sync` (after the reply), `async` (voice: in the
background between turns, applied next turn), `off`.

---

## 7. Speak — wording the decision

`narrate` speaks in one of three ways:

| `say.kind` | What the caller hears | LLM |
|---|---|---|
| `phrase` | a fixed sentence from `locales/lt/phrases.yaml` (or engine-built text) | no |
| `written` / `committed` | text already prepared by the engine | no |
| `directive` | the engine's English goal, worded by the model in Lithuanian | yes, streamed |

The speak prompt (`speak/node.py`) is assembled as:

```
system   = speak/system.md (+ partials/identity.md, language instruction & fixes)
         + phase block      prompts/phases/{identify | investigate | ticket}.md
         + skill            prompts/skills/<skill>.md   ← chosen by speak/skill.py
           (few-shot examples expanded from locales/lt/examples/*.md)
           — kept byte-identical between turns so the provider's prompt cache stays warm
summary  = fixed-format summary when history overflows (no LLM)
history  = last 10 messages
card     = context card (speak/context_card.py): facts, step, goal, open question, KB passage
```

**Skills** (11, by situation): `ask_identity`, `identify_step` (the identify phase's one address
question: nothing about the fault, the equipment or the account), `ask_fact`, `instruct_step`,
`explain_finding`, `inform_news`, `answer_side`, `reexplain_confused`, `sum_up`,
`ticket_offscript`, `goodbye`.

**Output guard** (`speak/guard.py`, `speak/postprocess.py`): releases whole sentences only, stops
after the first question or ~200 characters, **drops a promise nothing backs** (“I'll register…”
with no ticket decided), fixes Lithuanian words from `locales/lt/kalba.yaml`, trims to 280
characters. Barge-in cancels the stream between tokens. It also drops a sentence that claims a
diagnosis (`unbacked_diagnosis`) unless the caller is identified and a network check exists. A
promise that someone will call or get in touch (`execute.ticket.unbacked_contact`) is dropped unless
a registration is running or done, the Case summed up for one, the call was noted on an open
ticket or a callback was taken down (an open ticket for another matter backs nothing); a restore
or contact time (`unbacked_time`) unless the same time is in the news told or the business facts
the speaker was given — a clock time is judged alone, and „šiandien" or „valandos" beside a
clock-time ETA says it again (a time alone, „palaukite 2 minutes", is no claim). The reasons are
traced (`reply_guard`); when every sentence was dropped for a callback or a time, the caller hears
`system.no_promise` instead of silence or a second generation (`speak.node.withheld`); a dropped
registration or finding keeps the empty-reply path.

A Case question the reply left out (the model skipped it, or the length limit cut it) is added in the
step's own words (`postprocess._question_left_out`, `reply_guard` reason `question_left_out`), so what
is booked as asked was asked; not while the caller asked to wait.

**Held replies.** When the plan carries written words as `say.fallback` (identify steps, guided
Case steps), the reply is not streamed: `speak/step_check.lost` replaces it with the written words
if it is empty, lost the question or a quoted name, or kept under half of the step's words;
`off_goal` does the same for identify steps, and `lost_lead` when the plan's “the last step did not
help” lead is gone.

---

## 8. Every LLM call

The calls in the table go through `services/llm/client.py` (litellm) with a role. The streamed
`speak` call passes no role to the client, so `observe_llm_calls` never sees it; its `llm` trace
event is written by `speak/node.py`, and not for a reply cut by a barge-in or an error. Outside the
table: a 1-token warm-up call straight to litellm (not traced as `llm`, not counted), and the
caller model in `eval/fuzz.py`.

| Role | Where | Prompt | When it runs | Model |
|---|---|---|---|---|
| `perception` | `perceive/parts.py` | `prompts/sensors/turn_parts.md`, `knowledge_route.md` | turns the engine readers could not read | `PERCEPTION_MODEL` → `LLM_MODEL`, t=0, ≤ `parts_max_tokens` 400 |
| `reader` | `understanding/reader.py` | `sensors/reader.md` + `sensors/reader/<question_id>.md` | a turn at a layer question (§6: ticket contacts, identification) the rule readers did not read for sure; replaces the merged perception call at the ticket contacts | same, ≤ `reader_max_tokens` 200; json_object (`READER_RESPONSE_FORMAT=json_schema` sends the schema) |
| `problem_classifier` | `perceive/nlu.py` → `classifier.py` | `sensors/classifier.md` + `problem_classifier.md` | problem still unknown and keywords failed | same, ≥0.8 commit, ≥0.5 confirm |
| `analyst` | `analyst/node.py` | `sensors/analyst.md` | when due (§6) | same, t=0.2, ≤700 tok |
| `speak` | `speak/node.py` | §7 | `say.kind = directive` | `LLM_MODEL`, t=0.2, ≤150 tok, streamed |

**What the engine checks on each output:**

| Role | Checked | Not checked |
|---|---|---|
| `perception` | turn type, fact keys and values against the allowed sets, the quote is in the utterance; hedged facts held; an uncorroborated flip of a client fact dropped; a model-only step answer capped and confirmed; a problem label outside `intents.yaml` dropped | whether a quote supports its value |
| `reader` | the kind is one of the 8; the quote is in the utterance for yes / no / value / refusal / farewell; a phone or hours value from the caller's words, a choice from the list; side facts from the fact catalog, each with its quote; an LLM kind listed `irreversible` for the question, or confidence < `reader_min_confidence`, becomes UNCLEAR | the `question` and `other_answer` kinds need no quote |
| `problem_classifier` | schema, the label is one of the options; commit ≥ 0.8, confirm ≥ 0.5 | no quote |
| `analyst` | schema, confidence floor, at most 3 signals, staleness, per-signal state guards | quotes |
| `speak` | per sentence: word fixes, unbacked promise, call, time or diagnosis; stops after the first question; length trim; held-reply checks (§7) | other factual content |

**Known holes** (state of `e0b7ed2`, `decide/rules/identify_phase.py`):

- a `city` read by the reader's model call is ignored when the slot already holds a value the registry
  found (`llm_part_ignored`); the served-area check reads only the caller's words (rules), so a
  city only the model heard is not checked (T14: left for M3 / intake);
- parts echoed in the last question are confirmed on any turn that is not a no or a refusal,
  including one the rules read nothing in;
- an LLM `no` at `note_confirm` drops the noted address parts without the caller's words;
- `same_number_words` are matched as substrings;
- perception's step status `refuses` is still an LLM path to a refused step (`case_rule.py`:
  explain first, then decline).

**Providers** (`services/llm/endpoints.py`, chosen by the model-id prefix): `scaleway/…` (EU API),
`local/…` (Ollama or any OpenAI-compatible server), plain ids (OpenAI), `groq/…`, `gemini…`.
Current `.env`: `LLM_MODEL=scaleway/gemma-4-26b-a4b-it`, `LLM_FALLBACK_MODEL=gpt-6-luna`.
`gpt-6…` requests are rewritten by `prepare_request`: `max_completion_tokens` instead of `max_tokens`,
`reasoning_effort` fixed at `none` (the model takes `temperature` and tools only then).

**Fallback**: with a fallback configured the primary gets one try with an 8 s timeout; twice-invalid
JSON also switches; when streaming, only before the first token. **Rate limit**: 30 calls/min per
process, 100 per conversation (`services/llm/rate_limiter.py`).

Other models:

| What | Default | Alternative | Files |
|---|---|---|---|
| ASR | Groq `whisper-large-v3` (cloud) | local faster-whisper `small` (CPU) | `adapters/asr/`, `lt_text.py` normalises numbers |
| TTS | **Piper local**, voices Reginutė / Ingutė | edge-tts (Leonas), gTTS | `adapters/tts/`, voices in `models/tts/piper/` |
| Embeddings | `multilingual-e5-small` (384-d, 150 ms timeout) | — | `adapters/retrieval/embed.py` |
| Search | lexical over Markdown files | Qdrant hybrid (`KB_BACKEND=qdrant`) | `knowledge_base.py`, `adapters/retrieval/qdrant_store.py` |

---

## 9. Knowledge — what an instructor edits

All under `agent/knowledge/` and `agent/locales/lt/`, validated at startup by
`contract/loader.startup()` — a broken file stops the app with a list of errors.
`POST /admin/knowledge/reload` re-validates and reloads without a restart.

```
knowledge/
├─ v2/cards/        16 cards, incl. the fallback     WHEN this is the fault, WHAT we still need, HOW to fix
├─ v2/modules/      46 reusable steps                 ask · instruct · action · verify · escalate · inform
├─ v2/equipment/    10 files: router → tplink; computer → windows, mac; phone → android, iphone; device; tv_box
│                   the words for “press the power button”: one action and at most one question a
│                   turn (K12, T40); a phone or computer is asked its system first (`phone_os`,
│                   `computer_os`), and an instruction's „done“ words are the module's `done_words`
├─ v2/ladders/      5 reusable runs of steps: cable, device, isolate, router, wifi
├─ signals.yaml     telemetry signal → fact           what a probe can tell us
├─ intents.yaml     why people call                   solve / register / answer / chat / not ours
├─ services.yaml    internet, tv, phone + dependencies (IPTV and VoIP depend on internet)
├─ ticket_types.yaml  11 types → department, priority
├─ registracija.yaml  closed list of reasons (18), each with its group and type, a ticket may be registered
├─ inform.yaml      how to tell news (outage, debt)
├─ faq.yaml         side questions and their answers
├─ identification.yaml  identification knobs
├─ limits.yaml      every number (patience, lengths, timeouts), each with an env override
├─ policies.yaml    forbidden actions / topics
├─ tools/*.yaml     14 tool manifests: adapter, guards, timeout, fallback, returns
├─ detectors.yaml   meanings for code detectors
└─ verdicts.yaml    legacy verdict flags
locales/lt/
├─ phrases.yaml     every fixed sentence
├─ vocabulary.yaml  keywords for every engine reader
├─ lang.py          Lithuanian language algorithms (code, not data)
├─ kalba.yaml       word corrections after the LLM
└─ examples/*.md    few-shot examples for prompts
rag/knowledge_base/ Markdown docs (troubleshooting, equipment, procedures, FAQ) with tags
```

**Cards today** — all internet (`symptom: internet_down`):

| Fault cards | News cards (inform, no fix) | Engine-named |
|---|---|---|
| `router_hung`, `crc_errors`, `dhcp_silent`, `foreign_mac`, `healthy_to_router`, `link_down_local`, `no_mac_observed` | `active_outage`, `billing_suspended`, `node_fault_unregistered`, `switch_unreachable`, `no_port_data` | `service_not_subscribed`, `open_ticket_exists`, `no_open_ticket`, fallback `unclear_fault` |

How to add a new fault, step by step, belongs to the instructor guide (planned; the current
[instructor/FAULT_PACKS.md](instructor/FAULT_PACKS.md) still describes the old v1 format — see
[STATUS.md](STATUS.md)).

---

## 10. Tools and the outside world

```
plan.action = tool ──► ToolGateway (tooling/gateway.py)
                         1 gate: manifest exists · identified if required · max_per_call · cooldown · hours
                         2 adapter call with timeout (retry only read-only capabilities)
                         3 observation → state (execute/observe.py)
                         4 check declared `returns`
                         5 failure → fallback from the manifest (ask / ticket / end / skip) + ops alert
```

- **Adapters** (`tooling/adapters.py`): `demo_db` (all 14 manifests today), `rag_local`, `fake`
  (tests). The schema already accepts `mcp:<server>` and `http:<service>`, but **no such adapter is
  implemented** — this is the integration seam.
- **Demo world**: `agent/tools.py` calls the CRM and network services' Python functions in-process
  (`crm_service/src`, `network_diagnostic_service/src`) over `database/isp_database.db`. Both
  services are also real MCP servers, but the agent does not speak MCP to them yet.
- **Physical actions in demo**: the caller's reboot/cable/bridge are simulated (`SIMULATE_REBOOT`,
  `SIMULATE_BRIDGE`, dashboard buttons, `scripts/sim_plug_cable.py`).
- **Tickets**: 10 types that create a ticket (`fault_technician`, `equipment_replacement`,
  `network_fault`, `call_unfinished`, `fault_unclear`, `client_side_help`, `billing_request`,
  `disconnection_request`, `service_transfer`, `customer_wish`) + `repeat_contact` (a note on an
  open ticket). `ticket_types.for_call` picks the type: our network's fault first, then the type
  the reason names (`registracija.yaml` `tipas`), then the fault (`by_verdict`). Each type has a
  `group`; `perziura` (`call_unfinished`, `fault_unclear`) is reviewed by a colleague, asks only for
  the number and sets `needs_review` with the reason's key. A registration for a problem that
  already has an open ticket becomes a note on it (`open_ticket.add_to_open_ticket`); a
  technician's registration never goes onto a review: it is a new ticket, and the review gets its number.

**Address resolver** (`crm_service/src/crm_mcp/tools/address_resolver.py`) answers per part, and
the identify phase acts on these statuses:

| Part | `status` |
|---|---|
| city | `skipped`, `ok`, `derived` (from the street), `recovered` (from street and house), `ambiguous`, `not_found` |
| street | `skipped`, `not_given`, `ok`, `unclear` (candidates), `not_in_city`, `not_found` |
| house | `skipped`, `not_given`, `ok`, `not_found` |
| apartment | `skipped`, `ok`, `required`, `not_found`, `no_contracts` |

`loose_street` is a second, wider lookup in a known locality: when no street there is a normal or
close match, the closest ones come back as `unclear`.

---

## 11. Voice

```
browser mic ──WebRTC (POST /sessions/{id}/webrtc)──► Pipecat pipeline (app/pipecat_call.py, build_call)

  transport.input          PHONE_LINE=on: PhoneLineFilter, 8 kHz
  CallerTap                the whole caller side, before VAD, into the call recording
  EngineSTT                ASR per VAD segment, whole-turn re-transcription, filters, held words
  WholeTurnUserAggregator  Silero VAD · start: finish the phrase, then decide · end: Smart Turn v3
  EngineProcessor          AgentSession.handle_turn_stream; stale replies, check-ins, hang-up
  EnginePiperTTS           the spoken form of each sentence (Piper; scripted lines cached)
  PacedHoldGate            paces the audio; can finish or hold a phrase
  transport.output ──► browser speaker
  SpokenTracker            which sentences were really played
  assistant aggregator
```

Between turns the engine processor runs the telemetry re-check and the analyst. The WebSocket
`/ws/call/{id}` carries only the dashboard's events and typed (text) turns.

**Barge-in is off by default** (`barge_in_enabled: 0`): the agent finishes its whole reply. With
it on, `agent/barge_in.py` decides whether to yield or go on.

**Input integrity (T08):**

| Mechanism | What it does |
|---|---|
| Whisper prompt without agent sentences | only the domain prompt, the expected name and content words of the last question (`adapters/asr/lt_text.py`) |
| Phantom filter | drops a transcript that repeats the agent's text or has too many words for its seconds of voice; also noise and prompt echo |
| Phone VAD thresholds | their own start time and minimum volume on a phone line |
| Stale reply dropped | a reply not yet heard, or still being computed when the caller goes on, is dropped; the turns are merged if nothing was heard and no world-changing tool ran |
| One answer = one turn | pieces close in time are joined and re-transcribed whole; an unfinished phrase is waited for |
| „taip" over a yes/no question | a short clear yes or no said over the question is taken as the answer; what the caller says on with it is joined to it like any turn (#124) |
| Reply held while the turn goes on | while a joined piece is heard, a reply that has not begun to play waits; dropped as stale, it is never heard (#119) |
| A voice alone cuts no unheard reply | the caller makes a sound while the reply is worked out or waits to play: the turn starts without an interruption and the reply is held. New words (`CallerWordsFrame`, judged by the aggregator) drop it; noise, a lost piece or the same words heard again let it play. The hold lasts while the caller speaks or a piece is being recognised (at most `MAX_TURN_SECS`); an empty piece does not end it when the caller is already heard again, a second one in a row does (`CallerClock.nothing_new`) |
| The least time to the agent's voice | a reply does not begin before `voice_reply_floor_s` (1.0 s) from the end of the caller's last new words (a noise does not move it), so a caller who goes on sooner is not spoken over; only replies ready earlier wait |
| A word after a hesitation is new | „Telefonas?" after „Hmm." is the caller going on, not „Hmm." heard another way (`new_tail`) |
| A long number not heard before is new | „068321001" for the words first heard as „Aš toniu, ta 0 šiandien" (five digits or more, none sent) goes to the engine; the same number heard again does not |
| A reply not begun joins the next turn | a turn that comes while the reply before it still waits to begin is read with it, as one turn (`reply_merged`); the held reply is not speech, so the caller is not over the agent meanwhile |
| Kept words open a begun turn | words kept over the agent open the turn the caller began as it stopped, not a turn of their own |
| Silence after a yes/no question | the same question once more (`voice_repeat_yes_no_s`) |
| A joined turn is read once | a re-heard turn passes on only its new end, measured against all of the turn the engine has; a number counts as one word in digits or in words; a rewound turn is read as the turn's newest whole transcript (`WholeTurnTextFrame`, #135) |

Other timers (hold-on, check-in, closing silence, hang-up) are in `knowledge/limits.yaml`.

**When speech recognition fails (T38).** The Groq adapter makes its own retries (408, 409, 429,
5xx, timeout, connection) within `asr_wait_max_s` (4 s from the end of the phrase, queue time
included, but never less than one request; each request at most `asr_attempt_timeout_s`); a `retry-after` that does not fit is not
waited. Every request is in the `asr` event (`codes`, `wait_ms`, `queue_ms`, rate-limit headers,
the limit a 429 names). A piece that gets no words is an `asr_error`, and `EngineSTT` decides by
the caller:

```
lost piece ─┬─ caller goes on ───────────► audio stays in the turn, the next piece is heard with it
            ├─ said wholly over the agent ► nothing (the agent is speaking)
            ├─ joined to a turn sent ──────► the reply to what was heard plays
            └─ caller waits ─► HearingLostFrame ─► EngineProcessor._say_lost
                 ├─ part heard ► „Išgirdau: „…“, o toliau nutrūko. Pasakykite tik pabaigą.“
                 │               (the part opens the next turn, or goes alone after asr_heard_part_wait_s)
                 ├─ nothing ───► „Atsiprašau, neišgirdau.“ + the agent's last question
                 └─ asr_lost_max + 1 in a row ► AgentSession.close_on_lost_hearing: an unfinished
                                  fault is registered (`nebaigtas`), said, and the call ends
```

The caller's words reset the count. A queued piece of a turn whose later piece is already queued
is not sent (`asr_skipped`): the later one hears the whole turn.

**`PHONE_LINE=on` is an imitation of a phone line in the browser** (G.711 μ-law, 8 kHz; the browser
turns noise suppression and gain control off). **There is no telephony yet.**

Other files: `app/voice.py` (builds ASR and TTS, prewarm, recording), `agent/voice_pipeline.py`
(the spoken form of a reply), `agent/delivery.py` (what the caller actually heard: history trimmed
to it, an unheard step rolled back, required information said again).

---

## 12. Latency

Measured on live calls (2026-10-05, 3 calls / 59 turns, median), before Piper and stage 6b:

| Layer | Now | Target |
|---|---|---|
| ASR (final) | ~550 ms | 100–200 ms (streaming ASR) |
| LLM read (perception) | ~1 550 ms → now skipped on most short turns (6b) | 150–300 ms |
| Engine (decide + execute) | ~2 ms | — |
| LLM speak, first token | ~1 150 ms | 150–300 ms |
| TTS first audio | ~270 ms (Piper) | 80–150 ms |
| **First audio to caller** | **~3.0 s** (p90 4.5 s) | **≤ 1.5 s** demo, < 1 s product |

Two serial LLM calls are the cost. Levers: fewer reads (done in part), written phrases instead of
directives, a local GPU model, streaming ASR.

A contact turn makes at most one read call (`reader`, counted as `read`
by `scripts/latency_report.py`): a strong rule reading makes none, and the merged perception call
is not made. Measured before / after with the
eval's ticket scenarios (T20). An identification turn makes at most one `reader` call, in place
of the former `ident_reader`, and none when the rule reader is sure (T21; measured with the `I*`/`S*`
scenarios).

### Live calls on the phone line (T27 round, 2026-12-10/11; T35)

`asr.end → agent_start` (end of the caller's audio to the agent's first audio), 17 calls:

| Day | Replies | p50 | p90 | > 4 s | max |
|---|---|---|---|---|---|
| 12-10 | 98 | 2.0 s | 4.8 s | 12 | 10.7 s |
| 12-11 | 97 | 1.6 s | 3.4 s | 3 | 12.0 s |

Causes of the 15 replies over 4 s:

| Cause | Replies | Status |
|---|---|---|
| A rewind: the joined turn waits for the cut turn to drain its LLM calls (perception, and its speak call even though cut) | 9 | the cut turn no longer generates a reply (T35); the second perception call remains |
| The analyst between turns held up the next turn (11.7 s on `…0005`) | 1 (+3 in part) | fixed: between-turn work runs in its own task (T35) |
| LLM tail on one call (perception 3.0–5.1 s, speak 4.1–4.4 s) | 5 | debt |
| Measurement: words said over the agent wait until it finishes | 1 | not latency; leave out of reports |

ASR is mostly 0.3–0.45 s, with Groq tails of 1.7–2.2 s that also split turns. TTS first audio is
≤ 0.6 s. Of 66 replies cut by a joined or stale turn, one had been heard (0.76 s of „Malonu,
Tom—"), so a rewind mostly costs time and not a repeated sentence. Since T35, a reply that has not
begun waits while a joined piece is heard (`PacedHoldGate.hold_new_reply`).

### ASR requests and their wait (T37 round 12-18; T38)

202 requests in the T37 calls, one per VAD segment; 69 of them re-heard the turn
(`ASR_WHOLE_TURN`), billing 2 066 s of audio against ~2 020 s for the segments alone (+2 %). The
whole-turn re-listen adds audio, not requests. 38 requests took 6.4–7.1 s, and with the serial
queue a caller waited up to 35 s; merging queued pieces would have saved 6 requests. The rate
limit as the cause of the ~6 s answers is not proven: the `asr` event now carries the headers
that show it.

**Debt:** an LLM timeout with fallback (a hedge) for the tails; a cut turn's perception call cannot
be stopped (blocking HTTP); fewer split turns (Smart Turn / VAD stop tuning, needs measuring);
`pipecat_latency.turn_detection` counts from the first VAD stop of a multi-piece turn.

---

## 13. Observability and quality

- **Traces**: JSONL per call in `logs/sessions/` (~70 event types: `graph_node`, `turn_plan`,
  `tool_call`, `verdict`, `llm_input`, `skill`, `reply_guard`, `barge_in`, `pipecat_latency`, …), PII
  redacted (`adapters/tracing/jsonl_tracer.py`). Streamed live to the dashboard and replayed in the
  archive.
- **Versions on every call** (`agent/versions.py`): `session_start` carries the git commit
  (`+changes` when edited), hashes of the knowledge, locale, prompts and documents, and the
  models, and the flags (`flags`, empty today) — so a call after a change can be compared with one before it.
- **What the LLM saw**: `DEBUG_LLM=full` (the development default; config page) writes every
  call's messages and answer into its `llm` event and the speaker's context card and messages
  into `llm_input`; `card` keeps the card only, `off` numbers only (production).
- **Dashboard** (`app/static/`): Testing, Scenarios (19 demo calls, `app/scenarios.yaml`) and
  Archive. Live (Testing) shows the **flow** (`flow.js`): phases, one line of what is known, and
  every turn as short steps tagged by the engine part doing them (klientas → supranta →
  sprendžia → įrankis → žinios → sako); a step opens in place. After the call the Archive
  analyses it: transcript and audio, the same flow, and a detail panel — a step in full (for an
  LLM step: goal → input → output; for a tool: arguments → result; for the plan: the rule chain
  from the `policy` event) or a turn's whole breakdown (`why.js`: heard, read, decided, tools,
  knowledge, prompt, said, latency strip, state change).
- **Monitoring** (`app/monitoring.py`, tab „Stebėsena“, `GET /monitoring?days=&source=&version=`):
  one call in a few fields (`call_card`: outcome, phases, cards, not understood, guards,
  interruptions, latency, cost, errors, versions, and the reasons to look at it) and a period in
  numbers — outcomes, where calls break off, identification, cards, what no reader understood,
  latency and cost by day, the versions side by side, the review queue. Read from the traces
  (`logs/sessions`, or `logs/eval` for eval runs), cached per trace file.
- **Tests**: `chatbot_core/tests/`, most without an LLM; at `4db2729`: 2 694 passed, 13 skipped,
  31 xfailed.
- **Eval**: `agent/eval/run_eval.py` — 54 scripted calls with the real LLM, scored on verdict,
  outcome, identification, tools, contact record and reply rules (`--runs N`, `--only`).
  Each scenario's trace ends with its id (`logs/eval/<time>-<seq>-<id>.jsonl`). Every run is
  appended to `logs/eval/history.jsonl` with the code and model versions (`eval/history.py`:
  list, diff, flaky, import). `--voice` is still a **text** eval, with the analyst in the background as on a
  voice call; it checks no audio, ASR, VAD or noise. Also `eval/perception/` (130 reading cases)
  and `eval/fuzz.py` (an LLM plays the caller).
- **CI** (`.github/workflows/ci.yml`): ruff, format, mypy (advisory), pytest.

---

## 14. Known technical debt in the structure

State of `4db2729`.

| What | Where |
|---|---|
| Two evidence stores: ledger v1 (`diagnosis.evidence`) mirrored into `case.facts` | `evidence.py`, `ledger.py` |
| Phase is derived and shadowed, not owned — rules still move phases. D-23: identify owns its goal (§4.2; one path since T19); intake, analysis and solution still to do (D-24…D-27) | `phase.py`, `decide/rules/identification.py` |
| The speaker's card builder **writes state** (ticket, voice, identity, intake, case, dialog, diagnosis and closing fields: the heard-delivery marks, `case.finding`, `case.step_said`, `identity.result_pending`, `diagnosis.news_delivered`, …) | `speak/context_card.py` (1 856 lines) |
| One very large rule file | `decide/rules/case_rule.py` (3 727 lines; D-27) |
| Legacy state: `resolution` counters never read or only reset; `bridge_plug_reported` and `escalate_clarify_due` are read but never set to true (`bridge_bound` is alive); `HypothesisView` never built; `verdicts.yaml` (legacy, still read through `faults.verdict_flag`) | `graph_v2/state.py`, `decide/plan.py`, `faults.py` |
| `STATE_GROUPS` does not list `case`, `tools`, `notes`, `identify` | `graph_v2/state.py` |
| Dead code: `playbook.py` (tests only), `executor_flow.simulate_*` (tests only), `config.solver_model` (no LLM call uses it; versions and the config page still show it), LLM cache settings, `ports/llm.py` | as named |
| 9 example files with no reader | `locales/lt/examples/` (`common`, `crc_errors`, `foreign_mac`, …) |
| Lithuanian strings still in Python: ~62 literals in `agent/`, ~186 in all of `chatbot_core/src` (counting string literals with Lithuanian letters, without docstrings, `locales/` and `eval/`) | mostly `adapters/asr/lt_text.py`, `speak/context_card.py`, `app/runtime_config.py`, `app/monitoring.py`, `execute/identification.py` |
| `agent/detectors.py` vs `perceive/detectors.py` — same name, different jobs | |
| Stale docstrings (“ReAct”, “LLM solver”, consent in the gate, a phase “nothing reads”, check-ins “not yet”, fault packs) | `tools.py`, `decide/rules/stage.py`, `decide/gate.py`, `phase.py`, `app/pipecat_call.py`, `detectors.py` |
| Holes in what the engine checks on LLM output | §8 |
| `decide/` still reads caller text: 74 places (`scripts/understanding_inventory.py`; 304 before T20, 214 before T33, 80 before T45), 64 of them in `case_rule.py` (N3). The legacy path and the `UNDERSTANDING` flag are deleted (T33, N4a): the ticket contacts, identification, the free turns, the problem gate, the debt dialogue and the reply layer read only through `understanding/`. Left outside `case_rule.py`: the spelled prefix matched against registry names in `identification.py` (2, mechanics); `stage.py` 2 (rule names, not text); `identify_mech.py` 1 (a street name folded for the registry, mechanics); `stage.carries_a_fix_answer` reads the fix's answer by detectors the inventory does not count (N3); the merged perception's `ticket` section (`perceive/perception._ticket_read`, `ticket_reader_*.md`) stays in code, though on a contact turn the layer's reading replaces the perception call; whether it is still reached is for N4b | `decide/rules/`, `perceive/perception.py` |
| Rule readers inherit vocabulary gaps: „Nebereikia registruoti" at the read-back reads as a yes, „Nebereikia keisti" after the registration as a goodbye (`cases_reading.json` `known_gap`) | `locales/lt/vocabulary.yaml` (`ticket_cancel`, `consent_*`), `perceive/detectors.py` |
