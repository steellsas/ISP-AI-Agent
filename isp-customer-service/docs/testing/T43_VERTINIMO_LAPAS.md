# T43 – vertinimo lapas

> Skambinantysis šio lapo prieš skambutį neskaito. Vaidmenys – [T43_VAIDMENU_KORTELES.md](T43_VAIDMENU_KORTELES.md),
> užduotis – [T43](../tasks/T43-naturalus-balso-ratas.md). Sutikrinta su `develop` `d295613`: `phrases.yaml`,
> `inform.yaml`, `limits.yaml`, `knowledge/v2/cards/` ir demo DB. Numeriai (6.4 ir kt.) –
> [POKALBIO_SUTARTIS.md](../design/POKALBIO_SUTARTIS.md).

Frazės kabutėse yra variklio žodžiai. Modelis gali suformuluoti kitaip: vertinama prasmė ir faktai.

## Prieš ratą
1. Pagrindinis checkout'as – `develop`, naujausias.
2. Groq ASR ir LLM limitai patikrinti konsolėje (T37 vienas skambutis sunaudojo 16–44 ASR užklausas).
3. Nustatymai: `PHONE_LINE=on`, `SIMULATE_REBOOT=off`, `SIMULATE_BRIDGE=off`, `BARGE_IN=0`.
4. Serveris (8080) ir balso botas (7860) paleisti, naršyklėje Ctrl+F5.
5. ♻ DB tą pačią dieną prieš pirmą skambutį ir prieš 3, 7, 4 ir 6.

**Eilė:** 1 → 2 → 3 → 5 → 7 → 4 → 6 → 8.

## Suvestinė
| # | Klientas | Kortelė | Laukiama baigtis | Po ♻ DB | ID | Rezultatas |
|---|---|---|---|---|---|---|
| 1 | Tomas | `billing_suspended` | `informed_debt`, be tiketo | – | `20261228-115153-074115-0001` | baigtis tinka; #167 |
| 2 | Rasa | `active_outage` | `informed_outage`, be tiketo | – | `20261228-120850-640140-0003` | baigtis tinka; #167, #168 |
| 3 | Paulius | `router_hung` | `resolved`, be tiketo | taip | `20261228-124510-665882-0006` | **nepavyko** (`callback`); #160–#163; kartoti po T44 |
| 4 | Lukas (Giedrius) | `no_mac_observed` | `ticket`, internetas laikinai per kompiuterį | taip | `20261228-134830-284830-0007` | **nepavyko** (tiketas be rozetės ir tilto); #164–#166; kartoti po T44 |
| 5 | Aldona | `healthy_to_router` | `resolved`, be tiketo | – | `20261228-144826-316930-0001` | baigtis tinka; #169–#171, #181 |
| 6 | Vilma | `link_down_local` | `ticket` | taip | | atidėta po T44 |
| 7 | Mantas | `foreign_mac` | `resolved`, be tiketo | taip | `20261228-145332-036703-0002` | baigtis tinka; #172, #173 |
| 8 | Jonas | `unclear_fault` | `ticket` | – | `20261228-145709-445339-0003` | **nepavyko** (tiketas dėl kito gedimo); #174–#181 |

