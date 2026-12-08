# T19 — Vienas identifikacijos kelias (U3+U4)

**Būsena:** retro · **Šaka:** `refactor/identify-one-path` · **ROADMAP:** Stage 2 (E5a: U3, U4)
**Priklauso nuo:** T18 (sujungta #180) · lygiagrečiai su T20

## Tikslas
Identifikaciją visada veda fazė (D-23, `identify_phase.plan`). Senasis kelias (kopėčios `head.unidentified_address`, `caller_intro` ir kt.), vėliava `PHASE_OWNED` ir jos dalys eval'e ištrinami. Lieka vienas kelias.

## Kodėl
- Du keliai = dviguba priežiūra; balso skambučiai su T18 rodo, kad fazė veikia geriau.
- T21 (identifikacija per supratimo sluoksnį) turi perkelti vieną kelią, ne du.
- M3 eval (2026-12-07): identify 159/162, off 153/156; visi I* 3/3 abiem keliais.

## Apimtis
**Daroma:**
1. **U3 – likusios senojo kelio vietos į fazę** (ARCHITECTURE §4.2 „where the old path still runs“):
   a) prieš fazės perėmimą (nėra problemos ir adreso dalies) – fazė perima nuo pirmo ėjimo arba aiškiai užrašoma, kas tą ėjimą veda;
   b) problemos vartai (`_problem_gate_reply`);
   c) ėjimo likutis, kai identifikacija atidaroma iš naujo po adreso keitimo (`reopen_confirm_answer`, `address_correction`).
   Kiekvienai vietai: kokie atsakymai ten ateina (CLAUDE.md answer kinds) ir testas per `stage.plan` + sekantis ėjimas.
2. **Įjungti fazę visada**, paleisti visą test suite, sutvarkyti testus, kurie tikrino senąjį kelią (perrašyti į fazės lūkesčius arba ištrinti, jei tikrino tik seną mechaniką – sąrašas „Sprendimai eigoje“).
3. **U4 – ištrinti:** policy eilutes, kurios tarnauja tik senajam keliui (8, 9 ir kitas, jei patvirtinta visu keliu iki `stage.plan`); nebenaudojamas `identification.py` / `head.py` pakopas; `PHASE_OWNED` (env, config puslapis, `versions.flags.phase_owned`, eval `--phase-owned`, `phase_owned` eval scenarijuose); mirusius promptus / žodynus, jei tik senojo kelio. Vardo kopėčios (`caller_name`, `name_confirm`, `holder_clarify`, `result_to_procedure`) lieka – jos veikia po commit abiem keliais.
4. **Docs:** ARCHITECTURE §4.2 (vienas kelias), D-23 „Status“, STATUS, ROADMAP E5a (U3, U4 atlikta; atidėti radiniai lieka), `docs/testing/` vietos su `--phase-owned`.

**Nedaroma:** naujas elgesys ar atidėti balso radiniai (R5, „nes“ kaip neiginys, LLM „ne“, pabaigos sakinys, T18 radiniai 5 ir 7 – jie T21 / vėliau); supratimo sluoksnis (T20, T21); vardo kopėčių keitimas.

