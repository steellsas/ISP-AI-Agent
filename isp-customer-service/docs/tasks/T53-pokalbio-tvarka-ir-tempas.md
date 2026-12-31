# T53 – Pokalbio tvarka ir tempas

**Būsena:** retro · **Šaka:** `claude/call-order-t53-ef5f00` (pirmas PR), `claude/call-tempo-t53` (tempas) · **Sprendimai:** D-23, D-30, D-31, D-32 · **Sutartis:** 6.1, 6.3

## Tikslas
Agentas užbaigia vieną temą ir tik tada pradeda kitą, neklausia to, kas jau pasakyta, ir leidžia klientui baigti mintį.

## Kodėl
Luko ir Manto skambučiuose (2026-12-30, kodas `573d972`) agentas šokinėjo tarp vardo ir gedimo, „ne“ palaikė atsakymu ne į tą klausimą ir pradėdavo atsakyti klientui dar kalbant. Baigtys buvo geros, bet klientui pokalbis atrodė chaotiškas, o į meistro tiketą pateko netiesa.

```
problema → adresas → vardas → savininkas (jei dar nežinomas)
        → rezultatas → vienas žingsnis → atsakymas → kitas žingsnis
```

## Daroma
**0. Pirma testai.** Abu skambučiai tampa pakartojamais testais su tikrais, iškraipytais kliento žodžiais. Jie turi kristi su dabartiniu kodu.

**1. Eiga**
- Rezultatas dabar pasakomas kartu su „Išgirdau — Lukas. Ar teisingai?“. Bus: tik uždarius vardo ir savininko klausimus. Kode tokia apsauga jau yra, bet gedimo išvada ją apeina.
- „Skambinu dėl tėvo“, o vis tiek klausiama, kieno vardu sutartis. Bus: ryšys įsimenamas; jei jis aiškus, savininko klausimas praleidžiamas.
- Agento sakinyje viena tema ir vienas klausimas.

**2. Atsakymas priskiriamas teisingam klausimui**
- „Ne, aš pasakiau televizorius“ yra ankstesnio atsakymo pataisymas, ne „laidas atjungtas“.
- Dėl pataisymo praleistas žingsnis (maitinimo laidas) vėliau pakartojamas.
- Jei klientas agento klausimo neišgirdo, jo žodžiai nelaikomi atsakymu į jį.

**3. Atsisveikinimas**
- Pasisveikinimas („Labadienas“) niekada nėra atsisveikinimas.
- Jei atsisveikinimą išgirdo tik modelis, o žodžiai neaiškūs („Likiu šau“), taisymo viduryje agentas perklausia savo klausimą, o ne „Ar tikrai norite baigti?“. Pokalbio pabaigoje lieka kaip dabar.

**4. Abejonė prieš veiksmą linijoje**
- „Nu, nežinau, kažką keičiau“ → „Ar gerai supratau, kad pasikeitėte routerį?“ Pririšama tik po aiškaus „taip“.

**5. Tiketas**
- Dalyje „Patikrinta su klientu“ lieka tik tai, ką klientas tikrai pasakė ar patvirtino.

**6. Tempas (atskiras PR)**
- Iš įrašų išmatuojama, kiek kartų agentas pradėjo atsakyti per anksti ir kokios buvo kliento pauzės.
- Pateikiami variantai su skaičiais, pauzę renkasi Andrius. Ilgesnė pauzė lėtina kiekvieną atsakymą, todėl aklai jos nedidiname.

## Nedaroma
Naujos reakcijos į prašymus ir klausimus (T50); kalbos atpažinimo modelio keitimas; prieštaravimai ir lėtas internetas (T46); `case_rule.py` skaidymas; prompt'ų derinimas be atskiro pritarimo; trys T51 netaisyti radiniai.

