# T22 — Supratimo sluoksnis numatytuoju ir likučiai

**Būsena:** retro · **Šaka:** `claude/understanding-default-layer-179c31` · **ROADMAP:** Stage 2 (E7)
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
- [x] suite žalias layer (numatytasis) ir `UNDERSTANDING=legacy` režimais; ruff; startup handlerių patikra
- [ ] eval šakos kodu prieš `peržiūra` (Andrius): pokalbių eval `--runs 3` + golden `--reading`;
      kriterijai – pass rate ≥ 156/162, flaky ≤, golden ≥ 88 be naujų NO/REFUSAL/FAREWELL klaidų,
      p95 (trasos `user_turn` → `agent_reply`) ne daugiau +10 %, LLM kvietimų ≤ (T21: 1760)
- [x] „mhm nu“ niekada nepatvirtina adreso (testas tvirtina perklausimą)
- [ ] docs, `/code-review high`, compare URL + EN title/description, būsena `peržiūra`

## Kaip paleisti šakos eval (Andrius, pagrindinis checkout)
Worktree neturi `.env`, tad eval leidžiamas pagrindiniame checkout'e su šakos kodu:
```powershell
git stash push -u -m t22-eval          # README pakeitimas, juodrastis.md
git fetch origin
git switch claude/understanding-default-layer-179c31   # arba push'inta šaka
uv run python chatbot_core/src/agent/eval/run_eval.py --runs 3 --json t22_layer_run1.json
uv run python chatbot_core/src/agent/eval/run_eval.py --runs 3 --json t22_layer_run2.json   # jei reikia antro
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
- Įgyvendinant (sesija):
  - **Numatytasis:** `understanding.mode()` – `layer`, jei vėliava nenustatyta ar nežinoma; config
    puslapyje `layer` pirmas; testų sąlygos skaito `layer_on()` (anksčiau `os.getenv(...) == "layer"`
    be vėliavos rodė legacy).
  - **T20 legacy-only testai** (krito layer režimu) – visi perrašyti abiem keliams, nė vienas nepažymėtas
    legacy-only: `test_llm_contacts.py` (4) ir `test_contact_dialogue.py` (2) tą patį modelio atsakymą
    paduoda ir layer skaitytuvui (`understanding.reader._llm_read`); `test_llm_contacts.py` leidžiamas
    abiem režimais (layer klausimą apie numerį gali perskaityti kaip klausimą – narratorius atsako,
    numeris nepaimamas); `test_graph.py` – telefono klausimas jau užduotas (layer neskaito ėjimo, kuris
    atidaro dialogą); `test_engine_read.py` – skaičiuojami abu modelio kvietimai (perceive arba skaitytuvas).
  - **Dvejonė:** `perceive/detectors.is_hesitant_yes` (žodynas `sound_yes`, `hesitation_words`);
    layer – `rules/identify.yes_no`, `read_name_confirm`, `rules/ticket._read_back` (stiprus UNCLEAR);
    legacy – `detect_address_confirm`, `name_confirm_legacy`, `ticket_legacy` read-back. Vardo
    perklausimui dvejonė – ne „taip“: vardas lieka, ėjimas eina toliau (kaip klausimui).
  - **„Lemputės dega“:** `perceive/caller.reports_the_case` (kliento faktas arba `case_report_stems`) –
    vardo taisymas neskaitomas abiem keliais; faktas užfiksuojamas (`lights=on`). Taip pat
    „Internetas neveikia“ (anksčiau tapdavo vardu „Internetas“).
  - **`ticket_cancel_confirm`:** modelio VALUE `cancel` → UNCLEAR (`llm_cancel`, `rules/ticket.adjust`);
    UNCLEAR su `llm_no` / `llm_refusal` / `llm_cancel` – klausimas dar kartą (vieną kartą,
    `TicketContext.cancel_confirm_reasked`), toliau – registracija tęsiama.
  - **`post_registration_phone`:** taisyklės skaito pačios (FAREWELL / NO / YES / OTHER_ANSWER,
    stiprus) – visi šie handleriai vienodi (`_ph_other`). Modelio kvietimas su skaičiais atsisakytas
    po `/code-review` (žr. žemiau). Golden R57 „Nieko daugiau“: `other_answer` → `farewell` (`detect_farewell`;
    handleris tas pats).
  - **„Ar …?“:** `is_real_question` – sakinys, prasidedantis žodžiu „ar“ (ne „dar“, ne „ar“ sakinio
    viduryje). „O ar … kainuos?“ `known_gap` (I-) lieka.
  - **Testų pagalbininkas** `tests/understanding_layer/conftest.reading` po validatoriaus taiko ir
    klausimo `adjust` – kaip tikras skaitytuvas (kitaip `llm_cancel` testas jo neperėjo).
  - Matricos (`test_ident_matrix.py`): „mhm nu“ eilutės – dabar UNCLEAR ir perklausimas (kaip modelio
    UNCLEAR eilutės); „Lemputės dega“ vardo perklausimui – `other_answer`, ne vardas;
    `test_ticket_matrix.py`: modelio NO / REFUSAL atšaukimo patvirtinimui – klausiama dar kartą.
  - Nauji testai `tests/understanding_layer/test_t22_gaps.py` (abu keliai, kur taikoma); golden
    `cases_reading.json` +13 (T01–T13).
- `/code-review high` (6 radiniai), Andrius: taisyti 1–3, atskirais commit'ais:
  1. Vardo pataisymas su gedimo žodžiais („Ne, mano vardas Jonas, internetas neveikia“) prarasdavo
     vardą – `reports_the_case` dabar taikomas tik trumpam atsakymui be „ne“ ir be „mano vardas“.
  2. `post_registration_phone` modelio kvietimas buvo beprasmis: numerį iš ≥ 6 skaitmenų taisyklės
     jau paima, o trumpesnio modelio numerio validatorius niekada nepriima (`grounded_phone`) – tik
     papildomas kvietimas uždarymo ėjime. Grąžinta `use_llm=False`, klausimą skaito taisyklės
     (pakeistas Andriaus patvirtintas variantas „tik su skaičiais“).
  3. „Ar …?“ skaitomas tik paskutiniame sakinyje: „Ar gerai užrašėte? Taip, teisingai“ – „taip“.
  Liko: 4 (`cancel_confirm_reasked` neatstatomas), 5 („mhm nu“ į `ticket_phone` – buvo ir anksčiau),
  6 (golden R57 lūkestis) – netaisyta.

- Eval (Andrius, pagrindinis checkout, kodas `320f427`, 2026-12-08, vienas paleidimas):
  - Pokalbių eval `--runs 3`: 156/162, flaky 0. Nepraeina tik G1 (0/3) ir S4b (0/3) – abu T24.
    S4b T21 layer buvo 3/6: lemia analitiko signalas ėjime „Gerai, ačiū, veikia. Alio, kada dėl
    routerio paskambinsit?“ (`side_topic` → bilietas, kitaip `question_passthrough` → `declined`);
    T22 pakeitimai iki ten nepasiekiami.
  - LLM kvietimai 1751 (≤ 1760).
  - Golden `--reading`: tie patys 97 atvejai – layer 88 (kaip T21), legacy 60; visas rinkinys layer
    116/128, T01–T13 13/13; R42, R44, R55–R57 (T20 `unclear`) dabar teisingi. Naujų NO / REFUSAL /
    FAREWELL klaidų nėra (R50 – ta pati kaip T21). R40 / R41 modelis grąžina `yes` su `register`
    vietoj `value register` – handleris tas pats (`_resume`).
  - **Nepraėjo: p95** (`user_turn` → `agent_reply`) 3200 ms prieš T21 layer 2187 / 2348 ms
    (+36–46 %; metodas patikrintas – legacy 3463 ms atkartotas). Pagal trasas – modelio delsa, ne
    kodas: kvietimų skaičius ėjimui toks pat (0/1/2/3 – 35/34/31/0,4 % prieš 35/33/31/0,5 %),
    lėčiausių 5 % ėjimų laikas – 99,5 % modelio kvietimai, kiekvienos rolės vidutinė trukmė
    +15–20 % (reader 1072 prieš 899–919, perception 1335 prieš 1102–1166, speak 839 prieš 736 ms –
    speak T22 nelietė). **Atvira:** Andrius palygins vėliau (bazė `85e0d59` su layer tomis pačiomis
    tiekėjo sąlygomis).

## Rezultatas
- Commit'ai: `0e2db33`…`0be91c6` šakoje `claude/understanding-default-layer-179c31`.
- Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...claude/understanding-default-layer-179c31
- Liko: p95 palyginimas su baze (`85e0d59`, layer) tomis pačiomis sąlygomis; review radiniai 4
  (`cancel_confirm_reasked` neatstatomas), 5 („mhm nu“ į `ticket_phone` – buvo ir anksčiau),
  6 (R57 priežastis prie atvejo); golden R40 / R41 (`yes` + `register` vietoj `value register`) –
  lūkestis ar promptas; G1, S4b (T24), I13 (N4).
- Retro (2026-12-08, prieš merge, Andriaus sprendimu – toje pačioje šakoje): 4 pamokos
  `docs/lessons.md`. Pavyko – numatytasis layer, T20 testai abiem keliams, golden nenukrito.
  Nepavyko – per plačios naujos taisyklės ir beprasmis modelio kvietimas (rado `/code-review`),
  p95 be bazės tomis pačiomis sąlygomis, klaidingos eval perjungimo komandos.
