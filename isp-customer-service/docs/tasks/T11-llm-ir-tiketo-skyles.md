# T11 — LLM ir tiketo skylės

**Būsena:** vykdoma · **Šaka:** `fix/llm-holes-ticket-reason` · **ROADMAP:** P1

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
- [ ] testai visoms 5 vietoms ir ėjimui po jų
- [ ] testai žali (`uv run pytest`), ruff švarus
- [ ] eval su vėliava: identify ir ticket scenarijai `--runs 3` ne blogiau (leidžia Andrius – paklausk, kaip matuoti šakos kodą)
- [ ] STATUS.md / docs atnaujinti

## Sprendimai eigoje
(sesija čia užrašo, ką aptarėme ir nusprendėme)

## Rezultatas
(commit'ai, compare URL, kas liko)
