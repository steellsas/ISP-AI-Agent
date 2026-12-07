# T18 — Abonento kodas balsu ir namo klausimo ratas (U1)

**Būsena:** peržiūra · **Šaka:** `fix/identify-code-and-house-loop` · **ROADMAP:** Stage 2, „One identification path“

## Tikslas
Su `PHASE_OWNED=identify` balsu padiktuotas abonento kodas atpažįstamas, o neradus namo agentas nesisuka ratu: pasako, kad tokio namo nėra, ir pereina prie viso adreso → kodo → sąžiningos pabaigos.

## Kodėl
Pirmas iš keturių žingsnių iki vieno identifikacijos kelio (U1 kodas ir namo ratas → U2 patvirtinimai → U3 likusios 3 senojo kelio vietos → U4 senojo kelio trynimas). Gyvi skambučiai 2026-12-07 (`docs/testing/GYVI_SKAMBUCIAI_IDENTIFIKACIJA.md`): ID-7 (`20261207-102739-365644-0004`) visiškai nepavyko, ID-6 (`20261207-102359-760309-0003`) sukosi ratu. Kol fazė turi tokių skylių, senojo kelio trinti negalima.

## Radiniai (iš trace'ų, `logs/sessions/<id>.txt` ir `.jsonl` pagrindiniame checkout'e)
1. **R1 – kodas.** ASR užrašo „A, B, 1, 0, 1, 0, 3.“; `_extract_account_code` (`decide/rules/identification.py:258`) išima tik tarpus ir brūkšnelius, todėl „a,b,1,0…“ neatpažįstamas, o NLU iš „1, 0“ paima `house=10`. Toliau „Aš diktuoju abonento kodą“, „Tai abonento kodą gali diktuoti?“ – fazė laukia namo (`house_again`), kodo klausimas negrįžta.
2. **R2 – namo ratas.** Tas pats „40“ klausiamas 4–5 kartus („po vieną skaitmenį“), agentas nepasako, kad tokio namo nėra. „40 40“/„4040“ → namas 4040; „A 0.“ → namas 0; „Ne, nebesakysiu, 3 kartą jau sakiau“ → namas 3 (skundas/atsisakymas kaip reikšmė). ID-7 baigėsi `identify.give_up.no_progress`, ne `nothing_found`; ID-6 kodo klausimas atėjo tik po 5 namo klausimų.
3. **R2b – problema pakeista.** „…jei ne sąskaitos, paieškosiu“ (ieško sąskaitos kodui) pakeitė `problem=internet_down` → `billing`.

