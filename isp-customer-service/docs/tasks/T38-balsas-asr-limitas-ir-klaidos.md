# T38 – Balsas: atpažinimo limitas ir klaidos
Būsena: retro · Šaka: claude/voice-asr-limits-de05b6 · Sutarties eilutė: 2.2.5, 2.3.5

## Tikslas
Kalbos atpažinimas (ASR) nestabdo pokalbio: klaida matoma žurnale, o klientas negirdi tylos.

## Kodėl
Radiniai #135, #146, #159. Groq limitas (100 užklausų per parą) nutraukė D6; prieš tai ASR atsakymas šokteldavo nuo 0,4 iki ~6,5 s.
Tikėtina šuolių priežastis – minutės limitas, kurį `openai` klientas tyliai palaukia, bet žurnale to nematyti.
Priežastys ir skambučių ID: [GYVI_SKAMBUCIAI_DEMO.md](../testing/GYVI_SKAMBUCIAI_DEMO.md); planas ir eilė: [T37_TAISYMU_PLANAS.md](../testing/T37_TAISYMU_PLANAS.md).

## Apimtis
**Daroma**
1. ASR klaidos ir kartojimai žurnale: HTTP kodas, bandymų skaičius, laukimo laikas (`adapters/asr/groq_asr.py`, `EngineSTT`).
2. ASR laukimo riba ir elgesys jai pasibaigus: „Atsiprašau, blogai girdžiu…“; pakartotinai nepavykus – sąžininga pabaiga.
   Laukimo būsenos uždarymas kiekviename kelyje (ISP CLAUDE.md, „A voice state that waits“).
3. Sujungto ėjimo tekstas nedubliuojamas, kai Whisper tą patį kartą rašo skaitmenimis, kitą – žodžiais (T35 kelias).
4. Pamatuoti, kiek užklausų sukuria viso ėjimo perklausymas (`ASR_WHOLE_TURN`), ir pasiūlyti, ar mažinti.

