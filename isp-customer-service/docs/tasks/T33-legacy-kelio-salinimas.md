# T33 – N4a: legacy skaitymo kelio ir `UNDERSTANDING` jungiklio šalinimas

**Būsena:** retro · **Šaka:** `claude/delete-legacy-understanding-0e9913` · **ROADMAP:** E8 (N4a)

## Tikslas
Vienas būdas skaityti skambinančiojo atsakymus – supratimo sluoksnis (D-29). Legacy kelias ir `UNDERSTANDING=layer|legacy` jungiklis ištrinami.

## Kodėl
`layer` numatytasis nuo T22, eval jį patvirtino (T26: 162/162, T28: 161/162). T31 („klausimo savininkas“) keis klausimų atidarymą ir atsakymų priskyrimą; su legacy keliu tai reikėtų daryti dviem režimais arba palikti legacy sugedusį. 2225 eilutės niekada nevykdomo, bet prižiūrimo kodo.

## Daroma
1. Ištrinti 8 `chatbot_core/src/agent/decide/rules/*_legacy.py` (`closing`, `head`, `identify_phase`, `name_confirm`, `problem_gate`, `reply`, `requests`, `ticket`) ir `mode()` šakas jų iškvietėjuose.
2. Jungiklis: `agent/understanding/__init__.py` (`mode()`, `MODES`), `app/runtime_config.py` (konfigūracijos puslapio įrašas), `agent/eval/run_eval.py` (`--understanding`, `UNDERSTANDING=` išvestis), `agent/eval/perception/run.py`, `agent/perceive/perception.py`.
3. Testai: pašalinti legacy parametrizaciją ir tik-legacy testus (`tests/understanding_layer/test_flag.py` ir kt.). Jei legacy testas dengia atvejį, kurio `layer` testai nedengia, jo netrinti, o perrašyti `layer` testu per `stage.plan`.
4. `scripts/refactor_acceptance.py`: patikra, kad `src/` nebėra `_legacy` ir `UNDERSTANDING`.
5. Docs: `ARCHITECTURE.md` legacy nuorodos; `DECISIONS.md` D-29 – viena „Consequences“ eilutė (N4a: legacy path and flag deleted), kitų neperrašant; `STATUS.md`, ROADMAP E8 – N4a atlikta; `POKALBIO_SUTARTIS.md` legacy nuorodos, jei yra.

## Nedaroma
`layer` kelio elgesio keitimų; lemų ir CI patikros, kad `decide/` neskaito teksto (N4b); `case_rule.py` teksto skaitymo (N3); promptų.

## Atlikta, kai
- [x] `src/` nebėra `_legacy` failų ir `UNDERSTANDING`; `refactor_acceptance.py` praeina (N4a PASS; M3 ir M4 krenta dėl senų komentarų failuose, kurių ši šaka neliečia)
- [x] `pytest` ir `ruff` žali; ataskaitoje – kiek testų pašalinta, kiek perrašyta ir kodėl; jokio nepadengto `layer` atvejo
- [x] eval ne prastesnis už bazę (T28: 161/162) – worktree'e eval negalima, sesija klausia Andriaus, kaip paleisti
- [x] docs atnaujinti tame pačiame PR; būsena `peržiūra`

## Sprendimai eigoje
- **Planas patvirtintas** (Andrius, 2026-12-14).
- **Našlaitės trinamos** (Andrius): `perceive/understand.py` `understand_ticket`, `understand_identity`; `perceive/slots.py` `mentions_other_street`; prompt'ai `sensors/ticket_reader.md`, `sensors/ident_reader.md` (turinys nekeistas, įrašas `PROMPTAI.md`). `ticket_reader_phone/hours.md` lieka – juos naudoja sujungtas suvokimas.
- **`versions.flags()` = pastovus `{"understanding": "layer"}`** (Andrius): nauji eval paleidimai lieka palyginami su ankstesniais layer paleidimais; `--understanding` ir `args.understanding` išimami.
- **`head.turn_head`** (tik testams) netenka `phone/hours` šakos, kuri kvietė `ticket_legacy.ticket_capture` net layer režime; ją naudoję testai perrašyti.
- **Tik-legacy testai, perrašyti į layer** (atvejis layer testais nepadengtas):
  - paslėptas numeris – `ticket/test_hidden_number.py` (2 testai, per `ticket.plan`);
  - grįžimas į sprendimą iš kontaktų klausimų – `diagnosis/test_technician_choice.py::test_back_to_the_fix_from_the_contact_questions`;
  - „paskambinsiu pats“ ir „Skambinkite po 17“ – `diagnosis/test_inform.py::TestTicketCallback` (2);
  - `keep_solving` – `understanding/test_answer_reading.py::test_demand_with_stop_words_keeps_the_dialogue` (dabar `understanding.rules.ticket.keep_solving`);
  - stale `turn.understanding` ir klausimas kontaktų metu – `understanding/test_understand.py::TestTicketUnderstanding` (2);
  - modelio signalai identifikacijoje (taip prie pasiūlymo / pažymėtos dalies / gatvės pasirinkimo, klausimas, atsisveikinimas, vardas vietoj „taip“, atsisakymas, dalis tikrinama registre, be citatos atmetama, **patvirtinta dalis nepakeičiama**) – naujas `understanding_layer/test_ident_model_signals.py` (iš `identification/test_llm_signals.py` ir 3 `test_phase_owned.py` legacy testų).
