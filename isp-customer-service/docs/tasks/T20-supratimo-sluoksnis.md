# T20 — Supratimo sluoksnis: pagrindas ir bilieto kontaktai

**Būsena:** retro · **Šaka:** `feat/understanding-layer-core` · **ROADMAP:** Stage 2 (E5, E6)
**Priklauso nuo:** — (identifikacijos neliečia; T19 gali eiti lygiagrečiai)
**Plano šaltinis:** `docs/review/PLANAS_supratimo_sluoksnis.md` (A dalis; priedo T20 tekstas, padalintas: identifikacija → T21)

## Tikslas
Kalbos supratimas iškeliamas iš variklio į `agent/understanding/`. Variklis gauna tipizuotą `Reading` (rūšis, reikšmė, citata, šaltinis, pasitikėjimas) ir sprendžia per handlerius. Mechanizmas išbandomas su **bilieto kontaktais**.

## Kodėl
- `decide/` skaito žalią tekstą šimtuose vietų (`.lower()`, `vocab()`, `re.search`); iš to kyla dažniausia `lessons.md` klaidų klasė (praleista atsakymo rūšis, žodžių atitikimas: T01, T04, T07, T09, T11, T12, T16). Agentas per daug priklauso nuo kode surašytų frazių.
- Tekstą skaito keli atskiri LLM kvietimai (`understand`, `understand_ticket`, `understand_identity`, `classify_problem_llm`, `identify_phase._llm_reading`). Vienas skaitytuvas per ėjimą = mažiau kvietimų, mažesnė latencija, natūralesnis supratimas.
- Taisyklė „A new engine question lists its answers“ tampa kodu.
- Bilieto kontaktai – mažas, gerai ištestuotas (`tests/ticket/`), daug kartų degęs dialogas (T01, T04, T11): geriausia vieta patikrinti mechanizmą prieš identifikaciją (T21) ir kitus klausimus (N2, N3).

## Apimtis
**Daroma:**
1. **D-29** `DECISIONS.md`: supratimo sluoksnis; `decide/` tikslas – neskaityti teksto (išimtis: citatą perkelti į notes be atitikimo); santykis su D-23 (LLM grąžina signalą su citata, variklis tikrina). `CLAUDE.md` design rules: viena eilutė.
2. **Kontraktai** `agent/understanding/contracts.py`: `AnswerKind` (yes, no, value, question, refusal, farewell, other_answer, unclear), `Expectation` (question_id, expects, value_type, choices, anchor), `Reading` (kind, value, quote, source rule|llm, confidence, side_facts).
3. **Skaitytuvas** `understand(expectation, text) → Reading`, bendras (ne tik bilietui), kad T21 ir N2 tik registruotų naujus klausimus: ① normalizacija (`lt_text`, skaičiai); ② greitos taisyklės uždariems trumpiems atsakymams; ③ **vienas LLM kvietimas** su JSON schema iš `Expectation` (`services/llm/client.py`, `response_format` json_schema, jei Scaleway palaiko su gemma; kitaip json_object + validacija – užrašyti „Sprendimai eigoje“); ④ validatorius: citata yra tekste ir palaiko reikšmę (skaitmenys, choices); `source=llm` NO/REFUSAL/FAREWELL prie negrįžtamo veiksmo → tik patikslinimo klausimas. Naujas promptas `prompts/sensors/reader.md` – per `docs/review/PROMPTAI.md`, su Andriaus sutikimu.
4. **Dispatcher** `Question(id, expectation, handlers)` + `dispatch(...)` variklio pusėje be teksto. Startup patikra: trūksta handlerio bet kuriai `AnswerKind` → servisas nepasileidžia.
5. **Perkėlimas – tik bilieto kontaktai:** `ticket_phone`, `ticket_hours`, `phone_readback`, `post_registration_phone` (`decide/rules/ticket.py`, `closing.py` read-back); uždaro ROADMAP E6 (1), (2), (4); E6 (3): eval `ticket_phone` tikrina bilieto eilutę DB.
6. **Vėliava** `UNDERSTANDING=legacy|layer` (env > config puslapis > legacy, kaip `PHASE_OWNED`; T15 pamokos dėl `os.environ` ir normalizuotų reikšmių), įrašoma į `versions.flags` ir eval istoriją; eval `--understanding legacy|layer`.
7. **Matas:** `scripts/understanding_inventory.py` skaičiuoja teksto vietas `decide/` pagal failą (prieš / po). Auksinis rinkinys `eval/perception/`: ~60 peržiūrėtų atvejų (bilietas + bendros rūšys: taip / ne / klausimas / atsisveikinimas / atsakymas į kitą klausimą), plečiamas T21. Ataskaita pagal `AnswerKind`, legacy prieš layer.
8. **Trace:** `understanding_reading` kiekvienam ėjimui, matomas dashboard'e.
9. **Docs** tame pačiame PR: ARCHITECTURE §6, §8, §12 (latencija), §14; STATUS; ROADMAP: T21 (identifikacija per sluoksnį) įrašyta.