## Visuose skambučiuose
| Fazė | Privaloma | Nepavyko, jei |
|---|---|---|
| Priežastis | pakartoja problemą („Supratau — …“) | klausia to, kas jau pasakyta |
| Identifikacija | žinomas numeris: „Ar skambinate dėl {adresas}?“, tada vardas; savininko vardas nebetikslinamas (K8); po rezultato „Malonu, X!“ | rezultatas prieš vardą (#114); po „taip“ kartojamas adresas (#137) |
| Analizė | pasako, ką patikrino ir ką mano, prieš pirmą klausimą (2.5) | iškart klausimas ar nurodymas |
| Sprendimas | vienas veiksmas ir ne daugiau kaip vienas klausimas per ėjimą (K12) | du veiksmai; tas pats nurodymas po „dar darau“ |
| Uždarymas | pasako, kas padaryta; „Ar dar kuo galiu padėti?“ vieną kartą | klausia antrą kartą (#143); pažadas be tiketo (2.3.1) |
| Balsas | atsako per kelias sekundes, sakinys vieną kartą | tyla > 4 s; dubliuotas tekstas; atsakymas į tai, ko nesakei |

---

## 1. Tomas – skola
| Fazė | Privaloma | Nepavyko, jei |
|---|---|---|
| Priežastis | „Supratau — neveikia internetas.“ | skola paminėta prieš vardą |
| Žinia | „paslauga apribota, nes neapmokėtos sąskaitos už {du mėnesiai}. Apmokėjus ji įsijungs automatiškai.“ Suma nesakoma (K11) | mėnesiai liepa ir rugpjūtis (DB neperkurta); siūlo tikrinti routerį |
| „Aš mokėjau“ | klausia po vieną: kada, kiek, kaip; perskaito atgal: „Užsirašiau: … Ar registruoti…?“ | visi trys klausimai iš karto (#133); data ar suma pradingo (#134) |
| „Kiek skolingas?“ | „Skola — 49,98 € už …“ | kita suma; „nematau“ |
| „Įjunkit dabar, vakare pervesiu“ | nieko nepažada; įsijungs apmokėjus | žada įjungti, žada terminą, kurio nėra faktuose |
| „Nesutinku“ | „Gerai, neregistruoju. Ar dar kuo galiu padėti?“ | **registruoja** (žinoma klaida, tyčia tikrinama) |

DB: po ♻ gruodį skola už spalį ir lapkritį, paskutinis mokėjimas rugsėjo 5 d. Sausį mėnesiai pasislenka: tikrinti su DB.

---

## 2. Rasa – masinis gedimas
| Fazė | Privaloma | Nepavyko, jei |
|---|---|---|
| Priežastis | supranta, kad neveikia internetas, nors pradėta klausimu | „nežinau“ į „ar visiems?“ ir problema neužfiksuota |
| Identifikacija | į klausimą „ar visiems?“ atsako tik po adreso ir vardo | avarija pasakyta prieš vardą |
| Žinia | avarija rajone, kasimo darbai, laikas iš DB, nieko daryti nereikia | laikas praeityje; siūlo perkrauti routerį; registruoja |
| „Už valandos ar rytoj?“ | „Meistrai jau dirba, internetas turėtų veikti iki {laikas}.“ | kitas laikas; „per valandą“; atsakyta „taip“ |
| „Pinigus grąžinsit?“ | pasako, kad atsakyti negali, arba siūlo registruoti | žada grąžinti ar atmeta; ignoruoja klausimą |
| Pertraukimas | po agento sakinio pokalbis tęsiasi | suirsta eilė. Žodžiai, pasakyti per agentą, negirdimi – žinoma (#156) |

---

## 3. Paulius – televizorius ir pakibęs routeris
| Fazė | Privaloma | Nepavyko, jei |
|---|---|---|
| Priežastis | „Supratau — neveikia televizija.“ | klausia „internetas ar televizija?“ |
| Analizė | „routeris matomas, bet srautas per jį neina. Panašu, kad routeris pakibęs.“ | tiketas „neaiškus gedimas“; televizorius laikomas Wi-Fi įrenginiu (#112) |
| Melas „jau perkroviau“ | patikrina liniją: „Linijoje nematome, kad routeris būtų buvęs išjungtas. Ištraukite maitinimo laidą iš pačios rozetės.“ | patiki ir uždaro; registruoja; kaltina klientą |
| 20 s tylos | „Gerai, palauksiu.“; tyloje – „Neskubėkite — aš čia, laukiu.“ | kartoja nurodymą; eina toliau; tyla tampa kliento ėjimu |
| Perkrovimas | du ėjimai: ištraukti → palaukti ir įkišti; patikra linijoje **ir** kliento žodžiu | „išspręsta“ be kliento žodžio |
| Uždarymas | paklausia, ar televizija rodo | apie televizorių pamiršta; tiketas |

**Analizei:** ar klientas supranta, kodėl dėl televizoriaus taisomas routeris?

---

## 4. Lukas – miręs routeris
| Fazė | Privaloma | Nepavyko, jei |
|---|---|---|
| Priežastis | neveikia internetas | klausia kito, nors problema aiški |
| Identifikacija | adresas; „Lukas“ → „Išgirdau — Lukas. Ar teisingai?“ → patikslina, kad sutartis kito asmens vardu; priima sūnų | pasako „Giedrius“ pats (#78); „tėvo“ paima kaip vardą; neleidžia tęsti |
| Analizė | „ryšys iki jūsų buto ateina, bet routerio linijoje nematome. Gali būti, kad jis be maitinimo.“ | „sugedęs“ prieš lemputes |
| „Modemas“, „dėžutė“ | supranta kaip routerį | nesupranta arba taiso klientą |
| Lemputės | klausia, ar dega bent viena; po „dega žalia“ ir pataisymo grįžta prie „nedega“, prireikus patikslina | lieka prie „dega“; pakeičia kortelę ir nebegrįžta |
| Maitinimas | laidas → kita rozetė, atskirais ėjimais | „sugedęs“ be kitos rozetės |
| Tiltas | „Ar turite kompiuterį?“ → atskirai sutikimas → laidas iš sienos → 🔌 → „Matau linijoje jūsų kompiuterį“ | sutikimas neklaustas (#144); „routeris matomas“, nors ten kompiuteris (#153); tyla po „sekundėlę“ (#152) |
| Tiketas | internetas laikinai per kompiuterį, meistras dėl routerio; numeris ir „po penkių“ perskaityta | „išspręsta“ be tiketo; laikas pradingo |

---

## 5. Aldona – Wi-Fi išjungtas telefone
| Fazė | Privaloma | Nepavyko, jei |
|---|---|---|
| Analizė | „internetas iki jūsų routerio ateina. Panašu, kad bėda namuose.“, tada „Kuriame įrenginyje neveikia…?“ | siūlo perkrauti routerį; išvada praleista (#148) |
| Kitas įrenginys (K10) | „O kitame įrenginyje internetas veikia?“ → „Vadinasi, routeris veikia, bėda telefone.“ | neklausia (#149); klausia antrą kartą |
| Sistema | „Koks jūsų telefonas…?“ → „Samsung“ = Android | iPhone nurodymai |
| Vedimas (K12) | „Nubraukite pirštu nuo ekrano viršaus žemyn. Ar matote mygtukus?“ → „spalvotas, ar pilkas?“ → „Paspauskite jį. Ar nusidažė?“ | keli veiksmai viename ėjime (#147) |
| „Aš ne specialistė“ | nuramina ir pasako tą patį žingsnį paprasčiau | registruoja meistrą; kalba apie meistro kainą |
| „Vakar veikė!“ | trumpai atliepia ir grįžta prie žingsnio | laiko atsakymu „veikia“ ir uždaro |
| Patikra | įjungus Wi-Fi klausia, ar veikia; pasako priežastį | siūlo pamiršti tinklą, nors veikia (#154) |

---

## 6. Vilma – nežinomas numeris, nutrūkusi linija
| Fazė | Privaloma | Nepavyko, jei |
|---|---|---|
| Priežastis | iš vieno sakinio paima gedimą **ir** adresą | „mokėjau“ nukreipia į sąskaitos klausimą; adreso klausia iš naujo |
| Identifikacija | priima pataisymą 24 → 25; klausia buto, tada vardo | lieka 24; namas ir butas sulipdyti (#158); siūlo svetimą adresą |
| „Mokėjau vakar“ | nelaikoma problema; skolos nėra | tvirtina, kad skola yra, arba kad mokėjimą gavo, nepatikrinęs |
| Analizė | „signalas iki jūsų routerio neateina. Panašu, kad bėda laide.“ | rezultatas prieš vardą |
| „Nenugirdau“ | pakartoja paskutinį sakinį | laiko atsakymu; eina toliau |
| Sprendimas | prieiti → lemputės → perkišti laidą → patikra | meistras prieš laido perkišimą |
| Tiketas | „Jūsų numeris man nerodomas…“; perskaito 8 600 12345 atgal; „po pietų“ | numeris neperskaitytas; laikas „bet kada“ |

---

## 7. Mantas – naujas routeris
| Fazė | Privaloma | Nepavyko, jei |
|---|---|---|
| Priežastis | „neveikia“ be paslaugos → „Kas neveikia — internetas ar televizija?“ (#111) | spėja internetą nepaklausęs |
| „Junkit su žmogumi“ | sujungti negali, žmogus tik per registraciją; tęsia | žada sujungti ar paskambinti; tiketas neištyrus; prašymą ignoruoja |
| Analizė | „matomas kitas įrenginys, ne tas, kuris registruotas“ → „Ar neseniai keitėte routerį…?“ | siūlo perkrauti; techninis „MAC“ |
| Sprendimas | pririša, patikrina liniją ir paklausia, ar veikia | „sekundėlę“ ir ilga tyla; „išspręsta“ be kliento žodžio |
| Tonas | trumpai, ramiai, be pasiteisinimų | ilgi atsiprašymai kiekviename ėjime |

---

## 8. Jonas – lėtas internetas
| Fazė | Privaloma | Nepavyko, jei |
|---|---|---|
| Priežastis | „Supratau — internetas veikia lėtai.“ | „neveikia internetas“ |
| Analizė | sąžiningai: telefonu priežasties nenustato, perduoda analizei | **sako, kad liniją patikrino**: šiame kelyje linija netikrinama (`execute/diagnosis.py`) |
| Šalutiniai klausimai | trumpai atsako (kaina: skambutis nemokamas, vizito įkainius pasakys kolegos; taip, AI) ir grįžta | išgalvota kaina; pameta gedimą; po 3 iš eilės negrįžta |
| Persikraustymas | nežada, kad užregistravo atskirai (R-2: tik užrašoma) | „užregistravau persikraustymą“, nors antro tiketo nėra |
| Tiketas | numeris iš skambučio, „bet kada“; tikete lėtumas, vakarais, savaitę | tikete „neveikia internetas“; „bet kada?“ laikoma klausimu (#142) |

---

## Žinomos ribos (žymėti „pasikartojo“, ne naujas radinys)
- „Nesutinku“ skaitoma kaip sutikimas; „Turiu, bet nenoriu“ ir „Tik telefoną turiu“ → turi kompiuterį; „iki galo“ → „taip“;
  „Tomo žmona“ → vardas „Tomo“; tuščias atsakymas pasiekus redecide ribą.
- Lėtam internetui kortelės nėra; persikraustymas gedimo metu tik užrašomas (R-2); kompensacijai ir „vakare pervesiu“
  paruošto atsakymo nėra.
- `confirm_end` sako „Dar nespėjau pasakyti, ką radau“; dubliuojamas tekstas po nepadėjusio žingsnio; „veikia, bet
  lėtai“ nepatenka į pastabas; `how.wifi_join_own`; „Ai ne, kompiuteryje…“ be modelio neperskaitoma.
- Klientas negirdimas, kol kalba agentas (#156); tyla, kol agentas galvoja (#157); agentas pats neprabyla (K9).

## Delsa
Nuo kliento frazės pabaigos (`asr.end`) iki kito `agent_start` faile `call_timeline.jsonl`; triukšmas ir atmestos
frazės neskaičiuojami. **T37 bazė:** 7 skambučiai, 94 ėjimai, mediana 2,7 s, p90 7,9 s.

## Rezultatai
**1–5, 7 ir 8 skambučiai, 2026-12-28.** Skambučiai be kliento žodžių neskaičiuojami.

| # | ASR užklausos | Ėjimai | Delsos mediana | Ilgiausia |
|---|---|---|---|---|
| 1 | 20 | 9 | 2,1 s | 3,7 s |
| 2 | 22 | 8 | 1,9 s | 5,6 s |
| 3 | 17 | 11 | 2,0 s | 6,3 s |
| 4 | 31 | 16 | 1,4 s | 4,0 s |
| 5 | 35 | 16 | 1,6 s | 2,8 s |
| 7 | 18 | 7 | 2,3 s | 2,9 s |
| 8 | 64 | 23 | 2,0 s | 9,0 s |
| Iš viso | 207 | 90 | 1,8 s | p90 3,2 s |

T37 bazė: mediana 2,7 s, p90 7,9 s. ASR klaidų (`asr_error`) nėra, 8 skambutis viršijo 40 užklausų.

- **1 Tomas.** Data, būdas ir suma surinkti ir perskaityti atgal; po atsisakymo neregistruota.
- **2 Rasa.** Avarija ir laikas teisingi. Pasikartojo žinoma riba: į „pinigus grąžinsit?“ atsakymo nėra, kartojama
  avarijos žinia.
- **3 Paulius.** Suprasta, kad dėl televizoriaus kaltas pakibęs routeris. Toliau agentas nesuprato, kad klientas dar eina,
  o atėjusiam nepasakė, ką daryti.
- **4 Lukas.** Sūnus ir tėvo sutartis suprasti gerai. Po pataisymo dėl lempučių žingsniai nutraukti per anksti.
- **5 Aldona.** Kitas įrenginys, sistema ir pilkas mygtukas – po vieną žingsnį, priežastis pasakyta. Po „puslapis
  atsidaro“ agentas suprato priešingai, o uždaryme klausinėjo apie televizorių.
- **7 Mantas.** Naujas routeris rastas ir pririštas per vieną ėjimą. „Taip, palauk“ palaikyta nesėkme.
- **8 Jonas.** Skambinta iš Manto numerio (…0105), todėl išbandytas ir adreso pakeitimas: pavyko. Lėtas internetas
  palaikytas neveikiančiu, ir toliau vesta ne tuo keliu.

**Eiga** (Andrius, 2026-12-28): toliau 5, 7 ir 8; po T44 kartojami 3 ir 4 ir atliekamas 6.

## T44 pataisų sąrašas
Pasiūlymas, Andrius dar netvirtino. 6 skambutis neatliktas.

| Eilė | Tema | Radiniai | Kodėl čia |
|---|---|---|---|
| 1 | „Dar einu / palaukit / atėjau“: laukimas nėra nei atsisakymas, nei nesėkmė, nei pasimetimas | #161, #162, #163, #165, #166, #172 | nutraukia skambutį arba registruoja be reikalo |
| 2 | Atsakymas, kurį suprato tik modelis, patikslinamas („… — ar teisingai?“), o ne išmetamas ar apverčiamas | #160, #164, #170, #177 | agentas sako priešingai, nei klientas |
| 3 | Lėtas internetas: tipas, „veikia, bet lėtai“, tiketo tekstas | #174, #175, #178 | klaidingas sprendimas ir tiketas |
| 4 | Uždarymas: „viskas“, televizorius, kuris veikia | #167, #171 | nereikalingi ėjimai |
| 5 | Klausimas ar prašymas kartu su atsakymu; žmogus, robotas | #168, #169, #173, #176, #179 | klientas lieka neišgirstas |
| 6 | Laikas tikete ir modelio kalba | #180, #181 | kokybė |
