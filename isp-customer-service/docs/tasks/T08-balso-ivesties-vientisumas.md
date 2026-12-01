# T08 — Balso įvesties vientisumas

**Būsena:** retro · **Šaka:** `fix/voice-input-integrity` · **ROADMAP:** P1 (po gyvų skambučių 2026-11-30) · **Modelis:** Opus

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
- [x] fixture'ai praeina: fantomas iš agento sakinio atmestas; skilęs atsakymas — vienas ėjimas, vienas
      atsakymas; telefono „taip“ paleidžia VAD; „taip“ agentui kalbant priimamas
- [x] tikete nebėra agento sakinio kaip kliento teiginio (skolos scenarijus)
- [x] testai žali (`uv run pytest`), ruff švarus
- [x] eval: `D8d`, `D8e`, `R4` `--voice` 3/3 (paleidžia Andrius)
- [x] gyvai: `docs/testing/GYVI_SKAMBUCIAI_T06_T07.md` S2 ir S4 ✓
- [x] radiniai #101–#104 pažymėti, STATUS.md atnaujintas

## Sprendimai eigoje
Planas patvirtintas 2026-11-30. Matavimai — iš abiejų skambučių `call_caller_raw.wav` / `call_timeline.jsonl` ir
visų `logs/sessions` įrašų.

**Priežastys (rasta įrašuose)**
- Fantomas 68,2 s: `asr_context()` = `Klausimas: ` + **visas** agento atsakymas su teiginiais; `is_prompt_echo` jo
  nepagavo, nes tekste skaitmuo („5 d.“). 10 žodžių per 0,40 s VAD balso. 194 s (0001): 14 žodžių per 0,48 s.
- „Klausimas.“ (0002 93 s, 0001 176 s) kaip kliento ėjimas — Whisper nukopijavo prompt'o žymę `Klausimas:`.
- Telefono „taip“ 33,0 s: Silero offline — garsus tik ~0,12 s (RMS 1450 → 5; tikėtina naršyklės echo slopintuvas,
  agentas kalbėjo iki 33,30 s). conf ≥ 0,7 ir garsumas ≥ 0,4 sutapo 2 kadrus iš 3 reikalingų.
- Du atsakymai iš eilės (81,9 s, 114,7 s): naujas ėjimas atėjo, kai senas atsakymas dar negrojo / ką tik prasidėjo,
  `_reply` jį grojo po senojo. „Taip, būtent.“ (115 s) laukė, kol baigsis 6 s pasenęs atsakymas; jo klausimas
  („Atsiprašau, noriu įsitikinti — ar …?“) nelaikytas taip/ne.

**Sprendimai**
1. Prompt'as (`prompt_words`): domeno tekstas + vardas + paskutinio klausiamojo sakinio žodžiai (≥ 4 raidės, be
   skaitmenų) sąrašu, be žymių. Agento teiginiai ir „Klausimas“ nebepatenka. „Taip / Ne“ sąmoningai nededami —
   nukopijuotas „Taip“ būtų pavojingesnis už nukopijuotą teiginį. `session.asr_context()` nekeistas (T09 sritis).
2. Fantomų filtras (`agent_phantom`), kalibruota ant 2088 ASR rezultatų / 668 segmentų su VAD laiku:
   - agento tekstas (paskutiniai 2 atsakymai + dabartinis): bendra seka ≥ 6 žodžiai ir ≥ 80 % transkripto. Pagauna 6
     agento sakinius, nė vieno tikro atsakymo (klientai kartoja 3–5 klausimo žodžius: „Tiks numeris, iš kurio skambinu.“);
   - greitis: ≥ 5 žodžiai ir > 16 ž/s VAD balso. Fantomai ≥ 20,9 ž/s, tikra kalba ≤ 14,6 ž/s. Pagauna 3.
   - `is_asr_noise`: „thank you“, „thanks“; vien inicialai („Dr. D. D.“, „M. M.“, „A. A.“) — triukšmas, bet ne kai
     yra trumpas atsakymo žodis („Ne, ne S. S.“). Įrašuose taip pažymėta 20 naujų rezultatų, visi triukšmas.