**Nedaroma:** identifikacija (T21); head / closing (išskyrus read-back) / dialog / reply / Case žingsniai (N2, N3); lemos ir CI siena (N4); vietinis modelis (produkcija); `speak` keitimas; grafo struktūra.

## Atlikta, kai
- [x] D-29 įrašytas, suderintas su Andriumi; reader promptas suderintas ir įrašytas `PROMPTAI.md`
- [x] startup patikra: trūkstamas handleris → klaida (testas)
- [x] `ticket.py` ir closing read-back kelyje teksto vietų = 0 (skriptas)
- [x] testai per `stage.plan` kiekvienai `AnswerKind` + sekantis ėjimas 4 bilieto klausimams
- [x] E6 (1), (2), (4) testai praeina; E6 (3) eval tikrina DB
- [x] pilnas test suite žalias; pakeisti lūkesčiai pagrįsti „Sprendimai eigoje“
- [ ] auksinis rinkinys: layer ≥ legacy kiekvienai `AnswerKind` – iš dalies (žr. „Rezultatas“: `unclear` 2 → 0)
- [x] LLM kvietimų skaičius ir latencija: prieš / po (T21 eval trasos, žr. „Rezultatas“)
- [x] eval `--understanding layer --runs 3` (Andrius, iš pagrindinio checkout'o) ne blogiau nei legacy
- [x] ruff švarus; ARCHITECTURE §6, §8, §12, §14, STATUS ir ROADMAP atnaujinti

## Pastabos sesijai
- Jei planuojant matosi per didelė – siūlyk skaidyti ir lauk sprendimo.
- Pamokos: keičiant rūšį Grep visas vietas, kurios ją skaito (T11); žodyno pakeitimai senas prieš naują ant priešdėlių ir linksnių (T16); pilnas suite ir env vėliavų nutekėjimas (T15); teiginį „variklis daro X“ tikrinti iki `stage.plan` (T10); atsakymų rūšys su sekančiu ėjimu, atsakymas į kitą klausimą (T01, T04, T09).

## Sprendimai eigoje
- 2026-12-07 · Andrius patvirtino įgyvendinimo planą (kartu D-29 ir `reader.md` juodraščius):
  - layer režime bilieto ėjime skaitytuvas **pakeičia** merged perception kvietimą (vienas kvietimas
    per ėjimą); faktai ne savo eilėje grįžta kaip `side_facts` su citata;
  - dabartinis kodas be pakeitimų perkeliamas į `decide/rules/ticket_legacy.py`; `ticket.py` ir naujas
    `ticket_amend.py` (read-back po registracijos) be teksto vietų; legacy trinamas N4;
  - penktas klausimas `ticket_cancel_confirm` (be jo `ticket.py` neišeitų į 0);
  - `Expectation` papildoma `refusals` (`no_ticket`, `keep_solving`, `call_back`) ir `irreversible`;
  - LLM: numatyta json_object + Pydantic; `json_schema` – jei `scripts/reader_probe.py` parodys, kad
    Scaleway jį palaiko;
  - šaka pervadinta į `feat/understanding-layer-core`.
- 2026-12-07 · įgyvendinant (layer elgsena, kur ji skiriasi nuo legacy ar nuo patvirtintos lentelės):
  - **šeši klausimai, ne penki:** po registracijos – du: `post_registration_readback` („Užrašiau … –
    ar teisingai?“) ir `post_registration_phone` (atviras klausytojas: numeris uždarymo ėjime, tik
    taisyklės, be LLM);
  - klausimas nustatomas iš būsenos (`Question.is_open`), ne asker'io registracija; jei perceive
    ėjimo neperskaitė, decide perskaito pats (`dispatch.read_turn`) prieš nuimdamas klausimo vėliavas;
  - **plikas „Ne“ telefono klausimui** – tvirtas NO → „pasakykite numerį“ (legacy jį siuntė LLM, kuris
    skaitydavo atsisakymą ir klausdavo atšaukimo). Kitas „ne“ („Nereikia jokios registracijos“,
    „Na žinot, kažkaip ne visai“) – silpnas, skaito modelis; „ne“ su sprendimo turiniu – silpnas
    `keep_solving` atsisakymas;
  - **YES laiko klausimui** – perklausiama (ne „bet kada“; nukrypimas nuo lentelės: „taip“ į „Kada
    patogu?“ laiko nepasako);
  - **`ticket_cancel_confirm` palieka legacy taisyklę:** viskas, kas ne atsisakymas ar „ne“, tęsia
    registraciją – ir klausimas, ir atsisveikinimas (lentelėje: klausimui atsakyti, atsisveikinimui
    registruoti). Tik taisyklės, be LLM; LLM NO / REFUSAL čia būtų negrįžtama → patikslinama;
  - LLM atsisveikinimas kontaktų klausimams – `irreversible` (registruotų su tuo, ką turim) →
    perklausiama; taisyklės atsisveikinimas registruoja kaip legacy;
  - read-back iki registracijos: „taip“ su faktu – YES (E6 (1) lentelė), radinys faktuose grąžina į
    sprendimą (`reopen_on_facts`); sprendimo turinys be „taip“ – `keep_solving` kaip legacy;
  - po registracijos šalutiniai faktai eina į trace, ne į bilieto pastabas;
  - numeris žodžiais skaitomas ir taisyklėmis (`lang().normalize_numbers`, T04);
  - „Tiks šis“ layer režime perskaitomas (legacy – žinoma spraga, `xfail` dabar sąlyginis);
  - testai – `tests/understanding_layer/` (atskira sritis „Supratimo sluoksnis“).
- 2026-12-07 · golden set'o taisyklių dalis rado dvi žodyno spragas, kurias legacy turi taip pat:
  „Nebereikia registruoti“ read-back'e skaitoma kaip „taip“, „Nebereikia keisti“ po registracijos –
  kaip atsisveikinimas. Pažymėta `known_gap`, žodynas šioje užduotyje nekeičiamas (bendras su legacy) –
  sprendimas Andriui.
- 2026-12-07 · matas (`scripts/understanding_inventory.py`, `os.getenv` eilutės neskaičiuojamos):
  `ticket.py` 71 → 0, `ticket_amend.py` 0, `closing.py` 12 → 9 (read-back 3 → 0), `decide/` 304 → 263
  (iš jų `ticket_legacy.py` 33, trinamas N4).
- 2026-12-07 · testai: legacy pilnas suite žalias; layer režime esami `tests/ticket`, `closing`,
  `diagnosis`, `understanding` – 10 skirtumų: 7 testai patch'ina legacy LLM funkcijas
  (`understand_ticket`, merged `understand`), kurių layer nekviečia – jų elgsena padengta
  `test_llm_signals.py` ir matrica; 1 pagerėjimas („Tiks šis“); 2 – eval skripto klaida (pataisyta).
- 2026-12-07 · pilnas suite (legacy): 3247 passed, 13 skipped, 33 xfailed (bazė 2980 / 31; +2 –
  `known_gap`). Vienas paleidimas lūžo „Windows fatal exception: access violation“ langgraph sqlite
  checkpointer'yje (`session.end_session` gija, `tests/observe/test_api.py`); `tests/observe` atskirai
  2× žalia, pakartotas pilnas – žalias. Flaky, ne šios užduoties kodas.
- 2026-12-07 · `/code-review high` – 7 radiniai, visi pataisyti atskirais commit'ais (Andrius
  pritarė): ėjimas, atidaręs kontaktų dialogą, neskaitomas ir nevykdomas; citata tikrinama
  žodžiais; „ne“ su sprendimo turiniu skaitomas prieš klausimo žodžius, o šie – tik žodžio
  pradžioje („ar“ ne „dar“ viduje; legacy nekeista); trūkstamas `confidence` = 0; atsarginiam
  modeliui – JSON mode; datuoti komentarai perkeltame kode išvalyti; eval randa „nenurodytas“
  bilieto eilutėje. Pilnas suite: 3257 passed, 13 skipped, 33 xfailed; ruff švarus.