## Atlikta, kai
- [x] `grep -ri phase_owned` kode, testuose ir eval – 0 (docs istorijoje gali likti)
- [x] senųjų kopėčių eilučių policy nėra; ištrintos funkcijos neturi kvietėjų
- [x] U3 vietos turi testus per `stage.plan` kiekvienai atsakymo rūšiai + sekantis ėjimas
- [x] pilnas test suite žalias; ištrinti / perrašyti testai išvardyti „Sprendimai eigoje“
- [x] ruff švarus
- [ ] eval `I*` ir `S*` `--runs 3` šakos kodu ne blogiau nei M3 identify (#45) – Andrius (2026-12-07): leidžiamas kartu su T20 ir T21
- [x] ARCHITECTURE, DECISIONS (D-23 Status), STATUS, ROADMAP atnaujinti

## Pastabos sesijai
- Lygiagrečiai dirba T20 (`feat/understanding-layer-core`): ji liečia `ticket.py`, `closing.py` read-back, `perceive/`, `services/llm/`, `versions.flags` (prideda `UNDERSTANDING`). Neliesk bilieto failų; galimi smulkūs konfliktai `policy.py`, `versions.flags` ir docs – kuri šaka sujungiama antra, ta juos ir sprendžia.
- Prieš trinant funkciją: Grep visus kvietėjus ir testus (T11); teiginį „senas kelias daro X“ tikrinti iki `stage.plan` (T10); pilnas suite ir env vėliavų nutekėjimas (T15).

## Sprendimai eigoje
- **Planas patvirtintas** (Andrius, 2026-12-07). Sekimas iki `stage.plan`:
  - **Eilutė 8 `caller_intro` lieka**: ji veikia tik po commit (`customer_id` nustatytas), tai vardo kopėčios, ne senasis kelias. Lieka ir 7.5 (vardo patvirtinimas) bei 10 (adreso keitimo pradžia).
  - **Eilutė 9 `unidentified_address` trinama**: su vėliava ji iki fazės tik pažymi `head_owner`, būsenos nekeičia.
  - **U3a:** ėjimus iki fazės perėmimo (nėra problemos ir adreso dalies) veda problemos vartai (intake, D-26). Senasis kelias tada klausia tik problemos, ne adreso. Kodas nesikeičia, užrašoma ARCHITECTURE §4.2.
  - **U3b:** kai vartai patvirtina problemą, tą patį ėjimą planuoja `identify_phase.plan`, ne senieji `_account_code_rung` / `_address_move`.
  - **U3c:** eilutė 5 atidaro identifikaciją iš naujo be `ask_heard_address`; pirmą fazės žingsnį fazė planuoja tame pačiame ėjime (vienas adreso patvirtinimas, ne du).
  - `runtime_config` `env_wins` mechanizmas lieka (jį naudos T20 `UNDERSTANDING`); trinamas tik `PHASE_OWNED` laukas. `versions.flags()` lieka ir grąžina `{}`.
  - `eval/history.py` kelio (`path`) stulpelis ir `--path` trinami; senos `history.jsonl` eilutės skaitomos kaip anksčiau.
  - Šaka pervadinta į `refactor/identify-one-path` (bazė `origin/develop` `d2187cb`).
- **Fazė visada – dvi fazės spragos (Andrius: variantas B, xfail ir vėliau).** Įjungus fazę visada krito
  23 testai. Du iš jų – tikros fazės spragos, kurias senasis kelias tvarkė (gyvas skambutis 2026-10-28):
  1. „Dainų gatvė 5 5“ fazė skaito kaip namą 55 (jo nėra) → `house_again` → `address_again`; senasis
     kelias, neradęs 55, bandė „namas 5, butas 5“.
  2. Plikas „5“ po `apartment_again` („Buto 55 šiame name neradau…“) nepriimamas kaip butas – fazė vėl
     klausia apie 55; priimamas tik „butas 5“.
  Abu `test_phase.py` srautai pažymėti `xfail(strict=True)` su priežastimi; darbas – ROADMAP E5a.
- **„Ką?“ į adreso patvirtinimą** kelis kartus: senasis kelias po 2 kartų siūlė kodą, fazė perklausia,
  o skambutį baigia saugiklis `ident_no_progress_max` (D-23 „progress, not counts“). Paliekama fazės
  elgsena, senasis testas ištrintas.
- **„nutraukti sutartį“** (`problem/test_phase.py`, xfail strict) per fazę praeina – xfail nuimtas.
- **U4 – trinta (Grep: 0 naudotojų `src/` + `tests/` + `eval/`):** senojo kelio frazės
  (`address_ask`, `spell_result`, `street_*`, `address_need_warning*`, `address_heard_*`,
  `address_offer_declined`, `ident_address_heard`, `address_not_found_code` ir kt.); žodynai
  `address_offer_question`, `street_question_words`, `street_mark_words`, `street_asked_words`; ribos
  `ident_max_empty_turns` (env `IDENT_MAX_TURNS`), `ident_warn_min_empty_turns`,
  `address_unrecognized_turns_max`, `address_resolve_failures_max`, `account_code_grace_turns`,
  `address_confirm_max_asks`; `context_card` `address_offer` / adreso klausimo direktyvų šakos (jų niekas
  nebenustato); niekada nenustatomas `intake.opening_heard_note`. Lieka `stuck_backstop` (jis veikia ir
  problemos vartų ėjimuose, ne tik kopėčiose).
- **Fazė visada – dar dvi fazės spragos (Andrius: A, xfail ir vėliau):**
  3. Paprašyto paraidžiavimo „V kaip Vilnius, I kaip Ieva…“ fazė neskaito kaip gatvės – perceive jį
     paima kaip miestą Vilnius → `identify.city_not_served`.
  4. Kliento paties pradėtas paraidžiavimas („Taip kaip Tomas ir kaip Ieva…“) neskaitomas – fazė jį
     skaito tik paprašiusi.
  Abu – `test_street_unclear.py` grafo testai su `xfail(strict=True)`; darbas – ROADMAP E5a.
  Priežastis (3): `identity.spell_mode` nustatydavo tik senasis rung'as – dabar jo niekas nenustato,
  todėl perceive raides skaito kaip adresą.
- **Code review (high), 8 radiniai.** Taisyta (Andrius: 1–4), kiekvienas atskiru commit'u:
  1. kortelės pakeitimai įrašyti `docs/review/PROMPTAI.md` (`93ec359`);
  2. neskaitomas `intake.anamnesis_asked` ir pasenę spell komentarai (`9fddc94`);
  3. neskaitomas `identity.address_resolve_failures` ir žodynas `surname_words` (`6ee28b1`);
  4. `history.py flaky` skaičiuoja tik paleidimus su paskutinio paleidimo `versions.flags` (`e98e4d9`);
     iš `eval/README.md` išimtas likęs `flaky --path`.
  Netaisyta (jau buvę, ne šios šakos): „Neturiu jokio kodo“ → `code_go`; paraidžiavimo spragos (xfail);
  `stuck_backstop` problemos vartų ėjimuose siūlo abonento kodą; klausimas į `address_confirm` po
  adreso keitimo gauna „Atsiprašau, nesupratau…“ vietoj adreso.
- **Radinys, netaisytas:** fazės `address_again` žingsnyje „Neturiu jokio kodo“ gauna `identify.code_go`
  („Gerai — diktuokite abonento kodą“) – neiginys neskaitomas. Paklausus kodo (`ask_code`), tas pats
  sakinys teisingai baigia skambutį. Atidėta kartu su „LLM ne“ (T21 / vėliau).
- **Ištrinti testai (tik senoji mechanika; elgsena patikrinta per grafą, kad fazė ją dengia):**
  - `test_account_code.py`: `test_extract_account_code_forms`, `test_code_heard_anytime_without_mode`,
    `test_code_mode_passes_content_through`, `TestCodeHoles` 4 (be `test_tool_normalizes…`),
    `TestU8AccountCodeMisses` (dengia `test_phase_entry` kodas, `test_phase_code_city` not_client);
  - `test_address_ladder.py` visas (7; dengia fazės `ask_street` / `ask_village` / `address_again` /
    `ask_code`);
  - `test_address_change.py`: `test_address_echo_question_freezes_counters`,
    `test_address_question_mid_ident_names_heard_address`, `test_yes_to_heard_address_commits_from_slots`
    (dengia `test_phase_entry` (c));
  - `test_address_memory.py` `TestCodeModeDictation` (kodo režimo nebėra);
  - `test_city_search.py` `test_city_not_served_is_instant` (dengia `test_phase` t11);
  - `test_confirmation.py` `test_pre_turn_guard_vetoes_commit` (neaiškus „taip“ – fazė perklausia);
  - `test_contracts.py` `test_clarifying_turns_never_count` (fazė pavardės neklausia);
  - `test_dialogue.py` `test_short_ladder_phrases`, `TestIdentDirectives` 3;
  - `test_no_address.py` 3 (dengia fazės `give_up.no_progress` / `refused` / `not_client`);
  - `test_street_unclear.py` 6 senojo rung'o testai;
  - `problem/test_anamnesis.py` `test_no_opening_question_straight_to_address`;
  - `problem/test_classification.py` `test_yes_commits_and_falls_through` (dengia `test_phase_entry`);
  - `observe/test_eval_history.py` `test_flaky_by_path`.
- **Perrašyti per grafą:** `test_the_code_is_heard` (→ `_read_account_code`; taip pat
  `test_phase_code_house_loop` `test_the_code_is_read`), `test_opening_capture_still_lands`,
  `test_the_address_offer_runs_even_with_a_held_outage`.

## Rezultatas
Identifikaciją visada veda fazė; senosios kopėčios (policy eilutė 9, kodo ir adreso rung'ai, išgirsto
adreso patvirtinimas) ir vėliava `PHASE_OWNED` ištrinti (apie −2 100 eilučių). U3: problemos vartai
veda ėjimus iki fazės, vartų patvirtinimas ir adreso keitimas tą patį ėjimą atiduoda fazei (vienas
patvirtinimas). Suite žalias, ruff švarus. Keturios fazės spragos – strict xfail (ROADMAP E5a).
Eval dar neleistas – kartu su T20 ir T21.

PR #184 sujungtas į `develop` (`f6f5b87`) po T20; konfliktai su T20 vėliava `UNDERSTANDING` išspręsti
merge commit'u (`ae77499`), suite 3218 passed. Eval `I*`/`S*` lieka – kartu su T21. Pamokos – `docs/lessons.md`.
