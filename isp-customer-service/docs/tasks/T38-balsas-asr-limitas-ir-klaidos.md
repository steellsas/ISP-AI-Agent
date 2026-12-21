# T38 – Balsas: atpažinimo limitas ir klaidos
Būsena: planuojama · Šaka: fix/voice-asr-limits · Sutarties eilutė: 2.2.5, 2.3.5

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

## Rezultatas