## Apimtis
- Daroma:
  1. Kodo atpažinimas su skyrybos ženklais ir raidėmis atskirai („A, B, 1, 0, 1, 0, 3“, „A. B. 10103“, „ą bė …“) – ir kai laukiama kodo, ir pasakytas be klausimo. Kodo skaičiai niekada netampa namo ar buto numeriu. Abi kryptys pagal CLAUDE.md „A vocabulary or matching change is checked both ways“: kas pagaunama dabar ir po pakeitimo; adresas su skaičiais („Tilžės 60, butas 3“) netampa kodu.
  2. Kodas paminėtas, kai fazė laukia kitos dalies („diktuoju kodą“, „galiu pasakyti kodą“) → kodo klausimas (`ask_code`), ne vėl namas.
  3. Namo ratas: tas pats nerastas numeris antrą kartą → pasakyti, kad tokio namo gatvėje nėra (fazės frazė YAML'e; planuojant apsvarstyti, ar išvardyti esamus namus kaip senuose laiptuose, ir pasiūlyti Andriui) → `address_again` → `ask_code`. `house_again` ne daugiau kaip N kartų (riba `knowledge/limits.yaml`).
  4. Skundas ar atsisakymas su skaičiumi („3 kartą sakiau“, „nebesakysiu“) netampa reikšme; pakartoti skaitmenys („40 40“) – vienas skaičius, ne sujungti.
  5. Pabaiga, kai adreso kelias išsemtas, – `nothing_found` (sąžininga), ne `no_progress`.
  6. „Sąskaita“ per identifikaciją (ieškant kodo) nekeičia jau užfiksuotos problemos – pirma rasti, kur tai įvyksta (intake ar perceive), ir pasiūlyti Andriui; jei tai ne fazės kodas – tik užrašyti.
  7. Kiekvienam pakeistam klausimui – atsakymų rūšių sąrašas ir testai per `stage.plan` + kitas ėjimas (CLAUDE.md „A new engine question lists its answers“). ID-6 ir ID-7 eigos – testai iš tikrų ASR tekstų.
  8. Docs: šie radiniai užduoties faile; `docs/ROADMAP.md` Stage 2 – eilutė „One identification path: U1–U4“ (U1 = T18; U2 patvirtinimai; U3 likusios 3 senojo kelio vietos + vėliava pagal nutylėjimą; U4 senojo kelio trynimas); atidėti radiniai (R5 vardo žingsnis, balso teksto dubliavimas ir 5,5 s delsa, „galo“→„galiu“, „šiandien ar vėliau“ diagnostikoje, S4b) – ten pat kaip vėlesni darbai.
- Nedaroma: U2 (adreso patvirtinimas, pasitaisymai), senojo kelio keitimas ar trynimas, vardo žingsnis, balso transportas, LLM prompt'ai (tik pasiūlius ir Andriui pritarus → `docs/review/PROMPTAI.md`).

## Atlikta, kai
- [x] testai: kodas su skyrybos ženklais (abi kryptys), kodas vietoj namo, namo ratas, skundas su skaičiumi, `nothing_found` pabaiga – ir ėjimas po kiekvieno
- [x] testai žali (`uv run pytest`), ruff švarus
- [ ] eval su vėliava: `I*` `--runs 3` ne blogiau (leidžia Andrius iš pagrindinio checkout'o po sujungimo)
- [ ] gyvai: ID-6 ir ID-7 pakartoti (Andrius)
- [x] `docs/ARCHITECTURE.md` §4.2 ir STATUS.md atnaujinti

## Sprendimai eigoje
- **Esami namai nevardijami** (Andrius, planuojant): neradus namo sakoma tik „tokio namo nėra“. Fazės kortelės taisyklė – neištarti to, ko klientas nesakė; registro namai yra sutarčių adresai.
- **R2b – maža apsauga intake'e** (Andrius, planuojant): vieta `decide/rules/intake.py` `_apply_problem` (kol klientas nerastas, nauja problema pakeičia esamą). Kol fazė laukia kodo atsakymo, problemos skaitymas jos nekeičia (trace `problem kept`).
- **Kodo pasiūlymas – atskiras žingsnis `code_go`**: kai klientas pats siūlo diktuoti kodą, jis neišeikvoja `ident_code_asks_max` (ši riba skirta fazės pačios inicijuotiems kodo klausimams).
- **Tas pats nerastas namas antrą kartą** → `house_none` įžanga + kitas kelias. Todėl esami `test_phase_address_again.py` testai, kur „99“ kartojamas tris kartus, keičiasi: `address_again` ateina antru kartu (sutarta elgsena).
- **`ident_house_again_asks_max: 2`** (kaip plane). Su 3 anksčiau suveiktų „kodas po 3 tuščių ėjimų“ (`ident_code_after_stale`), ir riba niekada nepasiekiama.
- **Įžanga „namo nėra“ – kiekvienam perėjimui nuo namo klausimo**, kai namas vis dar nerastas (ne tik tam pačiam numeriui): ir „40 → 38 → 36“ atveju (`ident_retry_after_stale`), ir kai kodo klausimas ateina po tuščių ėjimų. Agentas visada pasako, ko nerado.
- **Kodas skaitomas pirma iš teksto, kaip parašytas, tada su skaičių žodžiais** (`normalize_numbers`). Kitaip „Kodas dešimt šimtas keturi, 10104“ (senojo kelio testas) skyla į dvi grupes. Žinoma riba: „A B dešimt šimtas trys“ normalizatorius paverčia „113“. Tai neatpažįstama ir šioje užduotyje nekeičiama.
- **NLU pakeitimai galioja ir senajam keliui** (bendra `extract_address`): skaičius prieš `kart*` ir namas „0“ neimami. Abiejų krypčių testai – `test_phase_code_house_loop.py`, visas rinkinys žalias.
- Raidžių žodynas `account_code_letter_a/_b` (`a, ą, aa` / `b, bė, be, bi`): „be“ skaitomas kaip B tik po A ir prieš skaitmenis.
- **Peržiūra (`/code-review high`), Andrius pritarė taisyti 1–4 ir 6:** (1) `code_go` tik per adreso dalies klausimą, ne per taip/ne klausimą (patvirtinimas, pasiūlymas); (2) nerasti namai ir `house_again` skaičius – atskirai kiekvienai gatvei; (3) pliki kodo skaitmenys jungiami tik per tarpą arba po vieną („25-45“, „25, 45“ – namas ir butas); (4) kiti kodo skaitmenų skaitymai (`address_readings`) išvalomi; (6) skaičiavimo žodžiai – tik visos formos (`kartą`, `kartus`, `kartų`…), „kartu“ nebe. 5 ir 7 – skiltyje „Liko“.

## Liko
- **Peržiūros 5:** tikras namas, kurio skaičius yra kodo dalis („Žemaitės 10, kodas AB 10103“), atmetamas kartu su kodo skaitmenimis (`_forget_code_digits` lygina pagal poeilutę). Svarbu tik tada, kai kodas nerastas.
- **Peržiūros 7 (U2/U3):** kol fazė laukia kodo, ignoruojamas bet koks problemos pakeitimas, taip pat ir tikra nauja problema („ne internetas, televizija neveikia“). Tai priklauso U2/U3 (problemos pataisymai per identifikaciją).
- „A B dešimt šimtas trys“ normalizatorius paverčia „113“ – toks kodas neatpažįstamas.

## Rezultatas
- Commit'ai: `0275c90` (užduotis), `3ddf176` (įgyvendinimas), `ed083ed` (peržiūros 1–4), `4f13f1e` (peržiūros 6).
- Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...fix/identify-code-and-house-loop
- Testai 2980 žali, ruff švarus. Liko: peržiūros 5 ir 7 (skiltis „Liko“), eval `I*` `--runs 3` su vėliava ir gyvi ID-6/ID-7 po sujungimo (Andrius).
