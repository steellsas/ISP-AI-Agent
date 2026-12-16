# T34 – Smulkių pataisų paketas (T27 radiniai)
Būsena: vykdoma · Šaka: claude/small-fixes-t27-3c4122 · Sutarties eilutės: 3.2, 2.1 VALUE

## Kodėl
Po T31 identifikacijoje ir tikete liko penki gyvų skambučių radiniai, kai agentas neteisingai perskaito reikšmę. Visi jie yra vietiniai, kiekvienas viename skaitytuve.

## Daroma
| # | Atvejis | Kaip turi būti |
|---|---|---|
| #127 | „Net įsingai… Aš vardu esu Paulius.“ → „Net“ | vardas su vardo žymeniu („vardu esu X“, „mano vardas X“) turi pirmenybę prieš pirmą žodį |
| #132 | „PauLius“ → „Pau“ → savininko neatitikimas | vardas neskaidomas per didžiąją raidę; „Pau“ ⊂ „Paulius“ nelaikomas neatitikimu |
| „koks“ (#122) | „Mano vardas koks? Kęstutis.“ → „Koks“ | klausiamieji žodžiai (koks, kas, kaip…) vardu nelaikomi |
| #125 | „vakare“, „Vokarė“, „Vakar.“ → „bet kada“ | „vakare / ryte / po pietų“ ir jų ASR formos tampa laiku; pasiekus ribą rašoma, ką klientas pasakė, o ne „bet kada“ |
| #129 | „V kaip Vilnius, I kaip Ignas…“ → miestas Vilnius | raidžių diktavimas nelaikomas vietove (`understanding/rules/free.py` jau turi `spelled`, todėl pirma reikia patikrinti, kodėl adreso klausime jis nesuveikė) |

Pirmas techninis žingsnis: kiekvieną atvejį atkurti per `stage.plan` ant `develop` (gyvo skambučio sakiniai pateikti `docs/demo/DERINIMO_RADINIAI.md` eilutėse 122, 125, 127, 129, 132). Jei atvejis jau veikia, pridedamas tik regresijos testas.

## Nedaroma
#118 (ASR skaičiai), Case klausimai (N3), promptai, balso sluoksnis (T35).

## Atlikta, kai
- [ ] kiekvienam radiniui yra testas per `stage.plan` su gyvo skambučio sakiniu ir kito ėjimo testas;
- [ ] kiekvienam pakeistam skaitytuvui patikrintos visos atsakymų rūšys (taip, ne, nauja reikšmė, klausimas, atsisakymas, mišrus ėjimas);
- [ ] T28 vardo testai žali, pytest ir ruff žali;
- [ ] eval: identifikacijos ir tiketo scenarijai su `--runs 3` (paleidžia Andrius iš pagrindinio checkout'o);
- [ ] `docs/demo/DERINIMO_RADINIAI.md` ir sutarties §7 eilutės pažymėtos ✓.

## Sprendimai eigoje
## Rezultatas
