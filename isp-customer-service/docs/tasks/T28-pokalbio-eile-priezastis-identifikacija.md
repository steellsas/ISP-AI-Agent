# T28 – Pokalbio eilė: aiški priežastis, tada identifikacija su vardu

**Būsena:** retro · **Šaka:** `claude/call-order-intake-identify-46be30` · **ROADMAP:** Stage 2 (E7)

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
- Įgyvendinant (sesija):
  - **Katalogas be naujos struktūros:** `intents.yaml` gavo du laukus solve tipams –
    `said_back_key` (D-26 frazė) ir `service_default` (tipas, kai įvardyta tik paslauga);
    pasirinkimo variantai – solve tipų `service`, žodžiai `phrases.yaml` `problem.service.*`.
    Telefonija ateityje = intents įrašas + trigeriai + frazės.
  - **Žodynas:** iš `problem_triggers_internet_down` išimtas `"neveikia"`, pridėtas `"inter net"`
    (ASR „inter netas“ – anksčiau jį gaudė plikas „neveikia“); nauji `problem_fault_verbs`,
    `service_choice_both`.
  - **`problem_service` – tik taisyklės** (`use_llm=False`): ir perceive etiketė neskaitoma, nes ji
    yra būtent tas spėjimas, kurį S2 atmeta. ASR iškraipytas „internetas“ → perklausimas → S1.
  - „Ne internetas, o televizija“ (dvi paslaugos ir „ne“) → UNCLEAR, perklausiama (ne spėjama).
  - Riba skaičiuoja kiekvieną klausimą (ir po klausimo / atsisveikinimo); į `problem_gate_max_turns`
    paslaugos atsakymai neįeina.
  - **S1 frazė:** „Gerai — žiūrėsime visą jūsų liniją.“ (kad nesikartotų „patikrinsiu… patikrinčiau“).
  - **Pakartojimas (D-26):** `problem_gate.say_back` dedamas prieš pirmo identify žingsnio žodžius
    (`identify_mech._ask`), vieną kartą; patvirtintas T25 spėjimas jo nebekartoja; „corrected“
    (`intake._apply_problem`) – pakartojama iš naujo.
  - **#114:** savininko klausimas prieš rezultatą laukia tik kliento klausimo, ne daugiau
    `holder_clarify_defer_max: 1`; po žinios (rezultatas jau pasakytas) laukia ir prieštaravimo, kaip
    anksčiau, bet dabar irgi su riba (anksčiau – be ribos). Rezultatas nepaleidžiamas, kol atviri
    `name_confirm_open` / `holder_clarify_open` (`identification.result_waits`).
  - **„Tuoj patikrinsiu ryšį“** išimta visur (frazė `checking_note` ištrinta); `address_offer` –
    „Ar skambinate dėl {address}?“. T25 griežtas xfail `test_a_request_is_not_promised_a_line_check`
    dabar praeina – žymė nuimta.
  - **#113:** modelio `name` dalis priimama tik su vardo žymeniu (`check_part`, `has_name_marker`:
    `caller_intro_markers` + `caller_own_name_markers`, žymuo – žodžio pradžia); plikas „aš X“ nepridėtas.
  - **#115:** fazės įėjimo ėjime modelio vietovė / gatvė tikrinama registre (`_in_registry`); nerasta –
    `note_dropped`, užrašu netampa. Taisyklių dalys nekeičiamos.
  - **#120:** `utils.normalize_phone` (shared) – CRM `lookup_customer_by_phone` ir `new_call`.
  - **Pakeisti esami testai:** T25 spėjimo testų pradžia „Kažkas namuose nebeveikia gerai“ →
    „Kažkas namuose ne taip“ (S2 dabar klausia paslaugos; spėjimo kelias tikrinamas sakiniu be
    gedimo veiksmažodžio); `test_classification` griežti xfail („neveikia elektra“, „telefonas
    neveikia“) → `PURPOSES` su `None`; du laukiami pakartojimai priekyje (`test_phase_owned`,
    `test_phase_code_house_loop`); registras – `problem_service`.
  - **Golden:** +17 (PS01–PS15 `problem_service`, PG11–PG12 `problem`), JSON validus.
- **`/code-review high` (Andrius pritarė taisyti 4 svarbius, atskiri commit'ai):**
  1. Kol rezultatas laukia (`result_pending`), skolos skaičiai neina į LLM kortelę (`_debt_facts`) –
     modelis negali jų pasakyti anksčiau už savininko klausimą.
  2. `holder_clarify_defer_max` taikomas tik prieš rezultatą; po rezultato ginčas („Bet aš sumokėjau“)
     laukia kaip anksčiau, be ribos.
  3. `problem_service`: „tik X“ – X; paslauga su „ne“ / „veikia“ (`service_choice_negations`) – neaišku,
     klausiama dar kartą, nebent savas tipas („Internetas lėtai veikia“). Golden +4 (PS16–PS19).
  4. `_in_registry`: gatvė tikrinama su išgirstu miestu; atmetama tik `not_found` (daugiaprasmė ar kito
     miesto gatvė lieka fazei).
  5. Smulkūs (Andrius: „Taip, visus“): `problem_service` šaka, gavusi `_READ_AGAIN`, skaito žodžius
     kaip problemą; pakartojimas „Supratau — …“ eina pirmas, tada paaiškinimas ir klausimas (ir
     `keep_wording` klausimo kelyje jo nebepameta).

## Rezultatas
- Commit'ai: `077997d` (būsena, apimtis), `d9554d8` (#120), `08de721` (įgyvendinimas); peržiūros
  taisymai `a6ba985`, `cdf723e`, `d5fccb5`, `f97c018`, `70f2fc1`, `9912e5f`; užrašai `0f486bc`,
  `5e0d036`, šis docs commit.
- Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...claude/call-order-intake-identify-46be30
- Suite: `layer` 4174 passed, `legacy` 4185 passed. Ruff švarus, `dispatch.check() == []`.
- **Eval (šaka `5e0d036`, `--runs 3`):** 161/162 (T26 `c6ff008`: 162/162). Rizikos sąrašo scenarijai
  I1, I6, D2b, G1, S8, I7, I8 – 3/3. Nestabilus vienas: `S9c_live_phone_wifi_call` 2/3 – 1 paleidime
  `reply_none` („nesupratau, ką sakėte“): modelio žodžiai Case Wi-Fi žingsnyje `case.verify`, po
  identifikacijos; T28 Case / Wi-Fi kodo neliečia. Laikoma modelio svyravimu, kol nepalyginta su
  `develop` (S9c ×5 abiem – Andriaus sprendimas). LLM kvietimų skaičius neužfiksuotas.
- **Golden (`perception/run.py --reading`):** layer 227/243 (T26 205/222). Visi 21 nauji (PS01–PS19,
  PG11–PG12) praeina; naujų klaidų nėra; R27 dabar praeina. Likę 16 – tie patys kaip T26.
- PR #199 sujungtas į `develop` (`95ffaf6`). Retro: 2 pamokos `docs/lessons.md`, taisyklė
  „What the engine holds back stays off the LLM card“ → ISP CLAUDE.md.
- „Atlikta, kai“: eval be bazės ir p95 A/B (tik šaka, 161/162); gyvas T27 skambučių pakartojimas –
  Andriaus; S9c nestabilumas nepalygintas su `develop`.
- Liko: #112 (problema keičiasi viduryje), #116/#117 (T29), balsas (#119).
