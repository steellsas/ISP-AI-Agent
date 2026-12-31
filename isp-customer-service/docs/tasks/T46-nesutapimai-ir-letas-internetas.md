# T46 – Agentas pastebi, kas nesutampa, ir „išspręsta“ sako tik su įrodymu

**Būsena:** vykdoma · **Šaka:** `claude/mismatch-slow-t46-83efec` · **Sprendimai:** D-05, D-07, D-30, D-32 · **Sutartis:** 2.1 (laiptai, vienakryptis žingsnis), 2.2.1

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

## Lėtas internetas: trumpa kortelė
Dabar lėtas internetas vedamas ta pačia kortele kaip neveikiantis, todėl agentas prašo įjungti Wi-Fi, nors internetas veikia.

Bus: patikrina liniją → klausia, kuriame įrenginyje lėta ir ar kitame taip pat → pasiūlo pabandyti prie routerio → padėjo: paaiškina, kad silpnas Wi-Fi; nepadėjo: kolegos peržiūra, tikete „veikia lėtai“ ir kas patikrinta. Jei linijoje matomos klaidos, lieka esama kabelio kortelė.

## Du PR
1. Nesutapimai, „išspręsta“ su įrodymu, „Užregistravau“, telefono būsena.
2. Lėtas internetas.

## Nedaroma
T47 smulkmenos („viskas“, laikas, kalba, „kur santinėle“, savininko klausimas klausimų knygoje, „Ne, nebandžiau“ apie kitą rozetę, trys T51 radiniai); greičio matavimo įrankis; nutrūkinėjančio ryšio diagnostika; istorijos naudojimas (B9); prompt'ai; balso kelias `app/pipecat_call.py`; `case_rule.py` skaidymas.

## Atlikta, kai
- [ ] frazės ir lėto interneto kortelė patvirtintos prieš kodą;
- [ ] kiekviena situacija turi testą atskiram ir mišriam sakiniui bei ėjimui po jo;
- [ ] ištestuota, kas nėra nesutapimas: paprastas pataisymas, kitas įrenginys, būsena po mūsų veiksmo („nedegė, dabar dega“);
- [ ] perklausimo būsena išvaloma kiekviename išėjime, taip pat pakeitus adresą;
- [ ] yra lėto interneto ir „Kartais veikia“ eval scenarijai;
- [ ] eval ne blogesnis nei `develop` (T50: 56/56 ant `ca2c880`); testai, `ruff`, `/code-review high`;
- [ ] sutartis ir radinių sąrašas atnaujinti.

**Andriaus dalis:** patvirtinti planą, frazes ir kortelę, leisti eval kiekvienam PR (~0,10 USD už kartą). Gyvi skambučiai palikti balso ratui (Andriaus sprendimas).

## Sprendimai eigoje
- **Planas, frazės ir lėto interneto kortelė patvirtinti** (Andrius).
- Sutarties 2.1 OTHER_ANSWER: galioja aiškus pataisymas, nepaaiškintas pasikeitimas perklausiamas vieną kartą.
- „Veikia, bet lėtai“ po taisymo: PR1 – iškart kolegai; PR2 – pirma lėto interneto kortelė.
- Tiketo sukurti nepavykus, „kolega paskambins“ remiasi peržiūros sąrašu; tą patį skambutį antrą kartą neregistruojama.
- „Lietas / letas“ skaitomas kaip „lėtas“ tik greta žodžio „internetas“.
