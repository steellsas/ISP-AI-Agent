# T14 — Abonento kodas ir neaptarnaujamas miestas identify fazėje

**Būsena:** retro · **Šaka:** `fix/identify-code-and-city` · **ROADMAP:** P1

## Tikslas
Su `PHASE_OWNED=identify` fazė priima abonento kodą ir neaptarnaujamą miestą atpažįsta iš karto, be ciklo.

## Kodėl
T12 (`docs/tasks/T12-i4-i5-c2-priezastys.md`, skyrius „Radiniai“) rado: I4 ir I5 krenta tik su vėliava, nes šių kelių senuose laiptuose yra, o fazėje – ne. Be jų vėliavos pagal nutylėjimą įjungti negalima, todėl laukia M3 (eval abiem keliais ir sprendimas dėl vėliavos).

## Apimtis
- Daroma:
  1. Abonento kodas – fazės žingsnis (`identify/card.py::next_step`, `decide/rules/identify_phase.py`), pernaudojant senųjų laiptų `_extract_account_code`, `_lookup_by_code`, `account_code_echo_offer` (`decide/rules/identification.py::_account_code_rung`). Kodas (pvz. „AB-10104“) niekada netampa namo numeriu.
  2. Miestas ne zonoje (`big_city_stems` be gatvės žymens, `served_city_stems`) → `city_not_served` atsakymas; „Vilnius“ netampa Šiaulių `Vilniaus g.`. Planuojant apsvarstyti, ar LLM perskaitytas `city` (dabar `llm_part_ignored`) turi tapti signalu, kurį variklis patikrina.
  3. `_resolve`: nesiųsti `{"city": "None"}` (`str(None)`), kai miestas nežinomas.
  4. Kodo skaičius, priimtas kaip namo nr., neskaičiuojamas kaip progresas.
  5. Kiekvienam naujam žingsniui – atsakymų rūšių sąrašas ir testai pagal CLAUDE.md taisyklę „A new engine question lists its answers“ + kitas ėjimas.
- Nedaroma: C2 (FAQ raktažodžiai), S4b, intake, senų laiptų šalinimas, eval įrašo pakeitimai.

## Atlikta, kai
- [x] testai visiems naujiems keliams ir ėjimui po jų (`tests/identification/test_phase_code_city.py`, 24)
- [x] testai žali (2744 passed), ruff švarus
- [ ] eval su vėliava: `I4`, `I5` `--runs 3` praeina, kiti `I*` ne blogiau – **neįvykdyta** (worktree be `.env`); leisti iš `develop` su `--phase-owned identify` (T15)
- [x] STATUS.md ir ARCHITECTURE.md (identify dalis, §8 žinomos skylės) atnaujinti

## Sprendimai eigoje
- 2026-12-04: planas patvirtintas. Šaka remiasi `origin/develop` `e0b7ed2` – perbazuoti nereikėjo.
- Kodo klausimas – po **3** atsakymų be naujos informacijos (`ident_code_after_stale: 3`), savaime ne daugiau
  kaip 2 kartus (`ident_code_asks_max`). Įėjimo turn'as (dar nieko neklausta) neskaičiuojamas (Andrius).
- LLM perskaitytas `city` lieka `llm_part_ignored`; skylė užrašyta ARCHITECTURE §8 (Andrius).
- Eigoje (Andriui peržiūrėti): savaime kodo neklausiama, kol registras rado gatvę arba laukia telefono
  adreso pasiūlymas – taip lieka esami testai „dalinis adresas niekada nėra priežastis baigti“ ir
  „vėlyvas taip pasiūlymui“. I5 tipo ciklą (`house_again`) dabar nutraukia miesto patikra, ne kodas.
- „Neturiu kodo“ = žodynas `no_account_code` arba atskiras žodis „ne“ („neprisimenu“ – ne „ne“);
  po jo kodo savaime nebeklausiama.
- `not_client` pabaiga – `not_client_goodbye`, be callback įrašo (D-14 nesikeičia).
- Frazės – senųjų laiptų raktai (`account_code_ask`/`_retry`, `account_code_miss`, `city_not_served`,
  `account_code_echo_offer`), naujų tekstų YAML nepridėta.
- Po code review (Andrius: „taisyk visus 8“): pirmas kodo klausimas pradeda saugos ribos skaičiavimą
  iš naujo (`stale_turns=0`), `code_miss` į tuščius turn'us nesiskaičiuoja (turi savo
  `account_code_miss_max`); priverstiniai žingsniai irgi tikrina `ident_no_progress_max`.
  „Palaukit / ieškau“ (`account_code_wait`) – kodo klausiama vėl, ne „neturiu“. Plikas „ne“ į kodo
  klausimą lieka „kodo neturiu“ (aiškus atsakymas į taip/ne klausimą). Kodas be kliento gatvės →
  adreso klausimas. Miestas ne zonoje po kodo limito / „neturiu kodo“ → `not_client` arba adreso kelias.
- Andrius: agentas sako, ką išgirdo ir ko nerado. Fazėje miestas ne zonoje įvardijamas
  („Vilniuje paslaugų neteikiame…“, `phase.city_not_served` + žodynas `big_city_names`, vietininkas
  iš `lang.locative`), nerasta gatvė – taip pat („Tomo gatvės neradau…“, `lang.street_genitive`).
  Senųjų laiptų frazė nekeista. Tikslinimo ir „adreso nėra – gal kitas“ eiga – atskira užduotis
  (laukia Andriaus sprendimo dėl D-23 varianto A ir gyvų skambučių).

## Rezultatas
- Commit'ai: `089a87c` (užduotis), `6adf6c0` (kodas, testai), `858509d` (docs), `8b875f0` (8 review
  radiniai), `a5993a9` (miestas ir gatvė įvardijami), merge su `develop` (T13: konfliktai tik
  `ARCHITECTURE.md` §8 ir `tasks/README.md`).
- Testai: 34 fazės kodo/miesto testai + kortelė; visas rinkinys žalias. `/code-review high`: 8 radiniai
  (4 svarbūs), visi pataisyti.
- Sujungta: PR #171 (`024c36a`).
- Liko: eval `I4`, `I5` `--runs 3` ir kiti `I*` su vėliava – iš `develop` (`--phase-owned identify`,
  T15); tikslinimo eiga „išgirdau tą patį, tokio adreso nėra – gal kitas“ – T17 (D-23 variantas A,
  gyvi skambučiai); nestabilus `test_qdrant_index::test_a_model_mismatch_turns_the_semantic_half_off`
  (krito tik pilname paleidime, atskirai žalias).
- Retro: pamokos `docs/lessons.md` (2026-12-05, T14).
