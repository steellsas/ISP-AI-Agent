# T28 – Pokalbio eilė: aiški priežastis, tada identifikacija su vardu

**Būsena:** vykdoma · **Šaka:** `claude/call-order-intake-identify-46be30` · **ROADMAP:** Stage 2 (E7)

## Tikslas
Skambutis eina eile: **pirminė priežastis** (internetas / TV / kita) aiški ir pakartota klientui →
**identifikacija iki galo** (adresas → vardas → savininkas, jei vardas nesutampa) → tik tada linijos
rezultatas ir diagnozė.

## Kodėl
T27 gyvi skambučiai (2026-12-10, radiniai `docs/demo/DERINIMO_RADINIAI.md` T27 šakoje
`claude/live-round-t21-t26-089d43`):
- **#111:** „Neveikia tas jūsų daiktas“ iškart tampa `internet_down` (plikas „neveikia“ yra
  `problem_triggers_internet_down`, `locales/lt/vocabulary.yaml`) – T25 vartai nepaleidžiami
  (`20261210-132746…0006`, `…133426…0008`).
- **#114:** vardas ir savininko klausimas yra `head` taisyklės po commit'o; rezultatas paleidžiamas, kai
  tik nusistovi vardas, savininko klausimas eina po rezultato ir praryja atsakymą (`…115639…0003`).
  Frazė „Tuoj patikrinsiu ryšį… O su kuo kalbu?“ prieš vardą sako, kad analizė jau prasidėjo.
- **#113:** atsakymas į namo klausimą „D. Devinis“ paimtas kaip savanoriškas vardas
  (`caller_intro volunteered`, T26 `caller_name` skaito ankstesnius sakinius) – pirmas vardo klausimas
  skamba kaip perklausimas „Atsiprašau, vardo gerai neišgirdau“ (`…0003`).
- **#115:** modelio perskaitytas „Lėviki“ (registre nėra) tapo užrašu ir nustūmė žinomo numerio adreso
  pasiūlymą (`…131248…0004`).

Andriaus sprendimas (T27, 2026-12-10): vardas yra identifikacijos dalis; pirma aiški priežastis, tada
identifikacija, tada veiksmai. Tai atitinka D-23 (intake klausia, kol priežastis aiški) ir D-26
(problema pakartojama). Tikslinamas D-23 identifikacijos tikslas: adresas + vardas (+ savininkas).

## Apimtis
**Daroma:**
1. **Intake trigeriai.** Plikas „neveikia“ / „nebeveikia“ nėra L1 trigeris; internetas – tik su objektu
   (internet, ryšys, wifi…). Neaiškus daiktas („dėžutė“, „tas daiktas“) → klausimas su pasirinkimu
   „Kas neveikia — internetas ar televizija?“ (`problem` Expectation). Kol priežastis neaiški,
   identifikacija nepradedama; pasakytas adresas įsimenamas kaip užrašas (D-25).
2. **D-26 pakartojimas.** Aiški problema pasakoma atgal („Supratau — neveikia internetas.“);
   nepaneigta = priimta, paneigta → T25 kelias.
3. **Identifikacijos tikslas = adresas + vardas (+ savininkas).** Vardo klausimas ir savininko
   patikslinimas – identifikacijos fazės dalis; rezultatas (`result_pending`) paleidžiamas tik juos
   uždarius. „Tuoj patikrinsiu ryšį“ – tik po vardo. Patikra fone gali vykti anksčiau, bet nesakoma.
4. **#113.** Savanoriškas vardas – tik iš sakinio su vardo žymeniu („mano vardas“, „čia …“, „aš …“),
   ne iš atsakymo į adreso klausimą.
5. **#115.** Adreso dalis, kurią perskaitė tik modelis ir kurios nėra registre, netampa užrašu ir
   neveda klausimo; žinomam numeriui pirmas eina telefono adreso pasiūlymas.
