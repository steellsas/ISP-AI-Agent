# T34 – Smulkių pataisų paketas (T27 radiniai)
Būsena: retro · Šaka: claude/small-fixes-t27-3c4122 · Sutarties eilutės: 3.2, 2.1 VALUE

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
- [x] kiekvienam radiniui yra testas per `stage.plan` su gyvo skambučio sakiniu ir kito ėjimo testas;
- [x] kiekvienam pakeistam skaitytuvui patikrintos visos atsakymų rūšys (taip, ne, nauja reikšmė, klausimas, atsisakymas, mišrus ėjimas);
- [x] T28 vardo testai žali, pytest ir ruff žali;
- [x] eval: identifikacijos ir tiketo scenarijai su `--runs 3` (paleidžia Andrius iš pagrindinio checkout'o);
- [x] `docs/demo/DERINIMO_RADINIAI.md` ir sutarties §7 eilutės pažymėtos ✓.

## Sprendimai eigoje
- Atkūrimas: ant `develop` visi penki atvejai krito (9 raudoni testai), todėl visiems reikėjo pataisų.
- #127: `extract_caller_name` šablonas „vardu esu X“; vardas po prisistatymo žymens („aš esu X“) turi pirmenybę prieš pirmą žodį su didžiąja raide.
- #132: `name_word` uodegoje leidžia didžiąsias raides, vardas grąžinamas `.capitalize()`. **Andrius:** „Pau“ ⊂ „Paulius“ (≥3 raidės) laikomas tik atitikimu (`holder_name_matches`); pakartojama tai, kas išgirsta, į savininko rašybą nekeičiama, kad nebūtų išsakyta tai, ko klientas nepasakė.
- „koks“: klausiamieji žodžiai įtraukti į `name_stop_words`.
- #125: ASR dienos dalių formos (`hours_daypart_heard`: vakar/vokar → „vakare“, rytą → „ryte“, popiet → „po pietų“) paverčiamos tikru žodžiu, todėl tikete rašoma „vakare“. Plikas „Vakar“ verčiamas tik tada, kai atsakymą sudaro vienas žodis („Vakar skambinot“ reiškia vakar). **Andrius:** po ribos tikete rašomi kliento žodžiai, balsu sakoma „jūsų nurodytu laiku“ (`ticket.hours_as_said`). „Taip“ ar „Ne“ lieka „bet kada“; tam valandų skaitytuvas dabar skaito YES/NO. Senasis testas `test_unreadable_hours_retry_once_then_default` pakeistas į naują elgesį.
- #129: priežastis ta, kad nepaklaustas diktavimas buvo tikrinamas tik `ask_street` žingsnyje. Dabar diktavimas jokiame žingsnyje nelaikomas vietove (`city_outside` ir `place` neskaitomi). Adreso klausime (`None`, `ask_address`, `ask_service_address`) tai gatvės raidės, jei tame pačiame sakinyje gatvė dar neišgirsta („Vilniaus gatvė, V kaip Vilnius“ palieka pasakytą gatvę).
- Peržiūra (`/code-review high`), pataisyta su Andriaus pritarimu: po ribos tikete lieka tik žodžiai apie laiką (skaitmuo arba `contact_hours_marks`), o „Nežinau“ ar gedimo aprašymas → „bet kada“. Vardo žymens („aš esu“) pirmenybė atsisakyta, nes #127 jau išsprendžia šablonas „vardu esu“, o „Tomas, aš esu Jono sūnus“ turi likti „Tomas“. `name_word` nebeleidžia žodžių vien didžiosiomis raidėmis („WIFI“). Adreso klausime nepaklaustu diktavimu laikomos tik vienos raidės poros (`spells_letters`), todėl kalba su „kaip“ nebelaikoma diktavimu. Vietovė, pasakyta kartu su diktavimu, nebepametama.
- **Andrius:** kai raidės be išgirsto pavadinimo tinka 2–3 gatvėms, jos pasiūlomos esamu `choose_street` žingsniu („Pagal raides radau Vilties g. ar Vilniaus g. — kuri jūsų?“, `identify.spelled_choices`). Kai tinka daugiau, gatvės klausiama iš naujo. Pasiūloma ne daugiau kaip `ident_spelled_choice_asks_max` (2) kartų. „Ne“ išvalo pasiūlymą. Pasirinkimas („Vilniaus“) nebelaikomas miestu. Taisyklė „trumpiausia laimi“ lieka tik tada, kai yra išgirstas pavadinimas. Trys senesni testai, kurie tikrino spėjimą (`test_street_unclear`, `test_t24_gaps`), atnaujinti į pasirinkimą.

## Rezultatas
- Commit'ai: 75ebe6d (užduotis), 5821d5d (pataisos), 1f56245 (peržiūros pataisos), cb819b9 (gatvių pasirinkimas pagal raides).
- pytest: 4030 passed, 3 failed (seni spėjimo testai, po to atnaujinti; identifikacijos ir T24 testai po atnaujinimo 592 passed, pilnas rinkinys iš naujo neleistas). ruff check ir format žali.
- Peržiūra `/code-review high`: 6 svarbūs radiniai pataisyti; 3 smulkūs liko („Ryte arba vokarė“ praranda „ryte“, „vakarienė“ → „vakare“, silpnas mišraus ėjimo testas).
- Eval (Andrius, pagrindinis checkout ties cb819b9, `--runs 3`): I1–I10, D2b, T1, T3, S4 – 42/42 paleidimų, 234/234 patikrų, 0 hard fail.
- Sujungta: PR #214 (ce0d8e3).
- Retro: 5 iš 6 svarbių peržiūros radinių buvo pačios pirmosios pataisos regresijos (praplėstos taisyklės be gretimų atmetamų atvejų); pamoka – `docs/lessons.md`, taisyklė – ISP `CLAUDE.md` (Design rules).
- Liko: 3 smulkūs radiniai; `choose_street` į klausimą („O kokių dar yra?“) tik kartoja pasiūlymą; po „Tilžiuko gatvė“ `street_attempts` tuščias, išgirsta forma diktavimui nepadeda (netikrinta).
