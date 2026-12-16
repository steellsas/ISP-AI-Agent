# T35 – Balso užduotis: ėjimo perdarymas, skilimas ir delsa
Būsena: peržiūra · Šaka: claude/voice-turn-rewind-205562 · Sutarties eilutė: 2.3.5
Būsena: retro · Šaka: claude/voice-turn-rewind-205562 · Sutarties eilutė: 2.3.5

## Kodėl
Telefono linijoje agentas kartoja jau pasakytą atsakymą (#119: 37 `replaces`; #128: 31), o pavėlavusi antra ASR dalis atkeliauja į jau uždarytą ėjimą (#124). Delsa sumažėjo (p50 1,6 s, p90 3,1 s), bet dar yra ėjimų, kurie trunka ilgiau nei 4 s (maksimaliai 12 s).

## Daroma (du etapai)
1. Diagnozė iš T27 skambučių žurnalų (`isp-customer-service/logs/`, pagrindiniame checkout'e; failų vardai minimi `docs/demo/DERINIMO_RADINIAI.md` eilutėse 119, 124, 128):
   - kada vyksta rewind ir kodėl ankstesnis atsakymas pakartojamas;
   - kas įvyko #124 atveju („Ne, Tomas.“ + „Ne, Tomas, mano vardas.“ su `replaces 0`);
   - kur susidaro ilgesnė nei 4 s delsa (ASR, LLM ar TTS).
   Rezultatą parodyk Andriui kartu su pataisymų planu ir LAUK pritarimo.
2. Pataisymai: po rewind'o nekartoti to, kas jau išgirsta; vėluojančią to paties sakinio dalį sujungti su ankstesne, o ne laikyti nauju ėjimu; delsos priežastis taisyti tik tas, kurios pigios, o kitas užrašyti kaip skolą.

## Nedaroma
Variklio taisyklės ir supratimo sluoksnis (#124 atsakymo rūšis jau sutvarkyta T31), promptai, ASR ar TTS tiekėjo keitimas.

## Atlikta, kai
- [ ] testai: rewind nekartoja atsakymo; vėluojanti dalis sujungiama su ankstesne;
- [ ] delsos ataskaita (p50/p90 ir >4 s priežastys) įrašyta į STATUS.md arba ARCHITECTURE.md;
- [ ] pytest ir ruff žali; `--voice` eval paleidžia Andrius;
- [ ] tikras patikrinimas bus kitame gyvame rate (#119 ir #128 lieka atviri, kol jis neįvyks).

## Sprendimai eigoje
- **Diagnozė (17 T27 skambučių).** 81 `replaces` → 60 rewind'ų; iš 66 nukirptų atsakymų girdėtas
  tik vienas (`…0001`: „Malonu, Tom—" 0,76 s). Rewind'as kainuoja daugiausia delsą, o ne pakartotą
  sakinį. #124: „Ne, Tomas." paimtas per agentą, tęsinys po 0,4 s pažymėtas „per agentą",
  laikytas 19 s ir perskaitytas kaip atsakymas į vėlesnį klausimą. Delsa (`asr.end → agent_start`):
  12-10 p50 2,0 / p90 4,8 s, 12-11 p50 1,6 / p90 3,4 s; 15 atsakymų > 4 s (priežastys
  ARCHITECTURE §12). Andrius planui pritarė 2026-12-16.
- **P1.** Atsakymas, paimtas per agentą, uždaro ėjimą kaip Smart Turn (`_close_answer_turn`).
  Tęsinys per `TURN_JOIN_SECS` prijungiamas esamu keliu (whole-turn, `replaces=1`, rewind).
  Aggregator'ius `_sent` ima iš `HeldWordsFrame(answers=True)`.
- **P2.** `PacedHoldGate.hold_new_reply`: kol girdimas prijungtas gabalas, dar nepradėto atsakymo
  garsas laukia (3 s nuo paskutinio VAD įvykio, pratęsiama). Atleidžia variklis, kai ėjimas ateina
  (po `_drop_if_stale`), STT, kai gabalas atmestas, arba laikas. Po atsakymo per agentą variklis
  neatleidžia, nes klientas gali tęsti.
- **P3.** Laikomi žodžiai, kai klientas jau kalba, tampa to ėjimo pradžia (`_prefix`).
- **L1.** `_between_turns` vykdomas atskira užduotimi; kitas `_reply` jos nelaukia. Analitikas ir
  telemetrija rašo tik į inbox; telemetrijos patikra dirba su būsenos kopija.
- **Peržiūra (`/code-review high`, 8 radiniai, Andrius: taisyti visus).**
  - Sulaikytas atsakymas nėra kalba: `gate.busy` jo nelaiko, todėl kliento gabalai tuo metu nėra
    „per agentą".
  - Atsakymas, kurio ėjimas dar neprasidėjo, sujungiamas su kitu ateinančiu ėjimu
    (`EngineProcessor._start_reply`, `reply_merged`); jo rewind'o žodžiai keliauja kartu.
  - Darbo tarp ėjimų įvykiai žymimi `background=True` (`_BackgroundTracer`), todėl
    `build_turn_summary` jų neskaičiuoja kito ėjimo suvestinėje.
  - Retro prijungimas neima gabalo, pasakyto visiškai per agentą („mhm").
  - Sulaikymą atleidžia ir prijungtas gabalas be naujų žodžių; kiekvienas prijungto ėjimo gabalas
    pratęsia sulaikymą.
  - Prijungimo langas skaičiuojamas nuo atsakymo balso pabaigos.
  - Testai: laiko tikrinimas pakeistas įvykiu, docstring'ai be incidentų nuorodų.
- **L2.** `rt.cancel.clear()` perkeltas į `AgentSession._graph_input` (ėjimo pradžia);
  `stream_reply` atšauktame ėjime modelio nekviečia.
- **Skola:** LLM uodegos (timeout + fallback), nenutraukiamas nukirpto ėjimo perception, retesni
  skilimai (Smart Turn / VAD), `pipecat_latency` matavimo artefaktai.

## Rezultatas
- Šaka: 4 commit'ai (užduotis; pataisymai; peržiūros pataisos `d4b49f5`; `develop` sujungimas).
- `/code-review high`: 8 radiniai (5 svarbūs, 3 smulkūs), visi sutvarkyti.
- Testai: 26 `tests/voice/test_turn_rewind.py` (nauji krenta su senu kodu); pilnas pytest
  4006 passed; ruff švarus.
- `--voice` eval (Andrius, 2026-12-16, šakos kodas su `develop`): 54 scenarijai, 307/307 patikrų,
  0 netikėtų nesėkmių.
- Atvira: #119 ir #128 lieka atviri iki kito gyvo rato; delsos skola — ARCHITECTURE §12.
- Retro (2026-12-16): PR #211 sujungtas; pamokos `docs/lessons.md`; balso būsenų uždarymo
  taisyklė perkelta į ISP CLAUDE.md (Design rules).
