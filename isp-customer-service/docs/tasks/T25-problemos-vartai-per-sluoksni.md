# T25 – Problemos vartai per supratimo sluoksnį (N2b)

**Būsena:** retro · **Šaka:** `claude/understanding-problem-gate-f4dfa1` · **ROADMAP:** Stage 2 (E7, N2)
**Priklauso nuo:** T23 (#192), T24

## Tikslas
Problemos vartų (`decide/rules/identification.py`, `_problem_gate_reply`) skaitymą perkelti į supratimo sluoksnį: L1 trigeriai (`classify_problem`, `no_problem_marks`), L2 modelis (`classify_problem_llm`) ir atsakymas į „Ar gerai suprantu – …?“ (`problem_guess`). Variklis gauna `Reading` ir taisykle su vardu sprendžia: priimti, perklausti, ribos atsakymas ar klausti dar kartą.

## Kodėl
`classify_problem_llm` – paskutinis atskiras LLM skaitytuvas už sluoksnio ribų (PLANAS: G, D-29). Atsakymas į problemos perklausimą skaitomas `DETECTORS["yes_no"]` tiesiai: D-23 simetrija čia negalioja („mhm nu“ – niekas neperklausia, tik „taip“ priimamas). Vartai sprendžia, ar skambutis apskritai tęsiasi.

## Daroma
1. Expectation `problem` (`value_type` = problemos tipas iš `knowledge/intents.yaml` katalogo):
   - taisyklių skaitytuvas: L1 trigeriai; paneigimas („problemų neturiu“) → `NO`;
   - modelio skaitytuvas: bendras reader su katalogo variantais; kontekstas – paskutiniai išgirsti sakiniai (`problem_classifier_heard_tail`).
2. D1 (Andrius patvirtino): pasitikėjimas be naujo `Reading` lauko – validatorius modelio rodmenį paverčia rūšimi: ≥ `problem_llm_commit_confidence` → stiprus `VALUE`; ≥ `problem_llm_confirm_confidence` → silpnas `VALUE` (per `case.confirm` – „Ar gerai suprantu – …?“); mažiau → `UNCLEAR`; nežinomas tipas → `OTHER_ANSWER`. Slenksčiai lieka `limits.yaml`.
3. D2 (Andrius patvirtino): naujo LLM kvietimo nepridėti – jei šio ėjimo perceive grąžino problemos etiketę („Wave 2a“), ji yra modelio rodmuo; atskiras kvietimas – tik kai jos nėra.
4. `problem_guess` atsakymas – klausimas `problem_confirm` su 8 `AnswerKind` handleriais: `YES` → priimti; `NO` / naujas tipas → skaityti iš naujo; `UNCLEAR` („mhm nu“) → perklausti vieną kartą (riba `limits.yaml`); `QUESTION` / `FAREWELL` / `REFUSAL` – kaip T23 laisvi ėjimai.
5. Ribos tipai (`not_ours`, `chat`) ir vartų limitas (`problem_gate_max_turns`) lieka variklio taisyklėmis su vardu; keičiasi tik skaitymas.
6. Testai per `stage.plan` kiekvienai rūšiai + sekantis ėjimas, mišrūs ėjimai; golden – `problem`, `problem_confirm` atvejai failo gale; po kiekvieno golden pakeitimo patikrinti, kad JSON validus.
7. Abu režimai: `UNDERSTANDING=legacy` lieka veikiantis iki N4 (legacy kelias pagal T21 šabloną).

**Nedaroma:** `classify_step` Case žingsniams (N3); `reply.py`, `requests.py` (N2 likutis); `understand_ticket` / `understand_identity` trynimas (N4); katalogo (`intents.yaml`) turinio keitimas; T23 radinys 5 („Nebenoriu“). Promptai – tik pasiūlymas, suderinus su Andriumi įrašomi į `docs/review/PROMPTAI.md`.

## Atlikta, kai
- [ ] `_problem_gate_reply` neskaito teksto (likusios vietos pagrįstos „Sprendimai eigoje“); `classify_problem_llm` kviečiamas tik per sluoksnį
- [ ] startup handlerių patikra `[]`; suite žalias abiem režimais; ruff
- [ ] eval šakos kodu (Andrius, `git switch --detach`, p95 A/B toje pačioje sesijoje prieš `develop`): pass ≥ 162/162, flaky ≤, golden ≥ (layer 150/165) be naujų NO/REFUSAL/FAREWELL klaidų, p95 ≤ +10 %, LLM kvietimų ≤ 1737
- [ ] ARCHITECTURE, STATUS, ROADMAP tame pačiame PR; `/code-review high`; būsena `peržiūra`

## Pastabos sesijai
Šablonai: T21 (identifikacija, legacy failas), T23 (`free.py`). G1 offline atkartojamas tik su `CLASSIFIER=on`. Pamokos: T11 (Grep visas vietas, kurios skaito rūšį), T16 (žodynas ant priešdėlių ir linksnių), T15 (env vėliavų nutekėjimas), T21 (testas tvirtina laukiamą kelią), T22 (mišrūs ėjimai; LLM kvietimas be galimybės praeiti validatorių nereikalingas), T23 (JSON konfliktai sprendžiami įrankiu ir tikrinami), T24 (kiekvienas pakartotinis klausimas turi ribą `limits.yaml`).

## Kaip paleisti šakos eval (Andrius, pagrindinis checkout, p95 A/B toje pačioje sesijoje)
Worktree neturi `.env`. Bazė ir šaka leidžiamos iš eilės, kiekvienam paleidimui savas `--json`:
```powershell
git stash push -u -m t25-eval
git fetch origin
git rev-parse HEAD                                   # užsirašyti, į ką grįžti
git switch --detach origin/develop
uv run python chatbot_core/src/agent/eval/run_eval.py --runs 3 --json t25_base.json
git switch --detach origin/claude/understanding-problem-gate-f4dfa1
uv run python chatbot_core/src/agent/eval/run_eval.py --runs 3 --json t25_branch.json
uv run python chatbot_core/src/agent/eval/perception/run.py --reading --json t25_reading.json
git switch --detach <užsirašytas commit>             # arba: git switch develop
git stash list                                       # rasti t25-eval
git stash apply stash@{N}; git stash drop stash@{N}
```
Kriterijai: pass ≥ 162/162, flaky ≤ bazės, golden layer ≥ 150/165 senajame rinkinyje be naujų
NO / REFUSAL / FAREWELL klaidų (nauji PG01–PG10, PC01–PC08 – atskirai; PG04, PG09, PG10 skaito
modelis), p95 (`user_turn` → `agent_reply`) šaka ≤ bazė +10 %, LLM kvietimų ≤ 1737 (ir ≤ bazės).
Atkreipti dėmesį į G1 ir scenarijus, kur vartai spėja („Ar gerai suprantu“): `problem_gate` trace
veiksmai `guess_asked`, `guess_reasked`, `guess_denied`, `guess_not_asked`.

## Sprendimai eigoje
- 2026-12-09 · Andrius patvirtino planą su rekomendacija A: atskiras modelio kvietimas lieka
  `classify_problem_llm` (jo promptas nekeičiamas), bet kviečiamas tik per sluoksnį –
  `understanding/rules/problem.py:model_read`, kurį `read()` kviečia vietoj bendro skaitytuvo
  kvietimo. Promptų pakeitimų nėra (`PROMPTAI.md` nekeičiamas).
- D2: šio ėjimo perceive etiketė į skaitytuvą ateina per `Expectation.context["perceived"]`
  (tik kai perceive skaitė tą pačią ištarą), sakiniai – `context["heard"]`. Modelio rodmens
  citata = visa ištara: tipas skaitomas iš žodžių visumos, ne iš jų dalies.
- D1: silpnas VALUE – pastaba `confirm` (`Reading.notes`), naujo lauko nėra. Patvirtinimo
  klausimas – katalogo `confirm_question_key` („Ar gerai suprantu – …?“), ne `case.confirm`
  (Case prieš identifikaciją dar nėra).
- „Taip“ / „ne“ į spėjimą skaitomi `identify.yes_no` (žodžiais, abi pusės vienodai): legacy
  `detect_yes_no` „Nežinau“ skaitė kaip „ne“. „Ne, internetas neveikia“ į tą patį spėjimą – ir
  „ne“, ir spėjimas → UNCLEAR (perklausiama).
- „Ne“ į spėjimą: spėjimas paleidžiamas ir tame skambutyje nebeperklausiamas
  (`intake.problem_denied`); aiškus to paties tipo rodmuo (≥ commit) priimamas. Legacy po „ne“
  modelis iš tos pačios uodegos dažnai spėdavo tą patį ir klausdavo vėl. Elgsenos pakeitimas.
- Klausimas, atsisveikinimas ar „nebenoriu“ į spėjimą – spėjimas paleidžiamas be „ne“, ėjimas
  skaitomas kaip `problem` (klausimas → narratorius; atsisveikinimą jau paima head `free_turn`).
  Modelis po klausimo gali vėl spėti tą patį tipą – kaip legacy.
- Tipas be patvirtinimo klausimo rakto: legacy nustatydavo `problem_guess` ir eidavo į kopėčias
  (kabantis spėjimas be klausimo); dabar spėjimas nenustatomas.
- Ribos tipas (not_ours / chat), perskaitytas taisyklėmis, tvarkomas prieš vartų limitą (kaip
  legacy intake vienkartinis žymuo; layer kelyje jis išvalomas ir neskaitomas). Šiandien katalogas
  ribos tipams trigerių neturi – praktiškai ribos tipą duoda tik modelis (po limito,
  `not_a_customer` nežymimas – kaip legacy).
- Vartų limitas tikrinamas prieš modelio skaitymą (kaip legacy): pirma skaitoma tik taisyklėmis
  (`rules_only`, be trace), po limito – pilnas skaitymas.
- Modelio jungiklis – bendras `reader.llm_enabled()`: be `CLASSIFIER=off` ir `UNDERSTAND=off`
  vartai modelio nekviečia (legacy tikrino tik `CLASSIFIER`).
- `intake._apply_problem`, priimdamas pirminę problemą, išvalo `problem_guess` (anksčiau likdavo
  kabėti, kai klientas pats įvardydavo problemą atsakydamas į spėjimą).
- Pakeisti du esami testai (`tests/problem/test_classification.py`): ribos atsakymas – layer
  skaito ėjimo etiketę, ne įšvirkštą vienkartinį žymą; „L2 skaito uodegą“ – paskutinis
  fragmentas be L1 trigerio (L1 sugautas sakinys tikrame skambutyje vartų nepasiekia – intake jį
  priima anksčiau).
- `/code-review high` radinys 1 (Andrius: taisyti): spėjimas, kurio ėjimą paėmė atsisveikinimas
  (end-confirm) ar pasisveikinimas, likdavo laukti, ir vėlesnis „ne“ jį atmesdavo visam skambučiui.
  Dabar spėjimas atsakomas tik ėjime iškart po jo klausimo (`intake.problem_confirm_turn` –
  kliento ėjimų skaičius `len(heard_utterances)`); vėliau jis paleidžiamas be „ne“ (`guess_stale`).
  Radiniai 3–4 (testai): pridėti `problem` rūšių testai per grafą su sekančiu ėjimu, atsisveikinimo
  testas tikrina tikslų kelią (`dialog.confirm_end`). Radiniai 2, 5, 6 – netaisyti (Andrius).
- `problem_gate.py` teksto neskaito (lieka env `NARRATOR_QUESTIONS`); `classify_problem_llm`
  kviečiamas tik iš `rules/problem.py` ir `problem_gate_legacy.py`. Inventorius: 217 → 216 vietų
  `decide/` (109 legacy failuose).

## Rezultatas
Commit'ai: `040dd2f` (užduotis), `7b5c8d2` (vartai per sluoksnį), `6cf68e6` (review radinys 1 ir
testai). Suite abiem režimais žalias (layer 3863, legacy 3874), ruff švarus, startup handlerių
patikra `[]`. `/code-review high`: 1 svarbus (pataisytas), 5 smulkūs (2 testų – pataisyti; 2, 5, 6 –
palikti). Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...claude/understanding-problem-gate-f4dfa1

Sujungta: PR #195 (`0ebf964`). Eval rezultato repo nėra – eval kriterijus (pass, golden, p95 A/B,
LLM kvietimai) neįrodytas.

Liko: eval pagal komandas aukščiau; smulkūs review radiniai 2 (žodžių neturintis fragmentas
atmeta modelio etiketę), 5 (nežinomos etiketės trace su mažu pasitikėjimu), 6 (`UNDERSTAND=off`
išjungia ir vartų klasifikatorių) – palikti sąmoningai. Pamokos – `docs/lessons.md` (T25).
