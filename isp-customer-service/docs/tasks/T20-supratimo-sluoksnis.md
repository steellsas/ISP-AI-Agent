# T20 — Supratimo sluoksnis: pagrindas ir bilieto kontaktai

**Būsena:** vykdoma · **Šaka:** `feat/understanding-layer-core` · **ROADMAP:** Stage 2 (E5, E6)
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
- [ ] D-29 įrašytas, suderintas su Andriumi; reader promptas suderintas ir įrašytas `PROMPTAI.md`
- [ ] startup patikra: trūkstamas handleris → klaida (testas)
- [ ] `ticket.py` ir closing read-back kelyje teksto vietų = 0 (skriptas)
- [ ] testai per `stage.plan` kiekvienai `AnswerKind` + sekantis ėjimas 4 bilieto klausimams
- [ ] E6 (1), (2), (4) testai praeina; E6 (3) eval tikrina DB
- [ ] pilnas test suite žalias; pakeisti lūkesčiai pagrįsti „Sprendimai eigoje“
- [ ] auksinis rinkinys: layer ≥ legacy kiekvienai `AnswerKind`
- [ ] LLM kvietimų skaičius ir latencija bilieto ėjimuose: prieš / po
- [ ] eval bilieto scenarijai `--understanding layer --runs 3` (Andrius, iš pagrindinio checkout'o) ne blogiau nei legacy
- [ ] ruff švarus; ARCHITECTURE §6, §8, §12, §14, STATUS ir ROADMAP atnaujinti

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

## Rezultatas
—
