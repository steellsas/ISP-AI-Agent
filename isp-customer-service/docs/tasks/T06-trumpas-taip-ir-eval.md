# T06 — Trumpas „taip“ ir eval lūkesčiai

**Būsena:** retro · **Šaka:** `fix/short-yes-and-eval` · **ROADMAP:** P1 (po projekto peržiūros 2026-11-26) · **Modelis:** Opus

## Tikslas
1. Trumpas „taip“ / „ne“ užfiksuojamas iš pirmo karto, net kai pasakytas agento sakinio gale.
2. Eval bazė be netikrų kritimų: D8d, D8e ir R4 praeina.

## Kodėl
Gyvame skambutyje (2026-11-27 15:43, `logs/sessions/20261127-154322-987926-0001/`) agentas paklausė
„Išgirdau — Tomas. Ar teisingai?“ (41,7–44,1 s). Andrius atsakė „taip“ 43,9–44,1 s (~0,2 s, agento
paskutinio skiemens metu). Įraše `call_caller_raw.wav` jis aiškiai girdisi, aido nėra, bet `call_timeline.jsonl`
neturi `vad_start` — žodis prarastas. Abu laukė ~5 s, kol Andrius pakartojo „taip“ (49,1–49,4 s); tada
agentas atsakė per 2,4 s, kaip ir po ilgų frazių. Su „taip, teisingai“ (> 0,5 s, po agento) problemos nėra.
Patvirtinimo klausimų („ar teisingai?“) daug, tad tai kartojasi kiekviename skambutyje.

T05 bazė (147/153): D8d ir D8e turi pasenusius lūkesčius (po #86), R4 krenta dėl `reply_len`
(variklio frazė 301 > 280). Kol jie krenta, kiekvienas eval rodo netikrus kritimus.

## Apimtis
- Daroma:
  1. **Diagnozė.** Nustatyti, kas atmetė pirmąjį „taip“: Silero VAD (`start_secs` 0,2 s numatytas,
     `confidence`, `min_volume`) ar `FinishThenDecideUserTurnStartStrategy` / `PacedHoldGate` agento sakinio gale
     (`chatbot_core/src/app/pipecat_call.py` ~1208). Įrodyti atkuriant iš įrašo arba testu.
  2. **Pataisa** pagal diagnozę. Parametrai per aplinkos kintamuosius (kaip `VAD_STOP_SECS`). Agento aidas
     ir barge-in apsauga neturi pablogėti: aidas nepriimamas kaip kliento žodis.
  3. Testas trumpam „taip“ / „ne“: agento sakinio gale ir po jo, plius tolesnis ėjimas.
  4. **Eval:** atnaujinti D8d ir D8e lūkesčius; sutrumpinti R4 variklio frazę YAML'e (ne Python'e).
     `--only` paleidimai pigūs; pilnas eval tik su Andriaus leidimu.
- Nedaroma: `diagnosis.evidence_conflict_clarify` (T07), ASR modelio keitimas, smart-turn `stop_secs`.

## Atlikta, kai
- [x] diagnozė su įrodymu užrašyta „Sprendimai eigoje“
- [x] trumpo „taip“ / „ne“ testas praeina
- [ ] gyvas skambutis: 3 trumpi „taip“ iš eilės užfiksuoti iš pirmo karto (tikrina Andrius; `docs/testing/GYVI_SKAMBUCIAI_T06_T07.md`)
- [x] D8d, D8e, R4 praeina 3/3 (`--only`, Andrius paleido po merge — visi `STABLE`)
- [x] testai žali (`uv run pytest`), ruff švarus
- [x] STATUS.md (D7) atnaujintas; prompt'o ar frazės pakeitimas — `docs/review/PROMPTAI.md`

## Sprendimai eigoje
**Diagnozė (įrodyta atkūrimu).** `call_caller_raw.wav` perleistas per tą patį `SileroVADAnalyzer`
(Pipecat 1.12, 32 ms kadrai). Numatyti parametrai (`start_secs` 0,2, `min_volume` 0,6, `confidence` 0,7)
atkuria gyvą skambutį: startai 37,42 ir 49,49 s (gyvai 37,46 ir 49,48), ties 44 s — nieko.
44,08–44,21 s Silero `confidence` 0,62–0,88 (balsas aiškus), bet garsumas — BS.1770 per 400 ms langą su
glodinimu — 0,6 pasiekia tik 44,18 s (kyla ~160 ms). Abi sąlygos galiojo 2 kadrus, o startui reikia 6 iš
eilės → `STARTING → QUIET`. Antrasis „taip“ (49,2–49,5 s) praėjo ties pačia riba, 6-u kadru. Tai ne
`FinishThenDecideUserTurnStartStrategy` / `PacedHoldGate`: VAD starto nebuvo, tad strategija nieko negavo.

