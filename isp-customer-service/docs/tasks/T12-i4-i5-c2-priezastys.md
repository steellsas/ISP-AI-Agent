# T12 — I4, I5 ir C2 kritimų priežastys

**Būsena:** vykdoma · **Šaka:** `docs/investigate-i4-i5-c2` · **ROADMAP:** P1

## Tikslas
Žinoti, kodėl su `PHASE_OWNED=identify` krenta eval scenarijai I4, I5 ir C2, ir turėti taisymo variantus su rekomendacija.

## Kodėl
Architektūros punktas M2. Eval su vėliava po #162: 50/54 (krito S4b, I4, I5, C2); be vėliavos 51/52 (krito tik S4b). S4b krenta abiem keliais. Be priežasčių M3 (eval abiem keliais `--runs 3` ir sprendimas dėl vėliavos pagal nutylėjimą) neturi prasmės.

## Apimtis
- Daroma:
  1. Stenogramos ir trace iš `logs/eval/` (paleidimas su vėliava po #162; `history.jsonl` padės rasti paleidimą) ir scenarijų apibrėžimai `chatbot_core/src/agent/eval/`.
  2. Kiekvienam scenarijui: ko tikėtasi / kas įvyko / kokia taisyklė veikė (`identify.*` su vėliava, `identification.*` be jos) / priežasties tipas (kodas, scenarijaus lūkestis, LLM atsitiktinumas).
  3. Pakartotinai `--only ID` leisti tik su Andriaus leidimu (eval kainuoja; worktree neturi `.env` – paklausk, kaip leisti).
  4. Išvados su taisymo variantais ir rekomendacija – užduoties faile.
- Nedaroma: kodo taisymai (atskira užduotis po Andriaus sprendimo), S4b (atskirai, nebent priežastis bendra – tada tik pažymėk).

## Atlikta, kai
- [ ] kiekvienas scenarijus turi priežastį su įrodymu (logo eilutė + taisyklė) arba „neatsekta“ ir ko trūksta
- [ ] variantai su rekomendacija kiekvienam
- [ ] STATUS.md pataisa, jei radiniai keičia rizikas

## Sprendimai eigoje
(sesija čia užrašo, ką aptarėme ir nusprendėme)

## Rezultatas
(commit'ai, compare URL, kas liko)
