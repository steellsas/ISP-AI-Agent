# T21 — Identifikacija per supratimo sluoksnį

**Būsena:** retro · **Šaka:** `feat/understanding-identification` · **ROADMAP:** Stage 2 (E5a, E7)
**Priklauso nuo:** T19 (#184), T20 (#182) – abu sujungti į `develop`
**Plano šaltinis:** `docs/review/PLANAS_supratimo_sluoksnis.md`; D-29, D-23

## Tikslas
Kiekvieno identifikacijos klausimo atsakymą skaito T20 sluoksnis: `Expectation` → vienas skaitytuvas
(taisyklės, tada vienas LLM kvietimas) → validatorius → `Reading` → handleris kiekvienai `AnswerKind`.
Seni frazių atitikimai identifikacijoje lieka tik legacy kelyje už vėliavos `UNDERSTANDING`.

## Kodėl
- Identifikacija – kiekvieno skambučio pradžia; `identify_phase.py` ir `rules/identification.py`
  skaito žalią tekstą apie 40 vietų, o `_llm_reading` (`understand_identity`) turi savo formą.
- Gyvas skambutis 20261207-144218 (po T18) parodė frazių kodo klaidas: „nes“ skaitomas kaip neigimas
  (`negated_word: \bne\w*`), modelio „ne“ priimamas kaip tikras „ne“ (o jo „taip“ tik perklausia –
  D-23 asimetrija), pabaigos frazė „Nei adreso, nei abonento kodo rasti negaliu“ netiesa (kodas buvo
  rastas). Taisome sluoksniu, ne naujomis frazėmis.

## Apimtis
**Daroma:**
1. Sluoksnio apibendrinimas: `Reading.parts` (adreso dalys, kodas, vardas su citatomis),
   taisyklių skaitytuvų registras vietoj tiesioginių `rules.ticket` importų, validatorius tikrina
   kiekvieną dalį.
2. Identifikacijos klausimai šeimomis (`ident_confirm`, `ident_choice`, `ident_part`, `ident_code`,
   `ident_again`, `ident_city_unserved`, `name_confirm`), kiekvienam `Expectation` ir handleriai
   visoms 8 rūšims; startup patikra.
3. `identify_phase.py` → `identify_phase_legacy.py` (skaitymas be pakeitimų); bendra mechanika –
   `identify_mech.py`; naujas `identify_phase.py` be teksto vietų. `understand_identity` ir
   `ident_reader.md` – tik legacy.
4. Reikšmės iš skaitytuvo su citata; mechanika lieka kodu (kodo skaitmenų sujungimas, `resolve_address`).
5. 1442 problemos: „nes“ – taip/ne tik žodžiais; vien modelio „taip“ / „ne“ ar jų konfliktas →
   patikslinimas (D-23 simetrija); kodu rastas klientas → „ar paslauga neveikia adresu X?“, „ne“ →
   „kokiu adresu?“; išnaudojus klausimus – „ar turite dar informacijos?“, nauja info atstato
   skaitiklius, pabaiga sako tiesą (callback įrašas, D-23 variantas A, lieka).
6. E5a kandidatai, kuriuos sluoksnis uždaro natūraliai: plikas „5“ po `apartment_again`; paprašytas
   paraidžiavimas „V kaip Vilnius…“; „Neturiu jokio kodo“ į `address_again`; klausimas į
   `address_confirm` po reopen.
7. Testai per `stage.plan` (kiekviena rūšis + sekantis ėjimas), golden set su identifikacijos
   atvejais (logai, 1442, „nebe-“, „nes“, „nesgi“ abiem kryptimis), teksto vietų skaičius → 0.
8. ARCHITECTURE, STATUS, ROADMAP, DECISIONS (D-23 Status, D-29 Consequences) – tame pačiame PR.

**Nedaroma:** N2 (head / closing / reply, išskyrus `name_confirm`), Case žingsniai, spaCy lemos,
legacy ir vėliavos trynimas, vietinis modelis, „Dainų gatvė 5 5“ (registro alternatyvos), paties
kliento pradėtas paraidžiavimas, `stuck_backstop` problemos vartuose. Promptai – tik suderinti su
Andriumi, įrašomi į `docs/review/PROMPTAI.md`.

## Atlikta, kai
- [x] pilnas suite + ruff žali; startup handlerių patikra praeina
      (layer – tik 8 `develop`'e krentantys T20 testai)
- [x] teksto vietų `identify_phase` / `identification` → 0; kas lieka (mechanika) – išvardinta
- [x] identifikacijos golden set su tikru LLM (Andrius, iš pagrindinio checkout'o)
- [x] eval `I*`/`S*` `legacy` vs `layer` `--runs 3`: layer ne blogesnis; latencija iš eval trasų
      (`latency_report.py` skaito tik balso skambučius); uždaro ir T19 laukiantį eval
- [ ] gyvi balso skambučiai ID-1, 2, 6, 7 + 1442 scenarijus (Andrius: šiai užduočiai nedaroma)
- [x] D-23 asimetrija išspręsta (simetrija) ir aprašyta
- [x] docs, `/code-review high`, compare URL + EN aprašymas, būsena `peržiūra`

## Pastabos sesijai
- Šablonas – T20 (`decide/rules/ticket.py`, `understanding/rules/ticket.py`, `tests/understanding_layer/`).
- Pamokos: keičiant rūšį Grep visas vietas, kurios ją skaito (T11); žodyno pakeitimai ant priešdėlių
  ir linksnių (T16); env vėliavų nutekėjimas (T15); teiginį „variklis daro X“ tikrinti iki `stage.plan` (T10).

## Sprendimai eigoje
- 2026-12-08 · Andrius patvirtino planą:
  - D-23: simetrija – taip / ne patvirtinimo klausimui veikia tik su skambintojo žodžiu ir kai modelis
    neprieštarauja; kitaip patikslinama;
  - legacy: skaitymo kodas kopijuojamas į `identify_phase_legacy.py`, bendra mechanika – `identify_mech.py`;
  - pabaigos politika (nepasiduoti anksčiau už klientą) – T21 viduje, abiem keliais; callback įrašas
    (D-14, D-23 variantas A) lieka, keičiama tik frazė;
  - įtraukiami 4 E5a kandidatai, kuriuos sluoksnis uždaro natūraliai;
  - viena vėliava `UNDERSTANDING=layer` – bilietas ir identifikacija.
- Įgyvendinant (sesija):
  - **Kontraktas:** `Part(key, value, quote, confidence)`, `Reading.parts`, `Reading.signals`
    (`same_address`, `said_before`, `spelling`, `code_wait`, …), `Expectation.parts`,
    `Expectation.consensus`. Taisyklių skaitytuvų registras `understanding/rules/__init__.py`
    (`module_for`), validatorius tikrina kiekvieną dalį atskirai ir išmeta netinkamą.
  - **Klausimai `lazy`:** identifikacijos klausimai neskaitomi perceive'e (`replaces_perception=False`),
    juos skaito fazė, kai paima ėjimą (`dispatch.read_now`). Taip legacy perceive lieka nepaliestas,
    o LLM kviečiamas tik kai fazė tikrai skaito.
  - **Sutarimas (D-23 simetrija):** `ident_confirm` taip / ne iš taisyklių ilgesniam nei
    `fast_read_max_words` atsakymui – silpnas; modelis paklausiamas; priešingas modelio atsakymas →
    UNCLEAR (`rule_llm_conflict`) → tas pats klausimas dar kartą. Vien modelio taip / ne → UNCLEAR
    (validatoriaus `llm_irreversible`).
  - **„ne“ žodžiu:** `ident_no_words` (ne, nea, nee) žodynas; „nes“, „nesgi“ nebėra neigimas.
    Taip reikalauja ir „taip“ žodžio, ir `address_yes` žymens („Nebegyvenu ten“ – ne taip).
  - **Kodo pasiūlymas:** „ne“ → `ask_service_address`, `identify.code_declined=True`;
    pakartotinis pasiūlymas – `code_offer_2`. Neaiškus atsakymas į pasiūlymą (layer) perklausia
    kodo pasiūlymą (`identify.code_offer`), legacy – kaip anksčiau (`identify.offer`).
  - **`more_info`:** prieš `nothing_found` (abiem keliais), ne daugiau `ident_more_info_max: 2`;
    pabaigos frazė `{found}` – `found_neither` / `found_no_address` / `found_code_declined`.
  - **Vardas prieš fazę** (layer): ėjimas be fazės skaitomas tik taisyklėmis (be modelio),
    vardas – į notes.
  - **Kalbos funkcijos** perkeltos į `understanding/rules/identify.py`; `rules/identification.py`
    jas re-eksportuoja legacy keliui (be dublikatų).
- Testų pakeitimai (abiem režimais žali, išskyrus pažymėtus):
  - `test_llm_signals.py` ir 3 `test_phase_owned.py` skaitytuvo testai – tik legacy (stub'ina
    `understand_identity`); layer – `tests/understanding_layer/test_ident_matrix.py`,
    `test_ident_symmetry.py`.
  - E5a strict xfail („plikas 5 po `apartment_again`“, paprašytas paraidžiavimas) – xfail tik legacy.
  - `test_question_to_the_code_offer_offers_it_again`: priimama `identify.offer` (legacy) arba
    `identify.code_offer` (layer).
  - `test_phase_address_again.py`, `test_phase_code_city.py`, `test_phase_code_house_loop.py`:
    nauja pabaiga – `more_info`, tada pabaiga; „ne“ kodo pasiūlymui → „kokiu adresu?“.
  - Golden set `cases_reading.json` +58 identifikacijos atvejai (I01–I85).
  - Nauji: `tests/understanding_layer/test_ident_matrix.py` (7 klausimai × 8 rūšys × taisyklės /
    modelis + sekantis ėjimas, 112), `test_ident_symmetry.py` (1442, D-23 simetrija, „nes“ /
    „nesgi“ / „nebe-“, startup patikra), `ident_states.py` (būsenos ir `ident_reading`).
  - Taisyklių skaitytuvas su tais pačiais žodžiais: layer ir legacy elgiasi vienodai visuose 56
    matricos langeliuose, išskyrus numatytą kodo pasiūlymo perklausimą.
- `/code-review high` radiniai (Andrius patvirtino visus, 2026-12-08):
  - **Pakartotas adresas** (abu keliai, mechanika `identify_mech.confirm_by_repeat`): skambintojo
    žodžiais pakartotas perklaustas adresas (visas, arba dalis su „taip“) – patvirtinimas;
    dalis be „taip“ – tikslinama trūkstama dalis (`confirm_missing`); kita dalis (su „ne“ ar
    „taip“) – tikrinama ir perklausiama; „ne“ + tas pats adresas – perklausiama. Pasiūlymams
    (telefono, kodo) – tas pats.
  - **Vien modelio adresas** patvirtinimo klausimui nieko nepatvirtina ir pasiūlymo neatmeta;
    kita jo dalis tampa „girdėta“ (žemesnės nepatvirtintos dalys išvalomos), registras tikrina,
    adresas perklausiamas.
  - Vartų ėjimas: vardo skaitymas be modelio pažymimas panaudotu – fazė skaito ėjimą pati.
  - „Taip“ žymenys tikrinami kaip žodžiai („jo“ ≠ „jos“).
  - Atsisveikinimas vardo perklausimui – vardas patvirtintas (kaip legacy).
  - Paliekama: modelio klausimas ilgame atsakyme nusveria skambintojo „taip“ (vienas
    papildomas perklausimas).
- Rastos, bet nekeistos spragos (abiem keliais vienodos, žodynas): „mhm nu“ adreso patvirtinimui
  skaitomas kaip „taip“ ir adresas patvirtinamas; „Lemputės dega“ vardo perklausimui skaitomas
  kaip vardas. `read_name_confirm` atsisveikinimą dabar skaito kaip `farewell` (ne „taip“).
- Layer režime 8 testai krenta ir `develop`'e (T20 legacy-only testai: `test_llm_contacts.py` 4,
  `test_contact_dialogue.py` 2, `test_graph.py` 1, `test_engine_read.py` 1) – ne šios užduoties.
- Teksto vietos (`scripts/understanding_inventory.py`): `decide/` 241 → 222 (87 legacy failuose);
  `identify_phase.py`, `identify_mech.py`, `name_confirm.py` – 0; `head.py` 28 → 17;
  `identification.py` 26 → 7. Lieka (ne fazės skaitymas): problemos vartai prieš fazę (3, N2),
  `_looks_like_address` head'o adreso keitimui (2, N2), paraidžiuoto prefikso lyginimas su
  registro pavadinimais (2, mechanika).

- Eval (Andrius, pagrindinis checkout, kodas `d375fd8`, 2026-12-08):
  - Pokalbių eval `--runs 3`: legacy 156/162; layer 157/162 ir 156/162 (du paleidimai).
    Nepraeina abiem keliais G1 (0/3, layer 0/6) ir S4b (legacy 0/3, layer 3/6).
  - **G1** krenta ir `develop` `f6f5b87` (atkartota be LLM): T19 (`8ccf1ac`) pasiūlymą perkėlė į
    `identify.offer` pirmame ėjime, legacy „Nuo ryto **ne**veikia“ skaito kaip „ne“ (`ne\w*`).
    Layer šito „ne“ nebeskaito, bet pasiūlymas klausiamas 2 kartus, o scenarijaus „Taip“ ateina
    4 ėjime (scenarijus parašytas senai eigai). Ne T21 regresija; atskiras darbas.
  - **S4b** (`declined` vietoj `ticket`) krenta ir 675d116; layer'yje dažniau praeina (T20 bilietas).
  - Ėjimo trukmė (trasos, `user_turn` → `agent_reply`): p95 visi – legacy 3463 ms, layer 2187 /
    2348 ms; identifikacijos ėjimai – 1707 / 1581 / 1883 ms (modelio delsos svyravimas).
    LLM kvietimai: legacy 1783, layer 1759 / 1760. Gyvi skambučiai – nedaryti (Andrius).
  - Golden `--reading`: tie patys 97 atvejai – legacy 60, layer 88 (identifikacija 37 → 49);
    klaidingai pasakyti no / refusal / farewell: legacy 5, layer 1 (R50, legacy tas pats).
  - **Žinoma spraga (Andrius: palikti):** I13 „Nebegyvenu ten“ adreso patvirtinimui – taisyklės
    „nebe-“ veiksmažodžio neskaito kaip „ne“ (kaip ir „nes“), vien modelio „ne“ pagal simetriją →
    UNCLEAR → adresas perklausiamas (vienas papildomas ėjimas, niekas nepatvirtinama). Legacy
    jį skaitė kaip „ne“. `known_gap` golden faile nededamas: taisyklės čia nieko nesprendžia, tad
    strict xfail `test_golden_rules.py` praeitų.

## Rezultatas
- Identifikacijos klausimai ir vardo perklausimas skaitomi per supratimo sluoksnį (`UNDERSTANDING=layer`);
  legacy – `identify_phase_legacy.py`, bendra mechanika – `identify_mech.py`.
- D-23 simetrija, 1442 pataisos („nes“, kodo pasiūlymas, `more_info`, teisinga pabaigos frazė),
  pakartoto adreso taisyklė abiem keliais.
- Eval: layer ne blogesnis (157 ir 156 / 162 prieš 156), golden 88 prieš 60 tuose pačiuose 97
  atvejuose, LLM kvietimų mažiau. Gyvi skambučiai nedaryti (Andrius).
- Liko (naujoms užduotims): G1 (pasiūlymo klausimų limitas / scenarijus, legacy `ne\w*`),
  I13 „nebe-“ kaip „ne“, T20 klausimai tik su taisyklėmis (`ticket_cancel_confirm`,
  `post_registration_phone`), `is_real_question` „Ar …?“, 8 T20 legacy-only testai layer režime,
  S4b.
- Pamokos – `docs/lessons.md` (2026-12-08, T21).