**Nedaroma:** ASR tiekėjo keitimas, vietinis modelis, pertraukimai (#156), laukimo garsas (#157).

**Prielaida:** Andrius įjungia mokamą Groq planą; limitai patikrinami konsolėje.

## Atlikta, kai
- [x] dirbtinai sukelta 429 klaida: klientas išgirsta atsakymą, žurnale yra kodas ir laukimas (testas);
- [x] sujungto ėjimo testas su „49,98“ / „keturiasdešimt devyni“ neturi dvigubo teksto;
- [ ] gyvas skambutis (> 40 užklausų): nė vieno ASR laukimo > 2 s, arba žurnalas parodo tikrą priežastį – mokamas Groq planas įjungtas 2026-12-22, patikrinama kitame gyvame rate;
- [x] testai žali (`uv run pytest`), ruff švarus;
- [ ] eval: `--voice` rinkinys – leidžia Andrius; kol kas neleidžiamas (Andrius, 2026-12-22);
- [x] ARCHITECTURE.md, sutarties „[trūksta]“ žymos ir radinių būsenos atnaujintos tame pačiame PR.

## Sprendimai eigoje
- **Diagnozė (T37 žurnalai, 202 ASR užklausos).** 38 užklausos truko 6,4–7,1 s (beveik pastovu); su eile klientas
  laukė iki 35 s. `openai` klientas pats kartojo (2 kartai, `retry-after` iki 60 s) ir to nežurnalavo. Klaida baigdavosi
  `ErrorFrame`, o check-in tuo metu jau išjungtas – todėl tyla. `ASR_WHOLE_TURN` užklausų neprideda (po vieną VAD atkarpai),
  tik garso: 2066 s vietoj ~2020 s. Minutės limitas kaip šuolių priežastis – neįrodytas, tikrins naujas žurnalas.
- **Andrius, 2026-12-21:** laukimo riba 4 s nuo frazės pabaigos (netelpantis `retry-after` – nelaukiama); du atsiprašymai,
  trečią kartą pabaiga; pabaigoje identifikuotam klientui su neišspręstu gedimu – tiketas `nebaigtas` ir tai pasakoma;
  perklausymas lieka, pasenusios eilės užklausos praleidžiamos.
- **Andrius, 2026-12-21:** neišgirdęs agentas pasako, ką išgirdo ir ko dar trūksta; klientas kartoja tik trūkstamą dalį.
- **Padaryta.** Riba ir kartojimai – adapteryje (`max_retries=0`, savas ciklas, `asr_wait_max_s` 4, `asr_attempt_timeout_s` 2,5);
  kiekviena užklausa įvykyje `asr`, nepavykusi – `asr_error`, matoma ir `.txt` išklotinėje. Klientui laukiant – `HearingLostFrame`:
  išgirsta dalis pasakoma ir tampa kito ėjimo pradžia (po 5 s tylos eina viena), nieko neišgirdus kartojamas paskutinis klausimas;
  trečią kartą `AgentSession.close_on_lost_hearing` (tiketas per bendrą `settle_cut_call`, priežastis `nebaigtas`, aprašyme
  `not_heard`). Pasenusi eilės atkarpa nesiunčiama (`asr_skipped`). Vėlyvas tekstas ėjimui, kurį pipecat uždarė tuščią, eina iškart.
- **#135 priežastys (D1 žurnalas).** Antras perklausymas įrašydavo visą tekstą, kai agregatorius jau laikė uodegą; `_sent`
  prisimindavo tik uodegą, todėl kitas perklausymas grįždavo nuo vidurio („18. sumokėjau…“); atšaukus ėjimą senas tekstas
  būdavo pridedamas prieš naują. Dabar uodega skaičiuojama nuo viso išsiųsto ėjimo, variklis atšaukimo metu skaito naujausią
  viso ėjimo tekstą (`WholeTurnTextFrame`), o skaičius skaitmenimis ir žodžiais `new_tail` laiko vienu žodžiu.
- **`ASR_WHOLE_TURN` (4 punktas):** palikti. Užklausų neprideda, tik +2 % garso; eilėje laukiančių atkarpų praleidimas sutaupo
  likusias (T37 žurnaluose – 6 iš 202). Mažinti siūlau tik tada, jei mokamame plane garso sekundžių limitas pasirodys artimas.
- **Lieka atvira:** gyvas skambutis (> 40 užklausų) po mokamo plano; #146 priežastis (minutės limitas ar Groq lėtumas) paaiškės
  iš naujo žurnalo. Bendra taisyklė „pasako, ką suprato ir ko trūksta“ variklio „Nesupratau…“ frazėms – atskira užduotis.
  Neišgirdus nieko – pakartojamas paskutinis agento klausimas. Tas pats principas suprastam, bet neaiškiam atsakymui –
  sutarties taisyklė su „[trūksta]“, atskira užduotis.

## Rezultatas

- ASR riba ir žurnalas: savi kartojimai per 4 s nuo frazės pabaigos (eilė įskaičiuota, bent viena užklausa), kiekviena užklausa įvykyje `asr`, nepavykusi – `asr_error` (#159).
- Klientas negirdi tylos: išgirsta dalis pasakoma ir prašoma tik pabaigos, nieko neišgirdus kartojamas paskutinis klausimas, trečią kartą iš eilės – pabaiga ir tiketas `nebaigtas`.
- Sujungtas ėjimas skaitomas vieną kartą (#135); pasenusios eilės atkarpos nesiunčiamos. `ASR_WHOLE_TURN` paliktas: užklausų neprideda, tik ~2 % garso.
- `/code-review high`: 7 svarbūs radiniai, visi pataisyti atskirais commit'ais su testais. Testai: 4439 + 33 `llm` (atskirai) praėjo; krito tik dviguba T36 eilutė README (sutvarkyta retro šakoje).
- Sujungta PR #224 prieš eval'ą; būsena ir rezultatas įrašyti retro šakoje. Retro 2026-12-22 (bendra su T37 ir T41).
- Liko: `--voice` eval; gyvas skambutis su mokamu planu; #146 priežastis (minutės limitas ar Groq lėtumas) – iš naujo žurnalo; taisyklė „pasako, ką suprato ir ko trūksta“ variklio „Nesupratau…“ frazėms – atskira užduotis.
