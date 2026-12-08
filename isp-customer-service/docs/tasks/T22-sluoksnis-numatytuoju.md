# T22 — Supratimo sluoksnis numatytuoju ir likučiai

**Būsena:** vykdoma · **Šaka:** `claude/understanding-default-layer-179c31` · **ROADMAP:** Stage 2 (E7)
**Priklauso nuo:** T20 (#182), T21 – sujungti į `develop` (`85e0d59`)
**Plano šaltinis:** `docs/review/PLANAS_supratimo_sluoksnis.md`; D-29, D-23

## Tikslas
`UNDERSTANDING=layer` tampa numatytuoju – kiekvienas skambutis eina per supratimo sluoksnį; kartu
sutvarkomi T20 / T21 palikti supratimo likučiai, kad layer kelias būtų pilnas ir be žinomų pavojingų
spragų. `legacy` lieka pasirenkamas (env, config puslapis) iki N4.

## Kodėl
- T21 vartai praeiti: golden 88 prieš 60, eval 157/162 prieš 156/162, ėjimo p95 3463 → ~2200–2350 ms,
  LLM kvietimų ne daugiau.
- Kol numatytasis `legacy`, nei Andriaus skambučiai, nei kitos užduotys (N2a) sluoksnio nenaudoja.
  Gyvi skambučiai nedaryti – numatytasis layer ir bus tikroji patikra; atgal – viena vėliava.

## Apimtis
**Daroma:**
1. `understanding.mode()` → `layer`, kai vėliava nenustatyta ar nežinoma; config puslapis, `run_eval.py`
   `--understanding`, D-29 „Consequences“.
2. Suite numatytai su layer; 8 T20 legacy-only testai perrašomi layer keliui arba pažymimi legacy-only su
   priežastimi; testų sąlygos skaito `layer_on()`, ne `os.getenv`.
3. Pavojingos spragos (abiem keliais): „mhm nu“ (garsas + dvejonė) patvirtinimo klausimui → UNCLEAR →
   perklausimas; „Lemputės dega“ vardo perklausimui – ne vardas.
4. `ticket_cancel_confirm` ir `post_registration_phone` gauna LLM skaitytuvą; `is_real_question`
   atpažįsta „Ar …?“.
5. Testai per `stage.plan` (kiekviena rūšis + sekantis ėjimas, tvirtinamas laukiamas kelias), golden set.
6. STATUS, ARCHITECTURE §6 ir §14, ROADMAP E7, DECISIONS D-29 – tame pačiame PR.

**Nedaroma:** I13 „nebe-“ kaip „ne“ (spręs N4 lemos), G1 ir S4b (T24), N2 laisvi ėjimai, legacy
trynimas, spaCy. Promptų pakeitimai – tik pasiūlymas, pritarus įrašomi į `docs/review/PROMPTAI.md`.

## Atlikta, kai
- [ ] suite žalias layer (numatytasis) ir `UNDERSTANDING=legacy` režimais; ruff; startup handlerių patikra
- [ ] eval šakos kodu prieš `peržiūra` (Andrius): pokalbių eval `--runs 3` + golden `--reading`;
      kriterijai – pass rate ≥ 156/162, flaky ≤, golden ≥ 88 be naujų NO/REFUSAL/FAREWELL klaidų,
      p95 (trasos `user_turn` → `agent_reply`) ne daugiau +10 %, LLM kvietimų ≤ (T21: 1760)
- [ ] „mhm nu“ niekada nepatvirtina adreso (testas tvirtina perklausimą)
- [ ] docs, `/code-review high`, compare URL + EN title/description, būsena `peržiūra`

## Kaip paleisti šakos eval (Andrius, pagrindinis checkout)
Worktree neturi `.env`, tad eval leidžiamas pagrindiniame checkout'e su šakos kodu:
```powershell
git stash push -u -m t22-eval          # README pakeitimas, juodrastis.md
git fetch origin
git switch claude/understanding-default-layer-179c31   # arba push'inta šaka
uv run python chatbot_core/src/agent/eval/run_eval.py --runs 3 --json t22_layer_run1.json
uv run python chatbot_core/src/agent/eval/perception/run.py --reading --json t22_reading.json
git switch develop
git stash list                         # rasti t22-eval įrašą
git stash apply stash@{N}; git stash drop stash@{N}
```
Numatytasis dabar `layer`, todėl `--understanding` nereikia. Kiekvienam paleidimui savas `--json`.
Ėjimo trukmė ir LLM kvietimai – iš eval trasų, kaip T21.

## Pastabos sesijai
- Šablonas – T20 / T21 (`tests/understanding_layer/`).
- Pamokos: keičiant rūšį Grep visas vietas, kurios ją skaito (T11); žodynas ant priešdėlių ir linksnių
  (T16); env vėliavų nutekėjimas (T15); testas tvirtina laukiamą kelią (T21); po `ruff --fix` – abu
  režimai (T21).

## Sprendimai eigoje
- 2026-12-08 · Andrius patvirtino planą:
  - **Dvejonė:** „taip“ tik iš garso (mhm, mhmm, aha) kartu su dvejonės žodžiu (nu, na, e, hm, mm…) →
    UNCLEAR. Plikas „Mhm“ / „Aha“ ir „Nu taip“ lieka „taip“. Taikoma adreso / pasiūlymo patvirtinimui,
    vardo perklausimui ir numerio read-back – vienas helper'is, abiem keliais.
  - **`post_registration_phone`:** modelis kviečiamas tik kai tekste yra skaitmenų ar skaičių žodžių,
    o taisyklės numerio nesurinko (klausimas neatstoja perceive kvietimo – kitaip +1 kvietimas ėjimui).

## Rezultatas
(commit'ai, compare URL, kas liko)
