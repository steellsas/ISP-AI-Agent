# T38 – Balsas: atpažinimo limitas ir klaidos
Būsena: vykdoma · Šaka: claude/voice-asr-limits-de05b6 · Sutarties eilutė: 2.2.5, 2.3.5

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
- [ ] dirbtinai sukelta 429 klaida: klientas išgirsta atsakymą, žurnale yra kodas ir laukimas (testas);
- [ ] sujungto ėjimo testas su „49,98“ / „keturiasdešimt devyni“ neturi dvigubo teksto;
- [ ] gyvas skambutis (> 40 užklausų): nė vieno ASR laukimo > 2 s, arba žurnalas parodo tikrą priežastį;
- [ ] testai žali (`uv run pytest`), ruff švarus;
- [ ] eval: `--voice` rinkinys – leidžia Andrius;
- [ ] ARCHITECTURE.md, sutarties „[trūksta]“ žymos ir radinių būsenos atnaujintos tame pačiame PR.

## Sprendimai eigoje
- **Diagnozė (T37 žurnalai, 202 ASR užklausos).** 38 užklausos truko 6,4–7,1 s (beveik pastovu); su eile klientas
  laukė iki 35 s. `openai` klientas pats kartojo (2 kartai, `retry-after` iki 60 s) ir to nežurnalavo. Klaida baigdavosi
  `ErrorFrame`, o check-in tuo metu jau išjungtas – todėl tyla. `ASR_WHOLE_TURN` užklausų neprideda (po vieną VAD atkarpai),
  tik garso: 2066 s vietoj ~2020 s. Minutės limitas kaip šuolių priežastis – neįrodytas, tikrins naujas žurnalas.
- **Andrius, 2026-12-21:** laukimo riba 4 s nuo frazės pabaigos (netelpantis `retry-after` – nelaukiama); du atsiprašymai,
  trečią kartą pabaiga; pabaigoje identifikuotam klientui su neišspręstu gedimu – tiketas `nebaigtas` ir tai pasakoma;
  perklausymas lieka, pasenusios eilės užklausos praleidžiamos.
- **Andrius, 2026-12-21:** neišgirdęs agentas pasako, ką išgirdo ir ko dar trūksta; klientas kartoja tik trūkstamą dalį.
  Neišgirdus nieko – pakartojamas paskutinis agento klausimas. Tas pats principas suprastam, bet neaiškiam atsakymui –
  sutarties taisyklė su „[trūksta]“, atskira užduotis.

## Rezultatas
