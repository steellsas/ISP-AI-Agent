# T08 — Balso įvesties vientisumas

**Būsena:** planuojama · **Šaka:** `fix/voice-input-integrity` · **ROADMAP:** P1 (po gyvų skambučių 2026-11-30) · **Modelis:** Opus

## Tikslas
Agentas girdi tai, ką klientas pasakė, ir nieko daugiau: trumpas „taip“ telefone nedingsta, agento paties
sakiniai netampa kliento žodžiais, vienas atsakymas lieka vienu ėjimu.

## Kodėl
Gyvi skambučiai 2026-11-30 (`logs/sessions/20261130-151147-034767-0001`, `20261130-151600-115033-0002`,
telefono linija; radiniai #101–#104 `docs/demo/DERINIMO_RADINIAI.md`):
- telefone trumpas „taip“ (RMS ~800, naršyklėje ~3600) nepaleido VAD — po 12 s „Ar mane girdite?“ (S2 ✗);
- Whisper prie 0,3 s triukšmo (RMS ~180) grąžino agento sakinį „Paskutinis mokėjimas gautas birželio 5 d.
  Apmokėjus…“ — jis susiliejo su „Aš mokėjau“, ir tikete atsirado „Kliento teiginys: mokėjo birželio 5 d., 39 €“;
  194 s — vėl agento sakinys kaip kliento ėjimas. Priežastis: `compose_prompt` (`adapters/asr/lt_text.py`)
  įdeda agento klausimą į Whisper prompt'ą, o tylą Whisper užpildo prompt'u;
- „penki“ girdėta kaip „Pink“, „Tenki“, „Thank you“;
- vienas atsakymas suskilo į ~5 segmentus, agentas atsakė į kiekvieną, atsakymai išsakyti vienas po kito
  (81,9 s ir 114,7 s), skolos pasiūlymas pakartotas;
- „Taip, būtent.“ (115 s) atmestas kaip `over_agent` — klientui teko kartoti.

## Apimtis
- Daroma:
  1. Whisper prompt'as be agento sakinio: lieka domeno žodynas ir laukiami atsakymo žodžiai.
  2. Fantomų filtras: atmesti transkriptą, kuris sutampa su agento tekstu (paskutiniais sakiniais) arba turi
     per daug žodžių segmento trukmei; „Thank you“ ir panašūs — triukšmo žymekliai (`is_asr_noise`).
  3. VAD parametrai kiekvienai linijai atskirai (naršyklė / telefonas). Telefono reikšmės parenkamos iš abiejų
     `call_caller_raw.wav` (8 kHz) ir užrašomos su matavimais „Sprendimai eigoje“.
  4. Tyla po taip/ne klausimo (~5 s) → tas pats klausimas dar kartą, ne „Ar mane girdite?“.
  5. Atėjus naujam kliento ėjimui, eilėje laukiantis senas agento atsakymas atšaukiamas.
  6. Ėjimo surinkimas: arti vienas kito esantys segmentai (ir pradėtas sakinys) sujungiami į vieną ėjimą.
  7. Aiškus „taip“ / „ne“ agentui kalbant priimamas, kai atviras taip/ne klausimas (kitais atvejais `over_agent`
     lieka kaip yra).
  8. Regresijos fixture'ai iš abiejų skambučių garso / laiko juostos.
- Nedaroma: variklio taisyklės, identifikacija (T09), LLM prompt'ai, žodyno taisymai supratimui (T09).

## Atlikta, kai
- [ ] fixture'ai praeina: fantomas iš agento sakinio atmestas; skilęs atsakymas — vienas ėjimas, vienas
      atsakymas; telefono „taip“ paleidžia VAD; „taip“ agentui kalbant priimamas
- [ ] tikete nebėra agento sakinio kaip kliento teiginio (skolos scenarijus)
- [ ] testai žali (`uv run pytest`), ruff švarus
- [ ] eval: `D8d`, `D8e`, `R4` `--voice` 3/3 (paleidžia Andrius)
- [ ] gyvai: `docs/testing/GYVI_SKAMBUCIAI_T06_T07.md` S2 ir S4 ✓
- [ ] radiniai #101–#104 pažymėti, STATUS.md atnaujintas

## Sprendimai eigoje
(sesija čia užrašo, ką aptarėme ir nusprendėme)

## Rezultatas
(commit'ai, compare URL, kas liko)