6. **Paslaugos – iš katalogo (telefonijai ateityje).** Telefonijos paslaugos dabar nėra ir atskirai ji
   neapdorojama. Pasirinkimo klausimo variantai ir trigeriai imami iš paslaugų / ketinimų katalogo
   (YAML: `intents.yaml`, `vocabulary.yaml`, `phrases.yaml`), kad nauja paslauga (pvz. telefonija)
   būtų pridedama failais, be kodo. „Telefone neveikia internetas“ lieka internetas.
7. D-23 patikslinimas `DECISIONS.md`; `ARCHITECTURE.md` (identify fazė, problemos vartai), STATUS.

**Nedaroma:** problemos keitimas pokalbio viduryje (#112), žmogaus prašymas ir pažadai (#116),
uždarymo riba (#117) – T29; Case žingsniai (N3); balsas (#119, #120); legacy kelias
(`UNDERSTANDING=legacy`) nekeičiamas.

## Naujas klausimas – atsakymų sąrašas (CLAUDE.md)
„Kas neveikia — internetas ar televizija?“: internetas, TV, abu, kita (sąskaita, paslauga, kurios
neteikiame), „nežinau“, klausimas, atsisakymas, atsisveikinimas, padėtas ragelis, adresas vietoj
atsakymo, mišrus ėjimas („Televizorius, Aušros 8“) – kiekvienas su sekančiu ėjimu, per `stage.plan`;
klausėjas, uždarytojas, riba `limits.yaml`.

## Atlikta, kai
- [ ] #111, #113, #114, #115 – testai per `stage.plan` (žinomas ir nežinomas numeris)
- [ ] naujo klausimo atsakymų sąrašas ištestuotas su sekančiu ėjimu
- [ ] testai žali (`uv run pytest`), ruff švarus, `dispatch.check() == []`
- [ ] golden eilutės naujam klausimui (`cases_reading.json` gale, JSON validus)
- [ ] eval: Andrius leidžia iš pagrindinio checkout'o (`git switch --detach <šaka>`, grįžti
      `git switch --detach <buvęs commit>`); bazė ir šaka iš eilės toje pačioje sesijoje, kiekvienam
      savas `--json`, p95 A/B; pass ≥ bazės. Scenarijai, kurių lūkesčiai keičiasi dėl eilės,
      išvardijami ir aptariami su Andriumi prieš keičiant
- [ ] D-23 patikslinimas, ARCHITECTURE.md ir STATUS.md atnaujinti tame pačiame PR
- [ ] gyvas pakartojimas: T27 skambučių `…0003`, `…0006`, `…0008` scenarijai (Andrius)

## Sprendimai eigoje
- 2026-12-10 · Andrius (planuojant): telefonija – „tik numatykit, jei ateityje įtrauktume tokią
  paslaugą“ (6 punktas).
- 2026-12-10 · Andrius patvirtino patarėjo planą po T27 – apimties pataisos:
  - **6 punktas sumažintas:** pasirinkimo klausimo variantai ir trigeriai – YAML (`intents.yaml`,
    `vocabulary.yaml`, `phrases.yaml`), kad nauja paslauga būtų pridedama failais; naujos paslaugų
    katalogo struktūros nekurti (telefonijos paslaugos nėra).
  - **Pridėtas #120:** numerio su tarpais normalizavimas („+ 37060020110“ → `+37060020110`)
    `find_customer` paieškoje ir ten, kur numeris patenka į tiketą; testas.
- 2026-12-10 · Andrius patvirtino įgyvendinimo planą ir keturis sprendimus:
  - **S1:** pasirinkimo klausimo riba (`problem_service_asks_max`) išnaudota → `internet_down`,
    „Patikrinsiu jūsų liniją“, identifikacija (linijos patikra apima ir TV).
  - **S2:** gedimo veiksmažodis be paslaugos objekto („dėžutė neveikia“) → modelio etiketė
    nepriimama, klausiama „Kas neveikia — internetas ar televizija?“ (ne T25 spėjimas).
  - **S3:** „abu“ → pirminė `internet_down`, TV – antrinė problema.
  - **S4:** `reply.py` rezultato paleidimo sekcija keičiama (ne wrap / uždarymas); T29 sesijai pranešta.

## Rezultatas
(commit'ai, compare URL, kas liko)