- **Išmesti** (dengia layer testai arba tikrina tik legacy/jungiklį):
  - `understanding_layer/test_flag.py`, `observe/test_api.py::test_understanding_flag_is_on_the_page` – jungiklis ištrintas;
  - `identification/test_llm_signals.py` – perkeltas į `test_ident_model_signals.py`;
  - `test_golden_rules.py::test_the_legacy_adapter_reads_every_case` – layer analogai tame pačiame faile;
  - `test_answer_reading.py` `_yes_to_more` (2) – dengia `test_t26_replies`, golden IW03–05;
  - `test_perception.py::test_the_ticket_answer_comes_from_the_turns_reading` – tikrino legacy „antro kvietimo nėra“; reikšmę dengia `test_contact_dialogue`;
  - `TestTicketUnderstanding` 3 testai („Bet kada galima…“, „Stengiai tas…“, „po 17 valandos“ be modelio) – dengia `test_contact_dialogue`, `test_llm_contacts`, `test_ticket_matrix`.
- **Supaprastinta:** `mode`/`layer` fixture'ai ir `legacy` parametras pašalinti, `layer_on()` šakos ir legacy xfail'ai palikti tik layer šakai.
- **Perrašyti testai tikrina layer elgesį** (Andrius, variantas A). Trys perrašyti testai pirmu paleidimu krito, nes tikrino legacy elgesį:
  - paslėptas numeris ir „paskambinsiu pats“ tikrino žodžius per `ticket_stage_reply`/`scripted_words`; layer grąžina planą, tad tikrinama plano taisyklė ir frazės raktas (`ticket.phone_confirm`, `ticket.callback_close` + `callback_goodbye`);
  - modelio „taip“ su gatve prie adreso klausimo: legacy gatvę užrašydavo kaip išgirstą ir klausdavo namo, layer tokį „taip“ laiko neaiškiu, dalį išmeta ir adresą klausia iš naujo (`test_a_model_yes_with_a_part_is_not_taken`). Nieko nepatvirtinama abiem atvejais; layer elgesys nekeistas.
- **Palikta T31:** strict xfail `closing/test_closing_question.py::test_the_answer_after_a_fix["Taip, turiu dar klausimą"]` (legacy jį skaitė pagal klausimo žodžius, layer – ne).

## Rezultatas
- Commit'ai: `8137cc9` (užduotis), `8091225` (legacy kelio ir jungiklio šalinimas), `8ebd525` (peržiūros radiniai 2–5).
- pytest: 3914 passed, 13 skipped, 30 xfailed, 0 failed (prieš: 4266 / 28 / 32; skirtumas – legacy parametrizacija ir tik-legacy testai). `ruff check`, `ruff format --check` žali.
- `scripts/understanding_inventory.py`: `decide/` tekstą skaito 67 vietose (buvo 214), 62 iš jų `case_rule.py` (N3).
- Eval (Andrius, pagrindinis checkout ant `8ebd525`, 1 paleidimas): 54/54 scenarijų, 307/307 patikrų, 0 hard fail; `versions.flags` = `layer`. T28 bazė buvo 161/162 per 3 paleidimus.
- `/code-review high`: 6 radiniai. Ištaisyti 2–5; 1 (modelio „taip“ su gatve prie adreso klausimo – layer dalį išmeta) – T31 ar N4b klausimas; 6 (dashboard `ticket_reader` etiketė) palikta seniems logams.
- Sujungta: PR #206 (`449a166`).
- Liko: modelio „taip“ su gatve prie adreso klausimo (layer dalį išmeta) – T31 ar N4b; `refactor_acceptance.py` M3/M4 krenta dėl senų komentarų – maža atskira užduotis; dashboard `ticket_reader` etiketė palikta seniems logams.
- Retro: pamokos `docs/lessons.md` (2026-12-15).
