# T23 – Laisvi ėjimai per supratimo sluoksnį (N2a)

**Būsena:** retro · **Šaka:** `claude/understanding-free-turns-bc39b7` · **ROADMAP:** Stage 2 (E7, N2)
**Priklauso nuo:** T22 (#190, `1de5abe`) · lygiagrečiai T24 (identifikacijos likučiai)

## Tikslas
Atsakymus, kurie ateina be agento klausimo arba kertasi su bet kuriuo klausimu (atsisveikinimas
proceso viduryje, atsisakymas tęsti, „dabar negaliu“, kliento klausimas, adreso pataisymas,
prisistatymas), ir uždarymo ėjimų atsakymus skaityti per supratimo sluoksnį (D-29), ne tekstu `decide/`.

## Kodėl
`head.py` ir `closing.py` vis dar skaito tekstą (`detect_farewell`, `vocab(...)`, `.lower()`). Šie
ėjimai kertasi su visais klausimais, todėl vienoda FAREWELL / REFUSAL / QUESTION semantika čia
labiausiai mažina netikėtas sąveikas. S4b (`declined` vietoj `ticket`) kyla būtent uždarymo ėjime.

## Daroma
1. Expectation `open` ėjimui be agento klausimo ir bendras „guard“ skaitymas prieš bet kurį klausimą.
   Rūšys – esamos 8 `AnswerKind`.
   - D1 (Andrius patvirtino): naujų rūšių nekurti; „dabar negaliu“ = `REFUSAL` su priežastimi `cannot_now`.
2. `head.py`: `end_confirm_answer`, `reopen_confirm_answer`, `farewell_mid_process`, `caller_intro`,
   `address_correction` – handleris kiekvienai `AnswerKind`.
3. `closing.py`: `plan` (demand, question), `maybe_finish`, `maybe_close_inform`, `_still_down`.
4. S4b: „Gerai, ačiū, veikia. Alio, kada dėl routerio paskambinsit?“ skaitomas kaip YES (veikia) +
   QUESTION; bilietą ar atsakymą sprendžia variklio taisyklė su vardu, analitiko signalas lieka signalu.
5. D2 (Andrius patvirtino): naujo LLM kvietimo laisvam ėjimui nepridėti – modelio rodmuo iš esamo
   perceive kvietimo; skaitytuvas kviečiamas tik ten, kur taisyklės nieko nerado ir perceive jo neturi.
6. Testai per `stage.plan` kiekvienai rūšiai + sekantis ėjimas; mišrūs ėjimai (atsakymas + kitas
   turinys vienu ėjimu, nauja `CLAUDE.md` taisyklė); golden `cases_reading.json` – nauji atvejai tik
   failo gale (T24 irgi prideda).
7. Abu režimai: `UNDERSTANDING=legacy` lieka veikiantis iki N4.

**Nedaroma:** `reply.py`, `requests.py` (vėlesnė N2 dalis), `classify_problem_llm` (N2b), Case
žingsniai (N3), lemos ir legacy trynimas (N4), `speak`. T24 failai: `identify_*`, `rules/ticket*`,
`dialog.py`. Promptai – tik pasiūlymas, suderinus su Andriumi įrašomi į `docs/review/PROMPTAI.md`.

## Atlikta, kai
- [x] teksto vietų `head.py` ir `closing.py` → 0 arba kiekviena likusi pagrįsta „Sprendimai eigoje“
- [x] startup handlerių patikra `[]`; suite žalias abiem režimais; ruff
- [ ] S4b praeina (eval 3/3)
- [ ] eval šakos kodu (Andrius, `git switch --detach`, p95 A/B toje pačioje sesijoje prieš `develop`):
      pass ≥ 156/162, flaky ≤, golden ≥ be naujų NO/REFUSAL/FAREWELL klaidų, p95 ≤ +10 %,
      LLM kvietimų ≤ 1751
- [x] ARCHITECTURE, STATUS, ROADMAP tame pačiame PR; `/code-review high`; būsena `peržiūra`

## Pastabos sesijai
Šablonas T20–T22 (`tests/understanding_layer/`). Pamokos: Grep visas vietas, kurios skaito rūšį
(T11); žodynas ant priešdėlių ir linksnių (T16); env vėliavų nutekėjimas (T15); testas tvirtina
laukiamą kelią (T21); po `ruff --fix` – abu režimai (T21); mišrūs ėjimai (T22); LLM kvietimas, kurio
rezultatas niekada nepraeina validatoriaus, nereikalingas (T22).

## Kaip paleisti šakos eval (Andrius, pagrindinis checkout, p95 A/B toje pačioje sesijoje)
Worktree neturi `.env`. Bazė ir šaka leidžiamos iš eilės, kiekvienam paleidimui savas `--json`:
```powershell
git stash push -u -m t23-eval
git fetch origin
git rev-parse HEAD                                   # užsirašyti, į ką grįžti
git switch --detach origin/develop
uv run python chatbot_core/src/agent/eval/run_eval.py --runs 3 --json t23_base.json
git switch --detach origin/claude/understanding-free-turns-bc39b7
uv run python chatbot_core/src/agent/eval/run_eval.py --runs 3 --json t23_branch.json
uv run python chatbot_core/src/agent/eval/perception/run.py --reading --json t23_reading.json
git switch --detach <užsirašytas commit>             # arba: git switch develop
git stash list                                       # rasti t23-eval
git stash apply stash@{N}; git stash drop stash@{N}
```
Kriterijai: pass ≥ 156/162, S4b 3/3, flaky ≤ bazės, golden ≥ 88 (T22 rinkinys) be naujų
NO / REFUSAL / FAREWELL klaidų, p95 (`user_turn` → `agent_reply`) šaka ≤ bazė +10 %, LLM kvietimų
≤ 1751 (ir ≤ bazės). Nauji F01–F34 golden atvejai skaitomi tik taisyklėmis (modelis nekviečiamas).

## Sprendimai eigoje
- 2026-12-09 · Andrius patvirtino planą su rekomenduotais pasirinkimais:
  1. „Nebenoriu kalbėti“ į „Ar tikrai norite baigti?“ – baigti (REFUSAL `stop` → kaip „taip“);
     legacy kelyje – tęsti (kaip buvo).
  2. Skaitytuvo (role `reader`) modelio kvietimo T23 nėra niekur – visi šeši klausimai `use_llm=False`.
  3. Legacy kodas perkeltas į `head_legacy.py` ir `closing_legacy.py` (skaitymas nepakeistas).
- Įgyvendinant (sesija):
  - **Šeši klausimai** (`dispatch.questions()` gale, visi `lazy`, `replaces_perception=False`):
    `end_confirm`, `end_ticket_offer`, `reopen_confirm`, `caller_name`, `free_turn`, `closing_turn`.
    Skaitytuvas `understanding/rules/free.py`; signalai `works`, `other_address`, `ticket_demand`,
    `still_down`, `goodbye`, `names_self`, `address`, `not_a_name`.
  - **Skaitymas ne į `turn.reading`:** laisvo ėjimo rodmuo saugomas `turn.free_readings` (pagal
    klausimą, vieną kartą per ėjimą, `dispatch.read_free`). Kitaip uždarymo ėjimo skaitymas
    perrašytų `post_registration_readback` rodmenį, ir šis skaitytų modeliu antrą kartą.
    `dispatch()` dabar pažymi `consumed` tik savo klausimo rodmenį.
  - **D2:** `understanding/free.py::from_perception` – tik kai taisyklės rūšies nerado
    (`rules_nothing`) ir perceive kvietimas (`source=llm`) tam pačiam sakiniui sako `question` /
    `asks_back` → QUESTION per validatorių. `not_now` / `refuses` neimami: perceive neturi citatos,
    validatorius veikiančios rūšies be citatos nepraleistų. Uždarytam skambučiui perceive nekviečiamas.
  - **Elgesio pokyčiai (layer):** (1) aukščiau; `end_ticket_offer` REFUSAL „Nebenoriu“ – uždaroma
    (legacy perklausdavo). Kiti handleriai atkartoja legacy sprendimus (`caller_name` skaitytuvas
    visada grąžina rūšį, todėl perceive klausimas jo nekeičia).
  - **Laisvo rodmens raktas:** utterance + identifikuotas klientas ir adresas – pakartotinis
    sprendimas (redecide) po identifikacijos tame pačiame ėjime skaito iš naujo.
  - **Likusios teksto vietos `head.py` / `closing.py`: 0 kliento teksto atitikimų.** Pagrįstos
    citatos perdavimo vietos (D-29 išimtis „quote moved without matching“): `reopen_confirm` „taip“
    su adresu – `prefill_slots_from_text(reading.utterance)` (adresą skaito identifikacijos mechanika,
    kaip ir `reopen_identification(pending)`); `address_correction` – `reading.utterance` tampa
    laukiančia fraze. `head.py` re-eksportuoja `refuses_to_continue` (jį importuoja T24 failai).
  - **S4b diagnozė** (T22 eval trasa): 15 ėjime perceive tipas `answer`, todėl šalutinė tema neįjungta,
    `also_asked` nenustatytas ir `dialog.question_passthrough` paėmė ėjimą – Case išvada nepasakyta;
    16 ėjime „Sutariam“ → „Ar tikrai baigti?“ → … → `declined`. Taisymas – taisyklė
    `stage._result_with_a_question` (trace `question_mid_case` / `answer_with_result`): `free_turn`
    QUESTION su `works` ar `ticket_demand`, kai Case vyksta → Case pasilieka ėjimą, klausimas
    atsakomas šalia. **Offline S4b iki galo neatkartojamas:** be modelio 14 ėjimo „Įkišau į
    kompiuterį“ tiltas nesimuliuojamas (gyvai – perceive `done` → `simulate_bridge_connect`), todėl
    ar Case 15 ėjime susumuos ir 16 ėjime eis `ticket_first`, parodys tik eval. Legacy kelyje S4b
    nekeistas.
  - **Golden:** +34 (F01–F34, tik failo gale); F34 „Bet kada“ į registracijos pasiūlymą –
    `known_gap` („kada“ – klausimo žodis; handleris tas pats – perklausia).
  - **Inventorius** (`scripts/understanding_inventory.py`): `decide/` 222 → 217; `head.py` 0,
    `closing.py` 0; legacy failuose +19 (`head_legacy.py` 15, `closing_legacy.py` 4).

## Rezultatas
Commit'ai: `fe2acd9` (užduotis), `0a5bea8` (skaitytuvai, klausimai, legacy perkėlimas), `d6a24be`
(S4b taisyklė + testai), `259e961` (golden F01–F34), `5a8da64` (docs); peržiūros pataisymai
`865e113`, `7d6df57`, `43cdb55`. Suite žalias abiem režimais, ruff švarus, `dispatch.check() == []`.
Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...claude/understanding-free-turns-bc39b7

`/code-review high` (6 radiniai, visi smulkūs; Andrius patvirtino taisyti 1–3 ir 6):
1. S4b taisyklė nustatydavo `also_asked` ir šalutinės temos ėjime – pataisyta (`865e113`; praktiškai
   nepasiekiama, nes tą atvejį pirmiau paima šalutinės temos šaka – paliktas aiškus sargas).
2. `ticket_demand` be `case.fault` – netaisyta: `case.in_progress` jau reikalauja `fault`.
3. Laisvo rodmens podėlis per redecide nematė identifikacijos – pataisyta (`7d6df57`, testas).
4. `caller_name` dalių nedeklaruoja expectation – netaisyta; galioja tol, kol klausimas tik taisyklėmis
   (`use_llm=False`). Įjungiant modelį – deklaruoti `parts`.
5. `end_ticket_offer` REFUSAL uždaro (legacy perklausdavo) – laukia Andriaus sprendimo.
6. Istoriniai komentarai naujose eilutėse – pašalinti (`43cdb55`).

Sujungta: #192 (`8e9fdbe`). Konflikto sprendimas `develop`'e paliko sugadintą `cases_reading.json`
(trūko skyriklio tarp F34 ir I86) ir tik T24 pusę STATUS / ROADMAP eilučių – atkurta retro šakoje.

Liko: Andriaus eval (S4b 3/3, p95 A/B, LLM ≤ 1751) pagal komandas aukščiau – S4b laikomas neįrodytu,
kol eval nepaleistas; sprendimas dėl 5; radinys 4 – įjungiant `caller_name` modelį.
