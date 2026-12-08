# T21 — Identifikacija per supratimo sluoksnį

**Būsena:** vykdoma · **Šaka:** `feat/understanding-identification` · **ROADMAP:** Stage 2 (E5a, E7)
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
- [ ] pilnas suite + ruff žali; startup handlerių patikra praeina
- [ ] teksto vietų `identify_phase` / `identification` → 0; kas lieka (mechanika) – išvardinta
- [ ] identifikacijos golden set su tikru LLM (Andrius, iš pagrindinio checkout'o)
- [ ] eval `I*`/`S*` `legacy` vs `layer` `--runs 3`: layer ne blogesnis; latencijos ataskaita
      (`latency_report.py`); uždaro ir T19 laukiantį eval
- [ ] gyvi balso skambučiai ID-1, 2, 6, 7 + 1442 scenarijus
- [ ] D-23 asimetrija išspręsta (simetrija) ir aprašyta
- [ ] docs, `/code-review high`, compare URL + EN aprašymas, būsena `peržiūra`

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

## Rezultatas
—