3. VAD: naršyklė be pakeitimų (0,1 s / 0,4); telefonas — `VAD_PHONE_START_SECS 0.1`, `VAD_PHONE_MIN_VOLUME 0.3`
   (dashboard'e redaguojami). Offline: 0,3 prideda tik „taip“ 33,2 s (0002) ir vieną trumpą garsą 160,1 s (0001);
   0,25 / 0,2 / start 0,064 nieko daugiau neprideda. Fixture'as perpjautas VAD 32 ms kadrų tinklelyje (32,384 s), kaip
   gyvame takelyje — kitaip lygiavimas pakeičia rezultatą (riba siaura).
4. Tyla po taip/ne klausimo: po `voice_repeat_yes_no_s` (5 s, `limits.yaml`) kartojamas klausimo sakinys (trumpas —
   su ankstesniu sakiniu); vieną kartą, toliau — įprastas „Ar mane girdite?“.
5. Pasenęs atsakymas = jo garsas dar negrojo arba prasidėjo po to, kai klientas pradėjo naują ėjimą
   (`CallerClock`). Tada atsakymas nutraukiamas (kaip pertraukimas), vartai išmeta jo garsą ir tai, ką TTS dar
   pagamins (pagal TTS `context_id`); nieko negirdėjus — `rewind_cut_turn` sujungia ėjimus. Pipecat viso
   pipeline'o pertraukimas nenaudojamas: grįžęs `InterruptionFrame` nutrauktų jau naują atsakymą.
   Kaina: naujas atsakymas laukia, kol TTS baigs seną (Piper — sakinio laikas).
6. Ėjimo surinkimas: klientas prabyla ≤ 2 s po ėjimo pabaigos, kol agentas dar nepradėjo atsakyti → segmentas
   transkribuojamas su ankstesnio ėjimo garsu (`turn_join`), agregatorius perduoda tik naujus žodžius. Vėlyva ėjimo
   uodega (atėjusi po ėjimo pabaigos, klientui tylint) iškart perduodama varikliui, užuot atidariusi kitą ėjimą.
7. „Taip“ / „ne“ agentui kalbant (tik be barge-in): ≤ 3 žodžiai, pirmas taip/ne/jo/nea, atviras taip/ne klausimas →
   agentas baigia frazę, žodžiai — atsakymas. Ne, kai klausimas pats turi tą žodį („… — taip?“: gali būti aidas).
   Taip/ne klausimas: jis ar viena jo dalis prasideda „ar“ (vienintelė — „ar banku, ar grynais?“ yra pasirinkimas),
   arba baigiasi „…, taip?“.

**Po `/code-review high` (Andrius: taisyti visus)**
- Agento teksto taisyklė skaičiuoja tik turinio žodžius (≥ 3 raidės, be skaitmenų): adreso pakartojimas („Dėl Tilžės
  g. 60, butas 3.“) nebeatmetamas; kalibracija ta pati (9 fantomai, 0 tikrų).
- Pasenęs atsakymas: `InterruptionFrame` siunčiamas tik žemyn iš variklio procesoriaus — TTS išmeta dar negarsintą
  tekstą, vartai ir išvestis — garsą; atsakymas nutraukiamas ir pranešamas vieną kartą (`_reply_cut`); garsas,
  grojęs iškart po ankstesnio (be `BotStartedSpeaking`), atpažįstamas iš vartų naujo TTS konteksto laiko.
- „Taip“ virš agento eina kaip `HeldWordsFrame(answers=True)`: atsakymo likutis nutraukiamas be rewind, ėjimas
  nelaukia Smart Turn.
- `CallerClock`: agentui pradėjus kalbėti ėjimas užsidaro, tad laikas neužsistovi.
- Vėlyva uodega iškart perduodama tik tada, kai agentas dar nepradėjo atsakyti.
- Whisper prompt'o pakeitimas įrašytas į `docs/review/PROMPTAI.md`.

**Liko patikrinti:** eval `D8d`, `D8e`, `R4` `--voice --runs 3` (Andrius); gyvai S2 ir S4. 5–7 p. liečia Pipecat frame'ų
laiką — testuota su netikrais vartais / sesija, gyvas skambutis būtinas.

## Rezultatas
- Commit'ai: `7113842` (būsena), `5620665` (įgyvendinimas), `00daa6e` (peržiūros radiniai).
- `/code-review high`: 7 svarbūs + 3 smulkūs radiniai, visi ištaisyti.
- Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...fix/voice-input-integrity
- PR #157 (T08) ir #159 (`fix/voice-reply-gaps`, `f9f7f93`) sujungti į `develop`.
- Eval `D8d`, `D8e`, `R4` `--voice --runs 3` — 3/3; gyvai S2 ir S4 (2026-12-01) ✓.
- Liko: gyvai patikrinti `fix/voice-reply-gaps` (S4 atsakymas dalimis — vienas atsakymas; „taip“ virš klausimo —
  be ilgos tylos); garsumo riba trumpiems transkriptams („Lietuvoje.“) — nauja užduotis per `/plan-task`.

## Po gyvų skambučių (`fix/voice-reply-gaps`)
Eval `D8d`, `D8e`, `R4` `--voice --runs 3` — 3/3. Gyvai `20261201-152333-…-0001` (S4) ir `…-152720-…-0002` (S2):
trumpas „taip“ išgirstas, fantomų nėra, „…30 dieną“ + „39 eurus“ — vienas ėjimas, „taip“ virš klausimo priimtas.
Rastos trys skylės, ištaisytos atskira šaka:
- **Trys atsakymai iš eilės (0001, 85–93 s).** Prijungtas gabalas naujų žodžių nedavė → Pipecat 1.12 tuščią ėjimą
  „atkuria“ (`empty_user_turn`: prideda savo pastabą ir vėl siunčia kontekstą), o `EngineProcessor` paėmė paskutinį
  kliento tekstą iš toliau ir atsakė į jį antrą kartą. Dabar `empty_user_turn=None`, o `_last_user_text` skaito tik
  naujausią pranešimą, jei jis kliento.
- **„grynais.“ — atskiras ėjimas.** Atėjo, kol variklis dar skaičiavo atsakymą; `_stale_reply` laikė pasenusiu tik
  atsakymą su tekstu. Dabar skaičiuojamas atsakymas (dar be teksto) — pasenęs: nutraukiamas, ėjimai sujungiami.
- **7 s tylos po „taip“ (0002, 34–41 s).** `finish_phrase` laukė visas 1,8 s, kai vartuose nebebuvo garso (būsena
  „finishing“ keičiasi tik ant kito kadro). Dabar, kai eilė tuščia, laukia tik kol išgros jau išsiųstas garsas.
- **„Lietuvoje.“ (0002, 82,4 s)** — Whisper išsigalvojimas iš tylaus garso (RMS iki 853, tikra kalba ≥ 2100); VAD
  jį praleidžia ir su 0,4, tad T08 VAD pakeitimas nekaltas. Garsumo riba trumpiems transkriptams — atskira užduotis
  (reikia kalibruoti per visus `logs/sessions`).
