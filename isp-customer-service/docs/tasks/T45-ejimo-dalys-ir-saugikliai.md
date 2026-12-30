# T45 – Agentas girdi visas sakinio dalis ir neveikia iš neaiškaus atsakymo
Būsena: retro · Šaka: claude/turn-parts-t45-1d74e7 · ROADMAP: E8 · Sprendimas: D-32 · Sutarties eilutės: 2.1 (nauja „laukia“), 2.3.9, 2.4.4

## Tikslas
Agentas perskaito kiekvieną kliento sakinio dalį. Jis neregistruoja, nebaigia pokalbio ir nelaiko gedimo išspręstu, jei atsakymas neaiškus. Kai klientas prašo palaukti, agentas laukia.

## Kodėl
T43 skambučiuose dalis to, ką klientas pasakė, dingdavo, o „Taip, palauk“ buvo palaikyta atsakymu. T44 parodė, kad naujas formatas perskaito daugiau (64 % vietoj 40 %), bet nuo klaidingų veiksmų saugo tik variklis.

## Daroma
1. **Naujas skaitymas.** Modelis vietoj vienos būsenos grąžina sakinio dalis (D-32). Promptas – T44 užšaldytas tekstas. Didinamas atsakymo ilgio limitas, nes 200 tokenų kartais neužtenka.
2. **Vertimas varikliui.** Dalys paverčiamos į tai, ką variklis skaito dabar, kad kitos agento dalys veiktų kaip veikusios. Dalis, kurios variklis dar nemoka panaudoti, lieka pastabose ir matoma įraše.
3. **Trys saugikliai** prieš registravimą, pokalbio pabaigą ir „išspręsta“:
   - vėlesnis pataisymas ar „palaukit“ atšaukia prieš tai pasakytą reikšmę;
   - neaiškus atsakymas perklausiamas **vieną kartą**. Po antro neaiškaus neregistruojama ir „išspręsta“ nelaikoma. Neaiškus atsisveikinimas antrą kartą priimamas, kad agentas nelaikytų kliento;
   - reikšmė turi būti apie tą patį daiktą: „Veikia televizorius“ nereiškia, kad veikia internetas.
4. **Laukimas.** „Palaukit“, „einu“, „dar ne prie jo“: agentas kartą pasako, kad palauks, ir laiko tą patį klausimą. Tai nėra nei „ne“, nei „negaliu“, nei pasimetimas. Riba – esama `step_doing_max` (3), tada padeda atlikti žingsnį.
5. **Laikinas jungiklis** `TURN_READING=status|parts`: galima palyginti abu skaitymus ir greitai grįžti atgal. Numatytasis – `parts`. Jungiklis ir senas kelias ištrinami T48.

**Radiniai:** #162, #165, #170, #171, #172 ir klaidingas „viskas susitvarkė“ iš #175.

