# Roadmap

> Agreed with the owner 2026-10-15/16, rewritten 2026-10-20. Goal: a **demo** that is a working
> agent — ready to be shown, and run like it already were in production (monitoring, tests, a
> change process) — and a clear, tested picture of what **production** integration takes.
> Details: [STATUS.md](STATUS.md), latency [review/DELSA.md](review/DELSA.md), live review and
> agreed principles [review/PERZIURA.md](review/PERZIURA.md).

## The idea

```
DEMO = a working agent; to integrate a customer, only these change:
   ┌─ the customer's systems: CRM, telemetry, tickets   → tool adapters (manifests)
   ├─ knowledge: cards, modules, equipment, phrases     → instructor files
   ├─ settings: policies, limits, language              → YAML / config
   └─ infrastructure: local models, telephony, GPU      → configuration, not code
 + monitoring, tests and a change process, as if the agent already ran in production
```

Every production part we cannot have yet is **tried in the demo with a stand-in**, as the GPU
was: the open model runs through an EU API now, so we know what to expect on a local GPU.

| Production part | Stand-in in the demo | State |
|---|---|---|
| Local models on a GPU | Gemma 4 26B through Scaleway (EU API) | ✅ tried |
| Customer CRM and telemetry | our demo CRM reached **as an external system** through an `http:` adapter | planned (stage 3) |
| Telephony | Pipecat with a test telephony account or a local SIP softphone — real 8 kHz phone audio | planned (stage 3) |
| Several calls at once | 3–5 eval calls in parallel (LLM limiter, Piper pool, SQLite) | planned (stage 3) |
| A new customer's knowledge | a “profile” folder: cards, equipment, phrases, tools | planned (stage 3) |

## Targets

| | Demo | Production |
|---|---|---|
| Caller stops talking → agent's first audio | **~1.5 s** (now ~1.4 s median with Pipecat) | **~0.6 s** |
| Models | Scaleway Gemma 4 26B, Groq ASR, Piper TTS (worker pool) | local on GPU (vLLM), local streaming ASR, Piper |
| Voice | Pipecat in the browser (WebRTC) | the same Pipecat bot over telephony |

## Stage 1 — Voice finished (Pipecat the only voice)

Done: WebRTC in the dashboard (`app/pipecat_call.py`), Smart Turn (endpoint 900 → 200 ms),
Piper in worker processes, PCM cache for scripted lines, “what the caller heard” after a
barge-in (D1). **2026-10-20: V1–V6 done, live calls pass** (F1–F5 fixed in `d00ee65`, call
ending agreed and built in `4001fb9`) (`56b1de5`, `23271ba`, `902fda1`, `78a12fa`,
`0aba9d0`, `eb58bb6`) A5 (old voice path deleted) done 2026-10-20. The steps:

| # | Step | Why | Done when |
|---|---|---|---|
| V1 | **Record the call audio** (caller and agent per turn into `logs/sessions/<id>/`) | the archive and every review need to hear the call | archive plays a Pipecat call |
| V2 | **I-3 “finish the phrase, then decide”** + short phrases never lost (G17-1): the agent finishes its current phrase (≤ ~1.5 s), holds, and on the caller's words either goes on from where it stopped (backchannel, echo, nothing heard) or yields (an answer, a question, „palaukit") | the “≥ 3 words” rule is interim and drops real answers | „Gerai, ačiū" over the question is read as an answer; „aha" does not cut |
| V3 | **I-1 required information** instead of the unbreakable greeting | agreed principle (PERZIURA §6) | an interrupted greeting is still heard later (the AI disclosure) |
| V4 | **Check-in when the caller is silent** („Ar jūs dar ten?") | the old voice had it | silence → one check-in, then the agreed ending |
| V5 | **Dashboard parts tied to the old voice**: partial transcript, voice meter, time-to-first-audio in the brain panel; `latency_report` reads Pipecat timings (G19) | visible in the demo | brain panel and report show Pipecat calls fully |
| V6 | Pipecat the default; Smart Turn and interruption settings on the config page | convenience | — |
| A5 | **Delete the old voice path** (`audio_front.py`, WS audio in `main.py`, parts of `voice_pipeline`) | one voice path to maintain, the one production uses | **done 2026-10-20** |

Deferred until after the live trials (2026-10-20): **background noise, music and other voices**
(noise filter, loudness, the caller's voice print — PERZIURA §6 I-4, I-5) — not now, so that
background sound is never taken for the caller.

## Stage 2 — Engine quality for the demo

| # | Step | Why |
|---|---|---|
| E1 | I-1 required information, I-2 partial answers (PERZIURA §6) | nothing the agent must say is lost; ask for what is missing |
| E2 | Live-call findings: G2–G4 (address and name readers), G7 (clarify an unclear „ne"), G8 (hours), G11 (non-Latin letters from Gemma), G12–G13, G15 (paid-but-suspended is a dispute), G18 (double reply), G6 (stale „Malonu") | what a listener notices |
| E2b | **Live voice calls 2026-10-20** (DELSA §5.8, PERZIURA §7): (1) the inform wrap-up closes after `wrap_content_turns_max` content turns even while the caller disagrees — reaching the cap must ask „Ar dar kuo galiu padėti?" and wait, only a farewell / „ne" / 5 s silence ends the call; (2) a debt dispute is missed when ASR garbles it („aš mokiau liepą", „mokėjimo nematot", „sumokėjau prieš 5 valandas, neveikia") — widen the dispute vocabulary, a dispute goes straight to the registration offer and does not count against the cap; (3) the narrator invents facts („kol bankas nusiunčia informaciją") — prompt and guard; (4) a caller who will not give a name loops („Neatskleisiu" taken as the name) | the agent hangs up on a caller who is still talking |
| E3 | Review stage 7a — several problems in one call (one at a time, one ticket) | real callers do it |
| E4 | TV cards, if the demo shows TV | „internet only" narrows the story |
| E5 | v3: phases owned in one place | the remaining live-call bugs come from scattered ownership |
| E5a | **One identification path: U1–U4.** U1 = T18 (the account code by voice, the house question loop, the honest end); U2 confirmations (the address read back, corrections); U3 + U4 done in T19 (one path: the phase leads every identification turn; the old ladder and `PHASE_OWNED` deleted; eval `I*`/`S*` pending). Phase gaps T19 left as strict xfail: „Dainų gatvė 5 5" read as house 55; a bare „5" after `apartment_again` not taken as the flat; asked spelling „V kaip Vilnius…" read as the city; spelling the caller starts unasked not read. Also: „Neturiu jokio kodo" to `address_again` gets `code_go` (the negation is not read); `stuck_backstop` offers the account code during the problem-gate turns (before the phase takes over, the caller has not been asked for an address yet); a question to `address_confirm` after a reopen („Kurį adresą turite omeny?“) gets the „Atsiprašau, nesupratau“ re-ask instead of an answer; a guard against real LLM calls in tests. Live call 20261207-144218 (after T18), answer to `code_offer` „Ai taip, tai singai dėl švadaras, nes skambina.“: (1) „nes“ matches `negated_word` `ne\w*`, so „taip … nes“ reads as mixed; (2) the identification reader's no is taken as a real no (the offer is dropped) while its yes only re-asks (asymmetry vs D-23/T11); (3) with the house and code asks spent the phase ends with `nothing_found`, „Nei adreso, nei abonento kodo rasti negaliu“, although the code was found — all three go to T21. **T21 closes with `UNDERSTANDING=layer`:** the three 1442 findings, the bare „5" after `apartment_again`, the asked spelling, „Neturiu jokio kodo" to `address_again` and a question to `address_confirm` after a reopen (the code's offer and the honest end with `more_info` on both paths). **T24 closes the rest:** „Dainų gatvė 5 5" (the one reading the registry has is read back as „namas 5, butas 5"; several – none is picked), spelling the caller starts unasked (layer), `stuck_backstop` silent in the problem gate (a repeated greeting counts toward the gate's limit, no loop); G1's stale anamnesis turn removed from the scenario. Later, from the live calls 2026-12-07: R5 the name step, the voice text said twice and the 5.5 s delay, „galo"→„galiu", „šiandien ar vėliau" in diagnosis, S4b | the old ladder can go only when the phase has no holes the live calls showed |
| E6 | **Ticket contact read-back follow-ups** (T04 `/code-review high`, 2026-11-27) — **moved into T20** (the understanding layer): (1) a yes carrying a fact at the read-back is a yes, the fact rides along; (2) a question after „pasakykite numerį dar kartą" keeps the request; (4) a number said as a question after the registration is read back — all behind `UNDERSTANDING=layer`, tests `tests/understanding_layer/test_e6.py`; (3) the eval's `ticket_phone` check also reads the ticket row (`details`) | a caller's correct answer is not taken, or a number they gave never reaches the technician; the eval can pass while the ticket is wrong |
| E7 | **T21: identification through the understanding layer** (D-29) — the identification questions declare an `Expectation` and read their answers as a `Reading`, as T20 did for the ticket contacts (done; eval: the layer not worse than legacy). **T22:** `layer` is the default (`legacy` selectable until N4), `ticket_cancel_confirm` reads with the model (`post_registration_phone` stays rules-only), „Ar …?" is a question, a hesitant „Mhm nu" and a fault report at the name read-back confirm nothing; still open I13 („nebe-" as a no, N4 lemmas; also G1's legacy „nenutiko"); T24: „mhm nu" takes no caller number, a new cancel round asks once more again. **T23 (N2a):** the turn-head guards and the closing turns read through the layer (six free-turn questions, rules only, the perception call's question where the rules found none); a result said with a question keeps the Case's turn (S4b; eval not run yet). **T25 (N2b):** the problem gate reads through the layer (`problem`, `problem_confirm`; the classifier called only from the layer, no new model call; eval not run yet). **T26 (N2, the rest):** the debt dialogue and the wrap-up after the news read through the layer (`debt_news`, `debt_facts`, `debt_offer`, `inform_wrap`; rules only), the reply layer reads the free-turn signals; „Nebenoriu" to the registration offer asked once more when a fault is owed (eval 162/162, covers T25; in review); then N3 (Case steps), N4 (lemmas, the legacy path deleted, a CI check that `decide/` reads no text) | the identification lessons (T01, T09, T12, T16) come from word matching in `decide/` |
| E8 | **The conversation contract and the order after T27** (D-30, `docs/design/POKALBIO_SUTARTIS.md`): T30 the contract → N4a (T33: the legacy path and the `UNDERSTANDING` flag deleted, done) → T31 „one question, one owner" (#121–#124, #126, #130, B) → T32 the narration from the Case (#131) → in parallel the small-fixes batch (#125, #127, #129, #132, „koks") and the voice task (#128, number later) → a live round (T37, done 2026-12-21: #133–#159) → T38 voice/ASR → T39 the step cycle → T40 small-step guidance → T41 debt and small fixes ([plan](testing/T37_TAISYMU_PLANAS.md)) → a live round (T43, done 2026-12-28, 7 of 8 calls: #160–#181) → **T44 measurement (the agent unchanged) → T45 a new reading for the fault part → T46 contradictions and slow internet → T47 small fixes → a live round** (call 6 and repeats of 3, 4, 8; [findings per task](testing/T43_VERTINIMO_LAPAS.md)) → the phase frame (one phase YAML, D-24; the 2.1 reaction table as code) → N3 (Case steps, TV, #112) → N4b (lemmas, a CI check that `decide/` reads no text) | most T27 errors share one cause: an answer is read by a question other than the one just asked |
| E9 | **New faults: slow internet and TV** — after the conversation and the „internet down“ faults are in order. Slow internet: find where the speed is lost (line, Wi-Fi, device, plan), measurements, then cards ([draft](design/LETAS_INTERNETAS.md)); until then T46 hands it to a colleague. TV: see E4 | slow internet has several causes, one card cannot cover them |

## Stage 3 — Run it like production

Agreed 2026-10-21. First goal: **monitoring to improve the demo** — see how the engine works
turn by turn (phases, rules, tools, cards and knowledge, prompts, latency). Everything lives
in the dashboard (outside tools are weighed later). In production the instructor and the AI
engineer watch it. One record feeds every view:

```
                ┌──────── one record: the turn trace ─────────┐
                │ heard → read → decided → tools → knowledge →│
                │ prompt → said → timings → versions          │
                └──────┬───────────────┬───────────────┬──────┘
                       ▼               ▼               ▼
               turn "why" view    call summary    monitoring page
               (development)      (review)        (days/weeks, production)
```

| # | Step | Result |
|---|---|---|
| 3.1 | **Turn "why" view** (heard, read, decided, tools, knowledge, prompt, said, latency strip, state change) + **version tags** on every call (git commit, knowledge and prompt hashes, models). Full LLM input is written in development. Old logs cleared — start from zero. **3.1b** (2026-10-21): live = the flow (turns as steps by engine part), archive = analysis (step detail; an LLM step as goal → input → output) | how the engine works, every turn |
| 3.2 | **Tests by function, pilot: identification** — `tests/identification/` (address understanding, street, house, flat, account code, owner name, dialogue), variants as tables with readable names, phase fixtures (`identified_call`, …) so a later phase never re-runs identification, a report Area → Function → ✓/✗ | a failing test names the broken function — **done 2026-10-21**: `tests/identification/` (16 functions, 219 tests, 18 known gaps), `call`/`identified` fixtures, the function report; findings in [testing/TESTAI_PAGAL_FUNKCIJAS.md](testing/TESTAI_PAGAL_FUNKCIJAS.md) |
| 3.3 | **Call summary + monitoring page** (P2): outcomes, where calls break by phase, cards used, what was not understood, latency and cost trends, a review queue | the whole picture — **done 2026-10-21**: tab „Stebėsena“ (`app/monitoring.py`, `GET /monitoring`; live calls or eval runs, by period and version), a call card above every archived call |
| 3.4 | Tests by function for the other phases (problem, analysis, solving, ticket, closing); LLM reading tests apart (N runs, threshold) | the full test structure — **3.4a done 2026-10-22**: every test in an area folder, one file per function (14 areas, mixed historical files split per test, code unchanged; map in [testing/TESTU_ZEMELAPIS.md](testing/TESTU_ZEMELAPIS.md)). **3.4b** area by area (variant tables, phase-start fixtures, whole-phase tests): Problema done 2026-10-22 (10 known gaps); Tyrimas done (part 1: cards, demo lines, `diagnosing` fixture, whole phase per card; part 2: answers at every step, step behaviour; 7 known gaps); Tiketas done (contact dialogue, a reason per path, the written ticket; 4 known gaps); Pabaiga done (the closing question, the contact record per ending; 4 known gaps). **Hang-up net fixed 2026-10-23**: „resolved" only on the caller's confirmation; a hang-up mid-fix and a working line the caller says is down become an unfinished call (`call_unfinished` ticket — a person reviews and phones back); our network fault is a `network_fault` ticket and the caller is „informed"; the bind check reads the line through the cards. Every call phase is covered; the system areas (speaking, voice, engine, tools, …) keep their 3.4a structure |
| 3.5 | P3 test loop and P4 change process | a change → what it touches |
| 3.6 | Production monitoring plan (a document): what to watch when integrating, alerts, retention, access | ready for integration |

Retention (to agree later): development traces and test results can go after days to a
week; what must stay longer (months), and archiving, is decided later.

| # | Step | What | Have now |
|---|---|---|---|
| P1 | **Debug view** | per call and turn: why the agent said it (rule, readers, LLM input), errors, timings | traces, brain panel, archive, `ops.log` |
| P2 | **Monitoring** | a daily summary: outcomes, solved without a human, what no reader understood, promises the guard stopped, interruptions, latency, errors; a review queue | parts (`reader_silent`, `latency_report`) |
| P3 | **Test loop** | a live call with a fault → an eval scenario (repeatable) → fix → tests → eval → live call | eval 48 scenarios, 1 793 tests; moving a call into eval is manual |
| P4 | **Change process** | instructor edits a card → validation → tests → the related eval → reload; versions and rollback | validation and reload; no versions |
| P5 | **Learning loop** | not understood → vocabulary; „unclear fault" tickets → candidate cards; in production, technicians' closure codes → card accuracy | `reader_silent` |
| P6 | **Integration seam** | `http:` adapter to our demo CRM as an external system | manifests accept `http:`/`mcp:`, no adapter yet |
| P7 | **Load test** | 3–5 calls at once | none |
| P8 | **Customer profile** | one folder per customer: knowledge, tools, settings | knowledge files exist, not grouped as a profile |
| P9 | **Telephony trial** | Pipecat over a test phone line | none |

## Stage 4 — Presentation

| # | Document | For |
|---|---|---|
| D1 | How the agent works (Lithuanian) — from STATUS §2–3 and ARCHITECTURE | the customer |
| D2 | Instructor guide: cards (symptoms), how a fault is classified, modules, equipment, policies, adding a new fault, tests and eval for it | whoever teaches the agent |
| D3 | Integration and production guide: what changes for a customer (adapters, profile, models, telephony, security, operations) and what stays | integrators |
| D4 | What is thought through and what is still open (from STATUS, PERZIURA, this roadmap) | the owner, the customer |

## Stage 5 — Demo rehearsal

Scenarios, live calls, a fallback plan ([demo/](demo/)).

## Production track (after a GPU server and a customer)

| # | Step |
|---|---|
| B1 | GPU server (min. L40S / A40 48 GB); vLLM or SGLang with prefix caching; guided decoding for the read |
| B2 | Local models: Gemma 4 26B-A4B (Qwen3.6 fallback); small model for reading, larger for speaking |
| B3 | Local streaming ASR; start reading on stable partials |
| B4 | Telephony: Pipecat (cloud telephony) or LiveKit (own PBX / SIP) — the customer's answer decides |
| B5 | Real CRM / network adapters behind the tool manifests |
| B6 | Security (login, TLS), deployment (containers), operations (retention, monitoring, Langfuse) |
| B7 | Scale (LLM limiter, concurrency), privacy (consent, DPA, retention), identity strength |
| B8 | Shadow run beside human operators → pilot |
| B9 | **Fault history on the customer card (CRM)**: every resolved and unfinished call, filled by the agent and by technicians — the next call starts from it (Andrius, 2026-10-22) |

## Decisions behind this roadmap

| Date | Decision |
|---|---|
| 2026-10-15 | Keep LangGraph and the plain-Python engine; no LangChain |
| 2026-10-16 | Latency metric = caller's silence → agent's first audio; demo ~1.5 s, production ~0.6 s |
| 2026-10-16 | Until the GPU: only cheap latency levers; model/ASR/serving tuning waits |
| 2026-10-16 | Smart Turn alone does not stop cut-offs (callers finish a sentence and go on) — measured offline |
| 2026-10-19 | Pipecat in the dashboard, in the server process; Piper in worker processes (GIL) |
| 2026-10-19 | Interruptions anywhere, required information never lost (PERZIURA §6, I-1…I-5) |
| 2026-10-20 | The demo runs like production: monitoring, test loop, change process; production parts tried with stand-ins |
| 2026-10-20 | Finish the voice first (stage 1), then the debug view and monitoring (stage 3 P1–P2) |
| 2026-10-22 | Outcomes: resolved = the internet works **and** the caller confirms (no ticket); a technician ticket only when it is clear why to go; informed (debt, outage, our network) needs no technician; a hang-up or a disagreement the phone cannot settle = unfinished, reviewed by a person |