**Parametrų perrinkimas, 8 naršyklės skambučiai** (startai / nauji palyginus su gyvais / iš jų agentui kalbant):
numatyti 161/7/1 · `start 0,1 + vol 0,4` 176/11/6 · `start 0,1 + vol 0,3` tas pats · `start 0,15 + vol 0,4`
167/9/2 (44 s „taip“ **nepagauna**) · `confidence 0,5 + start 0,1` 177/14/3. Vienas iš 6 „agentui kalbant“
yra pats 44,2 s „taip“, kiti 5 — trumpi (0,2–0,3 s) garsai kliento kanale, ne agento aidas (naršyklės AEC).
Su `BARGE_IN=0` (numatyta) segmentas, prasidėjęs ir pasibaigęs agentui kalbant, ir dabar atmetamas arba
laikomas (`EngineSTT`), tad ėjimo jie nepradeda; kaina — papildomas ASR kvietimas.

**Sprendimas (Andrius pritarė planui):** `VAD_START_SECS` 0,1 ir `VAD_MIN_VOLUME` 0,4 (aplinkos kintamieji,
dashboard'e `runtime_config`), `confidence` lieka 0,7 — jis skiria balsą nuo triukšmo. Aido ir barge-in
logika nekeista. Testui į repo įdėta 1,2 s įrašo iškarpa `tests/voice/fixtures/short_yes.wav` (Andrius pritarė).

**Telefono linija (peržiūros radinys 1).** Tie patys įrašai perleisti per seną ir naują VAD, naujos
atkarpos (nepersidengiančios su senomis) nusiųstos į ASR. Telefonas (28 skambučiai): 46 naujos, iš jų 24
pavienės (agentas tyli, klientas po jų nekalba). Pagal tekstą ~10 tikrų žodžių („Taip.“ ×6, „Teišk.“ /
„Teis.“ = „teisingai“, „Dėkui.“, „Dabar.“) ir ~13 fantomų („Herbdyk.“, „Geriausias.“…). Naršyklė (17):
15 pavienių, ~9 tikri, ~5 fantomai. `is_asr_noise` atmetė 1 iš 75. Variklio bandymas su fantomais
(pasisveikinimas, „ar galite prieiti“, lemputės, žinia apie skolą): žingsnis nepajuda, veiksmo nėra.
**Sprendimas (Andrius):** nauji parametrai ir telefono linijai, plius apsaugos: Whisper sakinys
„Atsiprašau, kad … koment…“ (3 kartai, nė vieno tarp 1735 įrašytų kliento ėjimų) — `is_asr_noise`;
„teis“ / „teiš“ vardo patikrinime = „taip“ (kitaip „Teišk.“ taptų vardu, kaip #85). Adreso patikrinimas
neaiškų atsakymą jau perklausia. Variklio taisyklė „neaiškus atsakymas → fiksuotas perklausimas“ —
siūloma atskira užduotis.

**Eval:** D8d ir D8e `reply_any` „per minutę“ → „pabandome kartu“ (dabartinė `case.phone_work_offer` frazė).
R4: `identification.debt_offer_claim` 301 → 228 simb. (Andrius pasirinko „Atsakingas asmuo jį paieškos…“),
įrašyta `docs/review/PROMPTAI.md`. Eval `--only` šakos kodui Andrius paleidžia pats.

## Rezultatas
Šaka `fix/short-yes-and-eval`: `e6eb887` būsena · `870aa45` VAD 0,1 / 0,4, trumpo „taip“ testai, D8d/D8e
lūkesčiai, R4 frazė 228 simb. · `56fcb20` peržiūros pataisos (3–6) · `829c1f1` telefono linijos apsaugos
(`is_asr_noise` „Atsiprašau, kad … koment…“, „Teišk.“ / „Teis.“ vardo patikrinime = taip) · retro.
`/code-review high`: 8 radiniai — 1, 3–6 pataisyti; 2 (VAD pabaigos delsa), 7 (D8d/R4 replikos vienu ėjimu
pasislinkusios), 8 (bloga `VAD_*` reikšmė nutraukia `build_call`) praleisti. Testai žali, ruff švarus.

Įvykdyta: diagnozė su įrodymu, trumpo „taip“ / „ne“ testai, testai ir ruff, PROMPTAI.md, STATUS D7.
Laukia Andriaus: D8d, D8e, R4 `--only --runs 3`; gyvas skambutis su 3 trumpais „taip“ (geriausia telefonu;
kartu pažiūrėti VAD pabaigos delsą).
Siūlymai Patarėjui: variklio taisyklė „neaiškus atsakymas → fiksuotas perklausimas“; D8d/R4 replikų
poslinkis; `VAD_*` reikšmės patikra; pre-commit hook'as istoriniams komentarams (datos, „(T0x)“).
