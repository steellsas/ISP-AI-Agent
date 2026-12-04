# T14 — Abonento kodas ir neaptarnaujamas miestas identify fazėje

**Būsena:** vykdoma · **Šaka:** `fix/identify-code-and-city` · **ROADMAP:** P1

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
- [ ] testai visiems naujiems keliams ir ėjimui po jų
- [ ] testai žali (`uv run pytest`), ruff švarus
- [ ] eval su vėliava: `I4`, `I5` `--runs 3` praeina, kiti `I*` ne blogiau (leidžia Andrius – paklausk, kaip matuoti šakos kodą)
- [ ] STATUS.md ir ARCHITECTURE.md (identify dalis, §8 žinomos skylės) atnaujinti

## Sprendimai eigoje
(sesija čia užrašo, ką aptarėme ir nusprendėme)

## Rezultatas
(commit'ai, compare URL, kas liko)
