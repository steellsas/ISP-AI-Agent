# T46 – Agentas pastebi, kas nesutampa, ir „išspręsta“ sako tik su įrodymu

**Būsena:** peržiūra (pirmas PR; antras dar nepradėtas) · **Šaka:** `claude/mismatch-slow-t46-83efec` · **Sprendimai:** D-05, D-07, D-30, D-32 · **Sutartis:** 2.1 (laiptai, vienakryptis žingsnis), 2.2.1

## Tikslas
Kai kliento žodžiai nesutampa arba neaišku, ar internetas tikrai veikia, agentas perklausia, o ne pats pasirenka.

## Kodėl
Dabar agentas gali užrašyti ne tai, ką klientas pasakė, ir su tuo eiti toliau. Iš to atsiranda netiesa tikete ir praleisti žingsniai.

## Situacijos

| Klientas sako | Dabar | Bus |
|---|---|---|
| „Net net dega, neįvena“ (= „nedega nė viena“) | užrašo „dega“, o pasako „nedega“ | „Ar dega bent viena lemputė, ar nė viena?“ |
| „Nedega. Ai ne, dega viena“ (#164) | skaitytuvas palieka „nedega“ | galioja pataisymas: „dega“ |
| Anksčiau „dega“, vėliau „nedega“ | elgiasi nevienodai: kartais perklausia, kartais tyliai ima naujausią | aiškų pataisymą priima ir pakartoja, neaiškų perklausia |
| „Kartais veikia“ (#190) | uždaro kaip išspręstą | tikslina, o likus neaiškumui perduoda kolegai |
| „Veikia, bet lėtai“ po taisymo (#175) | tik po tikslinimo klausimo perduoda kolegai | lėtumas atpažįstamas iškart |
| „Lietas internetas“, vėliau „labai lėtai veikia“ (#174) | lieka „dingo internetas“ | problema pakeičiama į „lėtas internetas“, taip rašoma ir tikete (#178) |
| Wi-Fi: įjungtas, išjungtas, vėl prašo įjungti (#182) | klausia iš naujo | atsimena telefono būseną ir sistemą, to paties neklausia |
| Tiketo sukurti nepavyko | vis tiek sako „Užregistravau“ | pasako tiesą, skambutis patenka į peržiūros sąrašą |

## Taisyklės
- **Viena reikšmė visur:** agento sakinys, užrašytas faktas ir tiketas negali skirtis.
- **Perklausiama vieną kartą.** Jei vis tiek neaišku, toliau eina T48 tikslinimo laiptai.
- **Linija viršesnė** ten, kur ją matome (D-07). Kliento žodžiai viršesni už routerio ribų.
- **Kortelės, ne kodas:** taisyklės nesiremia konkrečių gedimų pavadinimais, kad veiktų ir pakeitus korteles (T52).

## Lėtas internetas: sąžiningas perdavimas
Dabar lėtas internetas gali būti vedamas ta pačia kortele kaip neveikiantis, todėl agentas prašo įjungti Wi-Fi, nors internetas veikia.

| Situacija | Bus |
|---|---|
| Linijoje matomas gedimas | sprendžiama esama kortele |
| Linija tvarkinga | pasako, kad gedimo linijoje nemato, ir perduoda kolegos peržiūrai; tikete „veikia lėtai“; Wi-Fi įjungti neprašo |
| Pirma „neveikia“, vėliau „labai lėtai veikia“ (#174, #178) | problema pataisoma į lėtą internetą ir eina tuo pačiu keliu |

Priežasčių paieška, kortelės ir matavimai – vėlesnis etapas: [`design/LETAS_INTERNETAS.md`](../design/LETAS_INTERNETAS.md).

## Du PR
1. Nesutapimai, „išspręsta“ su įrodymu, „Užregistravau“, telefono būsena.
2. Lėto interneto atpažinimas ir perdavimas kolegai.

## Nedaroma
T47 smulkmenos („viskas“, laikas, kalba, „kur santinėle“, savininko klausimas klausimų knygoje, „Ne, nebandžiau“ apie kitą rozetę, trys T51 radiniai); lėto interneto kortelė, patarimas „pabandykite prie routerio“, Wi-Fi žingsniai ir greičio matavimai lėtam internetui; TV gedimai; nutrūkinėjančio ryšio diagnostika; istorijos naudojimas (B9); prompt'ai; balso kelias `app/pipecat_call.py`; `case_rule.py` skaidymas.

## Atlikta, kai
- [ ] kiekvieno PR planas ir frazės patvirtinti prieš kodą;
- [ ] kiekviena situacija turi testą atskiram ir mišriam sakiniui bei ėjimui po jo;
- [ ] ištestuota, kas nėra nesutapimas: paprastas pataisymas, kitas įrenginys, būsena po mūsų veiksmo („nedegė, dabar dega“);
- [ ] perklausimo būsena išvaloma kiekviename išėjime, taip pat pakeitus adresą;
- [ ] yra lėto interneto ir „Kartais veikia“ eval scenarijai;
- [ ] eval ne blogesnis nei `develop` (T50: 56/56 ant `ca2c880`); testai, `ruff`, `/code-review high`;
- [ ] sutartis ir radinių sąrašas atnaujinti.

**Andriaus dalis:** patvirtinti kiekvieno PR planą ir frazes, leisti eval kiekvienam PR (~0,10 USD už kartą). Gyvi skambučiai palikti balso ratui (Andriaus sprendimas).

## Sprendimai eigoje
- **Planas ir frazės patvirtinti** (Andrius). Lėto interneto kortelė, patvirtinta kartu, vėliau atidėta (žr. žemiau).
- Sutarties 2.1 OTHER_ANSWER: galioja aiškus pataisymas, nepaaiškintas pasikeitimas perklausiamas vieną kartą.
- „Veikia, bet lėtai“ po taisymo: iškart kolegai (ir po PR2, nes kortelė atidėta).
- Tiketo sukurti nepavykus, „kolega paskambins“ remiasi peržiūros sąrašu; tą patį skambutį antrą kartą neregistruojama.
- „Lietas / letas“ skaitomas kaip „lėtas“ tik greta žodžio „internetas“.
- **PR2 sumažintas iki sąžiningo perdavimo** (Andrius): lėtas internetas ir TV gedimai bus atskiras etapas, kaip nauji gedimai. Pirma sutvarkomas bendravimas ir neveikiančio interneto sprendimas. PR2 planas ir frazės tvirtinami iš naujo.

## Pirmas PR: rezultatas

| Kas | Rezultatas | Kodas |
|---|---|---|
| Pilnas eval (gemma) | 57/58, 337/338 patikros; krito tik naujas `S4g`, nes scenarijuje trūko dviejų kliento eilučių | `80b5dbc` |
| `S4g` su papildytu tekstu, 5 kartai | 5/5 | `fbaa52d` (agento kodas tas pats) |
| `S9c` (#182), `S9e` „Kartais veikia“ | žali | `80b5dbc` |
| Testai | visas rinkinys: 6711 praėjo, 3 krito. Vienas pataisytas, po to pakartoti susiję aplankai: 3395 praėjo. Kiti du krinta tik per pilną paleidimą, atskirai praeina: `test_qdrant_index.py` (paieška nespėja per 150 ms) ir `test_asr_errors.py` (priežastis netikrinta) | `80b5dbc` |
| `ruff check`, `ruff format --check` | žalia | `80b5dbc` |
| `/code-review high` | 10 svarbių radinių, visi ištaisyti su testais; po taisymų nekartota | `80b5dbc` |

- **Neatsakytas nesutapimas:** jei pokalbis pereina prie registracijos, tikete nelieka nė vienos iš dviejų reikšmių.
- **Laikinas internetas per kompiuterį lėtas:** meistras vis tiek registruojamas, lėtumas įrašomas tikete.
- **Nepavykus registracijai** klientas gali pakeisti numerį: jis perskaitomas ir patenka į peržiūros sąrašą.

### Liko
Balso ratui:
- „Nedega. Ai ne, dega viena“ ir „Net net dega“: ar agentas perklausia ir ar tikete lieka tas pats.
- „Kartais veikia“, „Veikia, bet lėtai“, „Buvo lėtas, dabar veikia gerai“ po taisymo.
- Telefono būsena: Wi-Fi ir sistemos klausiama ne daugiau kaip reikia (#182).
- Nesutapimo klausimas ir „Registruokit meistrą“ vietoj atsakymo.
- Nepavykusi registracija: ką agentas atsako į „Kas man paskambins?“.

Antram PR: #174 ir #178 (lėto interneto atpažinimas ir perdavimas kolegai).
