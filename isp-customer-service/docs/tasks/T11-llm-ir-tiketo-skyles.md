# T11 — LLM ir tiketo skylės

**Būsena:** retro · **Šaka:** `fix/llm-holes-ticket-reason` · **ROADMAP:** P1

## Tikslas
LLM signalas niekada pats nepatvirtina ir nepriima; tiketas be priežasties tyliai neregistruojamas.

## Kodėl
Šios skylės leidžia išgalvotus faktus (backlog must #110, #31, #51). Architektūros peržiūros punktai M1 ir S4 (L1 juos sujungė į vieną užduotį). Principas: „The engine decides, the LLM only speaks“ – LLM grąžina signalą, variklis tikrina ir patvirtina su klientu.

## Apimtis
- Daroma:
  1. `chatbot_core/src/agent/decide/rules/identify_phase.py` ~202: ident_reader `yes` be adreso dalių nieko nepatvirtina → perklausiama; commit tik po taisyklių „taip“ (`_says_yes` ir pan.).
  2. Problemos etiketė (`understand.py` ~300, `decide/rules/identification.py` ~203): LLM etiketė tikrinama katalogu (`intents.yaml`); ne iš katalogo – ne priimama tyliai, o perklausiama.
  3. `decide/rules/ticket.py:237`: `same_number` priimamas tik iš kliento žodžių (`perceive/perception.py` ~200 `same_number_words`), ne iš LLM.
  4. Du LLM `refusal` keliai – planuojant parodyk variantus su rekomendacija ir lauk Andriaus sprendimo.
  5. S4: `register_ticket_from_state` (`agent/executor_flow.py:23`) pati reikalauja priežasties (`knowledge/registracija.yaml`); trūkstant – klaida trace, rezultatas `nebaigtas`, tiketas nedingsta.
  6. Testai: kiekvienai vietai atsakymų rūšys pagal CLAUDE.md taisyklę („A new engine question lists its answers“) + kitas ėjimas; testai su įjungtu LLM skaitytuvu (stub), nes dabar testuose jis išjungtas.
- Nedaroma: N3 (faktai iš nesusijusių žodžių), N6, intake fazė, balsas (N1/N2). Prompt'ų keitimas – tik pasiūlius ir Andriui pritarus, tada įrašas `docs/review/PROMPTAI.md`.

## Atlikta, kai
- [x] testai visoms 5 vietoms ir ėjimui po jų
- [x] testai žali (`uv run pytest`), ruff švarus
- [ ] eval su vėliava: identify ir ticket scenarijai `--runs 3` ne blogiau — **neatlikta** (worktree be `.env`; leisti iš pagrindinio checkout'o ant `develop`)
- [x] STATUS.md / docs atnaujinti

## Sprendimai eigoje
- **LLM `yes` (identify):** su dalimis – dalys tik HEARD, `yes` nekeliamas; be dalių – `kind=none`,
  tas pats žingsnis klausiamas dar kartą (trace `llm_yes_ignored`). Commit, pasiūlymas, pasirinkimas –
  tik po taisyklių „taip“.
- **LLM `refusal` – Andrius pasirinko variantą A:** LLM atsisakymas tik atveria tikslinimo
  klausimą. Identify: paaiškina, kam reikia adreso, bet į `refusals` neskaičiuojamas (uždaro tik
  `address_refused` žodžiai arba `ident_no_progress_max`). Ticket: jei patvirtinimas jau buvo
  klaustas, LLM `refusal` klausia dar kartą, o ne atšaukia; atšaukia tik kliento žodžiai.
- **Problemos etiketė:** `intents.is_known_problem()`; ne iš katalogo – `understand` ją numeta,
  `identification` gate (gynyba) – trace `llm_label_unknown`, kopėčios perklausia.
- **`same_number`:** `perception.says_same_number()` (tie patys `_ticket_read` žodžiai) – LLM
  reikšmė priimama tik kai ji teisinga; kitaip trace `phone_same_not_grounded` ir perklausiama.
  `same_number_words` papildyta ASR formomis („iš kurios kambinu“, esamas testas
  `test_phone_tas_pats_via_pass`), bet ne pliku „iš kurio“: tai būtų ir klausimas („Iš kurio
  numerio skambinsit“). Klausimas (`is_real_question`) niekada nėra sutikimas.
- **Peržiūra (`/code-review high`), Andrius pritarė taisyti abu svarbius:** (1) plati „iš kurio“
  frazė – susiaurinta, pridėtas klausimo filtras; (2) LLM „taip“ po paskutinio adreso pasiūlymo
  pasiūlymą tyliai numesdavo – dabar pasiūlymas klausiamas dar kartą (`_offer_due`).
- **S4:** `register_ticket_from_state` be priežasties → `trace_note(level="warn")` + `mark("nebaigtas")`
  → `call_unfinished`, rezultatas `unfinished`. `warn`, ne `error`: `error` rezultatą paverstų `error`.
- **Pastebėta, ne šios užduoties:** `_read_reply` aido dalis patvirtina ir esant `kind=none`;
  LLM `no` prie `note_confirm` atmeta užrašytas dalis be kliento žodžių.

## Rezultatas
- Commit'ai: `3ecf6b0` (užduotis), `8206d92` (pataisymai ir testai), `d56c7af` (peržiūros pataisos).
- Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...fix/llm-holes-ticket-reason
- `/code-review high`: 8 radiniai – 2 svarbūs sutvarkyti; 3 ankstesni (aido patvirtinimas esant
  `kind=none`, LLM „ne“ prie `note_confirm`, `same_number_words` poeilučių atitikimas) ir 3 smulkmenos liko.
- Liko: eval su vėliava (identify + ticket, `--runs 3`) – kodas jau `develop`, leisti iš pagrindinio checkout'o.
- PR #167 sujungtas (`e0b7ed2`). Sujungiant `develop` į šaką (`e8a21f9`) T11 eilutė dingo iš
  `tasks/README.md` – grąžinta retro šakoje.
- Kandidatai naujai užduočiai (ankstesni peržiūros radiniai): aido dalys patvirtinamos esant
  `kind=none`; LLM „ne“ atmeta užrašytas dalis; `same_number_words` („šis“/„sis“) atitinka žodžių viduje.