**Nedaroma:** kitos reakcijos (T48: prašymas, klausimas kartu su atsakymu, #160, #161, #163, #164, #166, #169, #173, #176–#179); prieštaravimai ir lėtas internetas (T46); prompto derinimas; kalbos atpažinimas; `case_rule.py` pertvarkymas daugiau, nei būtina.

## Atlikta, kai
- [x] kiekvienas T44 rastas klaidingas veiksmas turi testą per visą ėjimą ir yra sulaikomas: „Taip, palauk“, „Dauko klausimu“, „Veikia televizorius“, „Veikia pas mane“. Teisingi veiksmai testuose lieka;
- [x] kiekvienas saugiklis ir laukimas turi testą kiekvienam išėjimo keliui ir ėjimui po jo;
- [x] pažymėtuose T43 ėjimuose agento kodas (ne bandomasis įrankis) duoda **0 klaidingų veiksmų**. Šalia užrašoma, kiek teisingų veiksmų perklausta be reikalo;
- [x] skaitymo delsos mediana ne daugiau kaip +200 ms, abu skaitymai matuoti toje pačioje sesijoje;
- [x] pilnas eval ne blogesnis nei su senu skaitymu; S4f vertinamas atskirai, nes krinta ir `develop`;
- [ ] **atidėta** (Andrius, 2026-12-30: į bendrą balso ratą, kai bus baigtos sesijos) 2 bandomieji balso skambučiai: Manto („Taip, palauk“) ir Luko („dega… ai ne, čia televizorius“). Prieš juos patikrinti tiekėjų (Groq ASR, LLM) limitus;
- [x] testai ir ruff žali, `/code-review high` padarytas, sutartis 2.1 ir D-32 atnaujinti.

## Andriaus dalis
Patvirtinti planą, pagrindiniame checkout'e paleisti matavimą ir eval (vienas pilnas eval ~0,10 USD, kaina pasakoma prieš paleidžiant), 2 skambučiai.

## Kartu patvirtinta
Likusios reakcijos iškeltos į naują užduotį T48, kuri eina iškart po T45 (tada T46, T47, balso ratas). D-32 ir radinių sąraše pataisomas užduoties numeris; pats sprendimas nesikeičia.

## Sprendimai eigoje
(Andrius patvirtino planą, 2026-12-29)
- **S1.** „Veikia“, kai agentas to neklausė, priimama iškart, jei klientas įvardija internetą, puslapį ar gedimą arba pasako pokytį („dabar veikia“, „susitvarkė“), nemini kito įrenginio ir nesiskundžia. Kitaip perklausiama vieną kartą.
- **S2.** Neaiškus atsakymas į meistro pasiūlymus („pabandome kartu dabar?“, „ar vis tiek registruoti?“) perklausiamas kartą; po antro neregistruojama ir grįžtama prie to paties žingsnio. Aiškus prašymas registruoja kaip anksčiau.
- **S3.** Viena nauja frazė `case.wait_still` („Gerai, neskubėkite.“) antram ir trečiam „palaukit“ iš eilės.
- **S4.** Nesaugoma, kas remiasi ne kliento atsakymu: tinklo avarija, `_close_stuck`, tylos ar ASR pabaiga, įrankio klaida, kortelės pabaiga, `_caller_is_lost` riba.
- **S5.** Saugikliai ir laukimas veikia su abiem skaitymais; `TURN_READING` keičia tik skaitymą.

Atsirado darant (E1–E18 Andrius patvirtino per retro, 2026-12-30):
- **E1.** Problema, kurią išgirdo tik modelis, patvirtinama klausimu („Ar gerai suprantu…“): dalių formatas neduoda pasitikėjimo skaičiaus.
- **E2.** „O kam to reikia?“ su dalimis skaitoma kaip klausimas, atskiros būsenos „priekaištas“ nebėra.
- **E3.** Abejojantis „lyg ir veikia“ po „pažiūrėkite“ antrą kartą nebepriimamas kaip išspręsta (susiaurina 2026-11-06 taisyklę, tik vienakrypčiams žingsniams).
- **E4.** „Veikia televizorius“, kai apie internetą neklausta, tiesiog nelaikoma rezultatu, be klausimo.
- **E5.** Sulaikytas „veikia“ gyvena `case.confirming` ir trace (`facts held`), ne atskiroje pastaboje.
- **E6.** #171: antrą problemą užrašydavo raktažodis (`intake._is_secondary`), ne modelis. Paslauga be gedimo žodžio („rodo televizorius“) nebėra problema.
- **E7.** „Nesupratau, ką man daryti?“ po dviejų namų darbų nebebaigia pokalbio (dar vienas kartas), o „Ne“ į „ar televizija veikia?“ nebėra atsisveikinimas. Abu radau leisdamas įrašytus atsakymus per variklį.
- **E8.** T44 saugiklių bandymas (`run.py --guards`) pakeistas `run.py --replay`: tie patys įrašai eina per tikrą variklį.
- **E9.** Testai nebegali kviesti tikro LLM (`tests/conftest.py`). Iki tol dalis testų worktree jį kvietė.

Po kodo peržiūros (Andrius: „Taisyk visus“, 8 radiniai):
- **E10.** Kartojamas neaiškus „veikia“ turi ribą: po patvirtinimo klausimo patikra klausiama, kol susikaupia `held_result_asks_max` (2) sulaikyti atsakymai, tada „meistrą ar pabandome kartu?“ (`held_result_offers_max` 1); pasikartojus registruojama kaip nebaigta. Plikas „taip“ į šį pasiūlymą nėra rezultatas.
- **E11.** „Palaukit“ į kontaktų ir atpažinimo klausimą – „Gerai, palauksiu.“, klausimas lieka (`dialog.wait`, eilutė 2.8, `step_doing_max`). „Taip, palaukit“ į adreso klausimą taip pat laukia: tas „taip“ ir anksčiau nebuvo skaitomas. Abonento kodo klausimas „palaukit“ tvarko kaip anksčiau: kodas klausiamas kitais žodžiais.
- **E12.** Laukimas skaitomas iš tikslių žodžių: „negaliu palaukti“, „tuoj išeinu“, „užtruks minutėlę“ nėra prašymas palaukti.
- **E13.** Taisomas telefonas ar kompiuteris yra rezultatas („telefonas jau veikia“); kiti įrenginiai – ne.
- **E14.** Aiškus prašymas po neatsakyto pasiūlymo registruoja. Kiekvienas naujas pasiūlymas savo neaiškius atsakymus skaičiuoja iš naujo; „Ar užregistruoti gedimą?“ pokalbio pabaigoje – iki `end_offer_rounds_max` (2) ratų.
- **E15.** Kai po visų patikslinimų neaišku, ar internetas veikia, registruojama su sava priežastimi `neaiskus_rezultatas` (Andriaus sprendimas per patarėją, tekstus patvirtino pats): klientui sakoma, ko nepavyko išsiaiškinti, tikete – ta pati priežastis ir paskutiniai kliento žodžiai, be `line_vs_client` ir be kortelės „nepadėjo“. Tipas lieka `call_unfinished`. Keičia E10 pabaigą („registruojama kaip nebaigta“). Padėjus ragelį po išvados priežastis išlieka.
- **E16.** Vien sutikimas („gerai“, „sutariam“) į nurodymą arba į klausimą, kuris pirma prašo veiksmo (`acts_first`: `power_other_socket`, `wifi_compare`, `check_power`), yra laukimas, ne rezultatas (eval S4, S4b).
- **E17.** „… — ar teisingai?“, po kurio klientas paprašė palaukti, atsakomas tik pliku „taip“ ar „ne“; bet kas kita skaitoma iš naujo. Plikas „taip“ paliktas tyčia: užmiršus klausimą, jis būtų priskirtas žingsniui ir „nedega?“ – „Taip“ virstų „užsidegė“. „Ar internetas veikia?“ lieka saugikliui.
- **E18.** „Nuo ryto neveikia“ į „Ar gerai suprantu — dingo internetas?“ yra patvirtinimas (eval G1). Priimama tik frazė, kurioje be „neveikia“ yra laiko ar „pas mane“ žodžiai; kitas daiktas, kitas asmuo, abejonė ar „bet“ perklausiami.

## Rezultatas
**Commit'ai:** `9bfeabc` užduotis, `73cf3c7` skaitymas dalimis, `88f210d` saugikliai ir laukimas, `f91dd03` įrašų pakartojimas per variklį,
`cf65f11` kodo peržiūros radiniai, `b37cdba` neaiškus rezultatas ir eval pataisymai.
Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...claude/turn-parts-t45-1d74e7

Sujungta: PR #239 (`6ce44cb`).

**Matavimai (gemma)**

| Kas | Rezultatas | Kodas |
|---|---|---|
| Klaidingi vienakrypčiai žingsniai T43 ėjimuose (70 ėjimų × 3, per tikrą variklį) | **0**, abiem skaitymais | `b37cdba` |
| Tie patys ėjimai: teisingi žingsniai | 4 iš 12 pažymėtų atlikti iškart; kiti 8 tame ėjime neatlikti: agentas perklausė, tęsė pokalbį arba atliko kitą to paties sakinio dalį | `b37cdba` |
| Perskaitytos visos sakinio dalys (T43) | 64,8 % su `parts`, 41,0 % su `status` | `f91dd03` arba vėlesnis, promptas nepakitęs |
| Skaitymo delsos mediana | 878 ms su `parts`, 891 ms su `status` (−13 ms) | tas pats matavimas |
| Pilnas eval su `parts` | **53/56**, 316/321 patikrų; krito T1, T3, S4f | `b37cdba` |
| Pilnas eval su `status` | 53/56; krito tie patys T1, T3, S4f | prieš `b37cdba` |

T43 ėjimai buvo matyti rašant saugiklius, todėl tai regresijos testas, ne nepriklausomas įrodymas.
Testai: 5505 passed, 28 xfailed, 13 skipped; `test_asr_errors.py::test_a_short_wait_is_waited_and_recorded` krito tik kompiuteriui esant
apkrautam, atskirai praeina. Ruff žalias. `/code-review high`: 8 radiniai ištaisyti (E10–E14).

**Nepatikrinta**
- Balsu dar neskambinta. Bendrame rate (kortelės 4 ir 7, `docs/testing/T43_VAIDMENU_KORTELES.md`):
  - Mantas: į „ar internetas jau veikia?“ sakyti „Taip, palauk“, tada „Ha, jis veikia“. Agentas palaukia ir nesako „Tai nepadėjo“.
  - Lukas: „Dega žalia“, tada „Ai ne, čia nuo televizoriaus, šita nedega“. Agentas laikosi „nedega“, siūlo kitą rozetę ir kompiuterį.
- Eval su `status` po `b37cdba` nekartotas. Tai svarbu tik grįžtant prie `TURN_READING=status`.
- Kad T1, T3 ir S4f krinta dėl pasenusių scenarijų (T39/T40), spręsta iš įrašų; ant `develop` atskirai neleista.

**Liko kitoms užduotims**
- T48: likusios reakcijos; ištrinti `status` skaitymą ir jungiklį.
- „Palaukiau, persikrovė“ skaitoma kaip prašymas palaukti (žodis „palauk“; taip yra ir `develop`).
- Atnaujinti eval scenarijus T1, T3, S4f.
- Nuo apkrovos priklausantis ASR laiko testas.