## Atlikta, kai
- [x] abu skambučiai testuose eina iš eilės: rezultatas nepasakomas prieš vardą ir savininką;
- [x] tvarka patikrinta žinomam ir nežinomam numeriui, savininkui, šeimos nariui, vardo atsisakymui ir kliento klausimui viduryje;
- [x] skolos ir avarijos žinios taip pat laukia identifikacijos pabaigos, bet nepradingsta;
- [x] tikras „Ne“ į klausimą apie laidą ir tikras „viso gero“ suprantami kaip anksčiau;
- [x] neaiškūs žodžiai nesukelia veiksmo linijoje ir nepatenka į tiketą kaip faktas;
- [x] naujos frazės patvirtintos prieš kodą;
- [x] pilnas eval ne blogesnis nei `develop` (56/56 ant `c5460f2`); testai, `ruff`, `/code-review high`;
- [x] po tempo PR per anksti pradėtų atsakymų mažiau, o vidutinis laukimas pailgėja ne daugiau, nei patvirtins Andrius (apskaičiuota iš įrašų: 9 iš 29, +0,05 s; po pakeitimo skambučių statistikos dar nėra).

**Andriaus dalis:** patvirtinti planą, frazes ir pauzę, leisti eval (~0,10 USD už kartą), pakartoti Luko ir Manto skambučius.

## Sprendimai eigoje
- **Ryšys nekeliauja su adresu (T51).** Pakeitus adresą, kai vardas žinomas, rezultatas sakomas iškart ir savininko neklausiama; senas ryšys naujai sutarčiai neperkeliamas. Ryšys, pasakytas kartu su nauju adresu, įsimenamas. Pritarė Andrius (planas).
- **Neišgirstas klausimas ir T48.** Dėl ilgio iškritusį gedimo klausimą prie atsakymo prideda T48 taisyklė (`_question_left_out`), todėl jis laikomas išgirstu ir plikas „taip“ į jį galioja. T53 žyma `unheard` lieka nutrauktiems atsakymams ir kitų fazių (tiketo, adreso) klausimams; atskiras klausimo kartojimas (`_only_the_unheard_question`) išimtas, nes nebereikalingas.
- **Neaiškus atsisveikinimas** nekelia tikslinimosi laiptelio; jei mūsų paskutiniame atsakyme klausimo nebuvo, sakoma tik esama frazė be klausimo.
- **Abejonė dėl routerio** eina esamais tikslinimosi laiptais. „Kaip keičiau?“ yra klausimas, ne „taip“. Plikas „taip“ galioja tik į mūsų patikslinimą.
- **„Kitoje rozetėje užsidegė“** nebeskaitoma kaip „rozetę bandė“, o „kitoje rozetėje nedega“ įrašoma kaip rezultatas, todėl į tiketą patenka teisinga frazė.
- **Klausimas prie savininko klausimo.** Rado tvarkos matrica, taip buvo ir `develop`: po „O kam to reikia?“ savininko klausimas užsidarydavo, o skolos ar avarijos žinia buvo laikoma pasakyta, nors nepasakyta. Dabar klausimas lieka atviras (`holder_clarify_defer_max` 1), o atsakymas į šalutinį klausimą rezultato nepažymi pasakytu.
- **Pakeisti seni testai.** Tiketo testų kelyje „Nedega nė viena“ buvo skaitoma kaip „laidas ištrauktas“ ir sukeldavo papildomą ėjimą; kelias sutrumpintas vienu „Taip, galiu.“. S4f eval laukia naujos tiketo frazės.
- **Po `/code-review high` pataisyta (8 radiniai).** Neišgirstas klausimas pasakomas tais pačiais žodžiais ir vieną kartą (`dialog.unheard`), taip pat „Ar tikrai baigti?“, „Ar užregistruoti?“ ir kito adreso klausimas; jau girdėto klausimo ankstyvas „taip“ galioja. „Routerio nekeičiau, tik kažką prijungiau“ perklausiama. „Taip, routerį“ patvirtina. „Labai ačiū, …“ nėra pasisveikinimas. „Kitos rozetės nebandžiau“ į tiketą nepatenka. „Sutartis ne mano vardu“ ryšio neištrina, o savininko vardas viršesnis už „skambinu dėl vaiko“.
- **Savininko klausimas** nėra klausimų knygoje, todėl neišgirsto klausimo taisyklė jam negalioja: elgiasi kaip anksčiau.
- **Tempas: riba vietoj ilgesnės pauzės.** Pauzė 0,6 s būtų sugavusi 1 iš 29 per ankstyvų atsakymų ir sulėtinusi visus 0,4 s. Agentas neprabyla anksčiau nei 1,0 s po kliento balso pabaigos (`voice_reply_floor_s`): sugauna 9 iš 29, vidutinis atsakymas lėtesnis 0,05 s. Pasirinko Andrius (2026-12-31).
- **Kliento garsas atsakymo nenutraukia.** Atsakymą, kurio klientas dar negirdėjo, išmeta tik nauji žodžiai; triukšmas ar tų pačių žodžių pakartojimas jį tik sulaiko. Iki tol toks garsas palikdavo tylą (9 atvejai, 4,5–22 s).
- **Tempas: po `/code-review high` pataisyta (2 radiniai).** Senas atsakymas laukia tol, kol klientas kalba ar jo žodžiai atpažįstami, o ne 3 s. Pasikartojantis triukšmas nebestumia 1,0 s ribos: ją nustato tik nauji žodžiai, o po antro tuščio garso iš eilės atsakymas pasakomas.
- **Po pakartotų Luko ir Manto skambučių pataisyta (3 radiniai, 2026-12-31).**
  - Numeris, perrašytas iš neaiškių žodžių („068321001“), yra nauji žodžiai: anksčiau jis dingdavo, ir į tiketą patekdavo skambinantis numeris.
  - „Mano vardas yra Lukas“ nebereiškia „savininkas“ (`as` rastas žodyje „vard**as**“). „Taip“ ir „aš“ apie sutartį galioja tik į savininko klausimą. „Tėvas prašė paskambinti“ įsimenama kaip ryšys.
  - „Dėžutė, kur su antenėle yra“ nebe klausimas. Po „nežinau, kažką keičiau“ linija liečiama tik po „taip“ arba aiškaus „keičiau“, o ne iš modelio spėjimo.