## Rezultatas
Sujungta į `develop` PR #182 (`19fcbe8`). Matavimai – Andriaus paleidimai iš pagrindinio checkout'o
su T21 kodu `d375fd8` (2026-12-08; T20 bilieto kelias tas pats), smulkiau T21 užduoties faile.

- **Eval** `--runs 3`: legacy 156/162; layer 158/162 ir 157/162. Abiem keliais krenta G1 (T19
  pasiūlymo eiga, ne T20) ir S4b; S4b layer'yje praeina 3/6, legacy 0/3.
- **Latencija ir kvietimai** (eval trasos, visi ėjimai): p95 legacy 3463 ms, layer 2187 / 2348 ms;
  LLM kvietimai legacy 1783, layer 1759 / 1760.
- **Golden `--reading`, 57 bilieto atvejai:** legacy 23, layer 44 (iš jų 16 – modelio). Pagal
  `AnswerKind` layer ≥ legacy visur, išskyrus `unclear` (legacy 2/3, layer 0/3: R16 „Kažkas kita“ →
  `other_answer`, R21 „Nežinau, kada nors“ → `question`, R38 „ką?“ → `question`).
- **Layer klaidos golden'e (13):**
  - `ticket_cancel_confirm` R40 „Ne, registruokite“, R41 „Registruokite“, R42 klausimas, R44 „Viso
    gero“ ir `post_registration_phone` R55 „Ačiū, viso gero“, R56 „Gerai“, R57 „Nieko daugiau“ –
    visi `unclear` su `source=rule`. Panašu, kad šiems dviem klausimams modelio skaitymas
    nesuveikia (klaida → `UNCLEAR`); neištirta.
  - R02 „Galite skambinti šiuo numeriu“ → `unclear` (legacy `yes`).
  - R36 „Nebereikia registruoti“ → `yes`, R50 „Nebereikia keisti“ → `farewell` – žinomos žodyno
    spragos, tokios pat legacy; sprendimas – Andriaus.
- **Reader probe** (`json_object` ar `json_schema`) – paleidimo rezultatų nerasta; lieka `json_object`.
- **Layer režime 8 testų krenta** (T20 legacy-only: `test_llm_contacts.py` 4,
  `test_contact_dialogue.py` 2, `test_graph.py` 1, `test_engine_read.py` 1) – juos reikia
  parametrizuoti arba pažymėti legacy, prieš įjungiant `layer` numatytuoju.

Liko (naujos užduotys): ištirti `ticket_cancel_confirm` / `post_registration_phone` modelio skaitymą
golden'e; `unclear` atvejai; 8 legacy-only testai layer režime; `reader_probe.py`; sprendimas dėl
„Nebereikia registruoti“ / „Nebereikia keisti“; `layer` numatytuoju – po šių.
