# T15 — Vėliava config'e, eval įrašas ir identify ribos

**Būsena:** vykdoma · **Šaka:** `feat/phase-flag-config-eval` · **ROADMAP:** P1

## Tikslas
Iš config ir eval istorijos matyti, kuriuo keliu (su vėliava ar be) vyko skambutis ar eval; identify kodo konstantos – `limits.yaml`.

## Kodėl
Architektūros M4 + M5 ir T12 radinys „eval įrašas“. Vėliava dabar tik `os.getenv("PHASE_OWNED")` (`chatbot_core/src/agent/identify/__init__.py:15`), `eval/history.py` jos neįrašo – kelias spėjamas iš scenarijų skaičiaus. Prieš M3 (eval abiem keliais `--runs 3`, sprendimas dėl vėliavos pagal nutylėjimą) istorija turi aiškiai rodyti kelią.

## Apimtis
- Daroma:
  1. `PHASE_OWNED` į runtime config (matoma config puslapyje ir `versions`); env lieka perrašymu. Pirmenybės tvarką – planuojant, pasiūlyk Andriui.
  2. Eval: vėliava nurodoma per scenarijų (dabar `requires_env`, `run_eval.py` ~463), įrašoma į `logs/eval/history.jsonl`; scenarijaus ID paleidimo failo varde ar antraštėje (dabar failai sunumeruoti pagal eilę); `history.py diff` atskiria kelius.
  3. M5: `idf.refusals >= 2` (`decide/rules/identify_phase.py:65`) ir kitos identify kodo konstantos → `chatbot_core/src/agent/knowledge/limits.yaml` (D-17). Pirma konstantų sąrašas Andriui, tada keitimas.
- Nedaroma: vėliava pagal nutylėjimą (M3 sprendimas), senų laiptų šalinimas, eval leidimas be Andriaus.

## Atlikta, kai
- [ ] testai: vėliava iš config ir env; įrašas istorijoje; ribos iš `limits.yaml`
- [ ] testai žali (`uv run pytest`), ruff švarus
- [ ] vienas `--only` paleidimas abiem keliais rodo skirtingą vėliavą `history.jsonl` (leidžia Andrius)
- [ ] `docs/ARCHITECTURE.md` §13 ir STATUS.md atnaujinti

## Sprendimai eigoje
- 2026-12-05: planas patvirtintas.
  - Pirmenybė: env > config puslapis > off. Puslapio pakeitimas veikia iškart; paleidžiant išsaugota
    reikšmė (`.api_config.json`) env neperrašo. Eval config failo neskaito – kelią renka `--phase-owned`
    (numatyta – env).
  - Scenarijus reikalauja kelio (`"phase_owned": "identify"` vietoj `requires_env`), kitame kelyje – skip,
    kad abiejų kelių sumos būtų palyginamos.
  - Kelias įrašomas `versions.flags.phase_owned` (trace `session_start`, monitoring, `history.jsonl`);
    scenarijaus ID – trace failo vardo gale.
  - M5: į `limits.yaml` keliamos 5 elgsenos ribos (`ident_refusals_max`, `ident_reader_min_words`,
    `ident_choice_match_min`, `ident_repeat_heard_min_words`, `ident_choices_max`); slot pasitikėjimai,
    žodžių ilgiai ir apkarpymai lieka kode (mechanika).

## Rezultatas
(commit'ai, compare URL, kas liko)