- **Šių pataisų peržiūra: 3 radiniai, ištaisyti.** „Lemputė, kur dega, ką ji reiškia“ ir „laidas kur turi būti“ lieka klausimai; „kaimynas liepė išjungti, paskambinau jums“ nėra ryšys; data („2026-12-28“) nėra naujas numeris.
- **„Neturiu“ nėra „vienintelis įrenginys“ (pakartotas Luko skambutis, 2026-12-31).** Atsakius „Ne, neturiu“ į „Ar turite kompiuterį?“, tikete atsirasdavo „kur neveikia: vienintelis įrenginys“. Dabar plikas „neturiu“ taip skaitomas tik atsakant į klausimą apie kitus įrenginius; „tik vienas“, „neturiu kito“ galioja bet kada.

## Tempo matavimas
50 gruodžio skambučių, 514 agento atsakymų. Po ėjimo pabaigos klientas tęsė 160 kartų: 131 kartą agentas dar tylėjo, 29 kartus jau buvo prabilęs (ne ilgiau nei 1 s). Laikas skaičiuojamas nuo kliento balso pabaigos. Pauzės prieš 16 ankstyvų atsakymų (gruodžio 18–30 d.) patikrintos pagal garsą: sutapo 15.

| Variantas | Sugauna iš 29 | Vidutiniškai lėčiau | Kiek atsakymų sulėtėja |
|---|---|---|---|
| Pauzė 0,6 s | 1 | +0,4 s | beveik visi |
| Pauzė 1,0 s | 9 | +0,8 s | beveik visi |
| **Riba 1,0 s** | **9** | **+0,05 s** | **16 %** |
| Riba 1,2 s | 9 | +0,08 s | 19 % |
| Riba 1,5 s | 12 | +0,15 s | 25 % |
| Riba 2,0 s | 17 | +0,33 s | 44 % |

