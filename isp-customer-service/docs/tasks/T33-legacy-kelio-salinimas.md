# T33 – N4a: legacy skaitymo kelio ir `UNDERSTANDING` jungiklio šalinimas

**Būsena:** vykdoma · **Šaka:** `claude/delete-legacy-understanding-0e9913` · **ROADMAP:** E8 (N4a)

## Tikslas
Vienas būdas skaityti skambinančiojo atsakymus – supratimo sluoksnis (D-29). Legacy kelias ir `UNDERSTANDING=layer|legacy` jungiklis ištrinami.

## Kodėl
`layer` numatytasis nuo T22, eval jį patvirtino (T26: 162/162, T28: 161/162). T31 („klausimo savininkas“) keis klausimų atidarymą ir atsakymų priskyrimą; su legacy keliu tai reikėtų daryti dviem režimais arba palikti legacy sugedusį. 2225 eilutės niekada nevykdomo, bet prižiūrimo kodo.

## Daroma
1. Ištrinti 8 `chatbot_core/src/agent/decide/rules/*_legacy.py` (`closing`, `head`, `identify_phase`, `name_confirm`, `problem_gate`, `reply`, `requests`, `ticket`) ir `mode()` šakas jų iškvietėjuose.
2. Jungiklis: `agent/understanding/__init__.py` (`mode()`, `MODES`), `app/runtime_config.py` (konfigūracijos puslapio įrašas), `agent/eval/run_eval.py` (`--understanding`, `UNDERSTANDING=` išvestis), `agent/eval/perception/run.py`, `agent/perceive/perception.py`.
3. Testai: pašalinti legacy parametrizaciją ir tik-legacy testus (`tests/understanding_layer/test_flag.py` ir kt.). Jei legacy testas dengia atvejį, kurio `layer` testai nedengia, jo netrinti, o perrašyti `layer` testu per `stage.plan`.
4. `scripts/refactor_acceptance.py`: patikra, kad `src/` nebėra `_legacy` ir `UNDERSTANDING`.
5. Docs: `ARCHITECTURE.md` legacy nuorodos; `DECISIONS.md` D-29 – viena „Consequences“ eilutė (N4a: legacy path and flag deleted), kitų neperrašant; `STATUS.md`, ROADMAP E8 – N4a atlikta; `POKALBIO_SUTARTIS.md` legacy nuorodos, jei yra.

## Nedaroma
`layer` kelio elgesio keitimų; lemų ir CI patikros, kad `decide/` neskaito teksto (N4b); `case_rule.py` teksto skaitymo (N3); promptų.

## Atlikta, kai
- [ ] `src/` nebėra `_legacy` failų ir `UNDERSTANDING`; `refactor_acceptance.py` praeina
- [ ] `pytest` ir `ruff` žali; ataskaitoje – kiek testų pašalinta, kiek perrašyta ir kodėl; jokio nepadengto `layer` atvejo
- [ ] eval ne prastesnis už bazę (T28: 161/162) – worktree'e eval negalima, sesija klausia Andriaus, kaip paleisti
- [ ] docs atnaujinti tame pačiame PR; būsena `peržiūra`

## Sprendimai eigoje
(sesija čia užrašo, ką aptarėme ir nusprendėme)

## Rezultatas
(commit'ai, compare URL, kas liko)