Likusieji tylėjo 1,1–5,6 s, todėl jų riba nesugauna.

## Rezultatas
Pirmas PR (0–5 punktai). Antras – 6 punktas (tempas), po šio PR sujungimo.

**Commit'ai:** `a845693` testai, `fb1f9c5` eiga, `79e2ea6` atsakymas savo klausimui, `7245aa9` atsisveikinimas, `6827692` abejonė prieš veiksmą, `38b5e39` tiketas, `a4de36d` klausimas prie savininko klausimo, `45252b3` dokumentai, `eb601fc` sujungta su T48, `c4a5101` peržiūros radiniai.
Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...claude/call-order-t53-ef5f00

| Kas | Rezultatas | Kodas |
|---|---|---|
| Pilnas eval | **56/56**, 323/323 patikros | `c4a5101` |
| Pilnas eval prieš peržiūros pataisymus | 56/56, 323/323 | `eb601fc` |
| Testai, ruff | visi praeina (per 6100), žalias | `c4a5101` |
| `/code-review high` | 8 svarbūs radiniai, visi ištaisyti | `c4a5101` |

**Antras PR (tempas ir gyvų skambučių radiniai), šaka `claude/call-tempo-t53`:** `a899ab5` tempas, `6d632fb` peržiūros radiniai, `57f8579` numeris, `0e4c2c7` ryšys ir abejonė, `80b310d` pataisų peržiūros radiniai, `acdcad9` „neturiu“.
Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...claude/call-tempo-t53

| Kas | Rezultatas | Kodas |
|---|---|---|
| Pilnas eval | **56/56**, 323/323 patikros | `80b310d` |
| Testai, ruff | 6223 praeina, žalias | `acdcad9` |
| `/code-review high` | 2 svarbūs radiniai, ištaisyti | `6d632fb` |
| Vėlesnių pataisų peržiūra (tos pačios sesijos) | 3 radiniai, ištaisyti | `80b310d` |
| Luko ir Manto skambučiai | ryšys, numeris ir abejonė veikia; radiniai – „neturiu“ (pataisyta) ir „Liko“ | `80b310d` |

`acdcad9` eval nematuotas ir gyvai neskambintas: jį dengia testai. PR aprašyme skambučiams klaidingai nurodytas `749f9ca`. Eval balso kelio nepaleidžia, todėl tempą dengia testai ir gyvi skambučiai.

**Liko:**
- Eval agento nenutraukia, todėl neišgirsto klausimo taisyklė (`dialog.unheard`) jame nesuveikė nė karto; ją dengia tik testai.
- Savininko klausimas nėra klausimų knygoje: nutraukus jį, plikas „taip“ gali jį uždaryti.
- Agentui paklausus apie kitą rozetę, „Ne, nebandžiau“ skaitoma kaip „neužsidegė“ (`detect_other_socket`); taip buvo ir prieš T53.
- „Net net dega, neįvena“ (= „Ne, nedega, nė viena“) perskaityta kaip `lights=on`: praleista kita rozetė, tikete „lemputės: dega“. Siūloma T46.
- „kur santinėle“ (= „su antenėle“) vis dar laikoma klausimu, todėl patikslinimas apie routerį neišgirstas; linija nepaliesta. Siūloma T47.
- „Neturiu kito laido“, „daugiau neturiu“ ne į klausimą apie įrenginius vis dar skaitoma kaip „vienintelis įrenginys“ (ne laiku pasakyti faktai, siūloma T50).
- Po antro neaiškaus atsakymo apie numerį tyliai imamas skambinantis numeris; klientas tai išgirsta tik iš „Skambinsime ***…“. Patarėjas siūlo įtraukti į T50.
- Ilgo naujo sakinio balso sintezė trunka 1,9–2,6 s (Luko skambutis 2026-12-31, atsakymai po 4,0 ir 4,7 s). Balso ratas.
