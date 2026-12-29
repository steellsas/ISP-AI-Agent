# T44 – Kaip agentas supranta sakinį: matavimas ir skaitymo formatas
Būsena: peržiūra · Šaka: claude/turn-reading-t44-5146de · ROADMAP: E8 · Agento elgsena nekeičiama · Sutarties eilutės: 2.1, 2.4

## Tikslas
Skaičiais pasirinkti, kaip agentas turi skaityti kliento sakinį, kad nepamestų nė vienos jo dalies. Tuo remsis T45.

## Kodėl
T43 skambučiuose modelis dažnai prasmę suprato, bet dabartinis formatas (viena būsena ir uždaras faktų sąrašas) jos neperdavė varikliui. Prieš keičiant didžiausią agento failą reikia įrodymo, kad naujas formatas geresnis.

## Daroma
1. **Pažymėti ėjimai.** T43 ir T37 skambučių kliento sakiniai su kontekstu: ko agentas klausė ir kas jau žinoma. Prie kiekvieno pažymima, ką reikėjo suprasti. Kartojami to paties sakinio gabalai išmetami. Žymes tvirtina Andrius.
2. **Naujas formatas (juodraštis).** Sąrašas dalių: rūšis, reikšmė, apie ką kalbama, kliento žodžiai. Rūšys: atsakymas, atlikta, laukia, klausimas, prašymas, atšaukimas ar pataisymas, problemos pakeitimas, atsisakymas, atsisveikinimas, neaišku.
3. **Palyginimas:** dabartinis ir naujas formatas su dabartiniu modeliu ir vienu alternatyviu. Kitą modelį pasiūlo sesija, tvirtina Andrius.
4. **Klaidų priežastys.** Kiekvienam klaidingam ėjimui: suklydo atpažinimas, modelis, formatas ar variklis.
5. **Sprendimo projektas D-32:** formatas, dalių rūšys ir reakcijų lentelės eskizas T45. Papildo D-29, kur naujų rūšių buvo atsisakyta.

**Nedaroma:** agento kodo ir veikiančių promptų pakeitimai, kalbos atpažinimo keitimas, modelio apmokymas. Bandomasis promptas ir formatas gyvena tik `eval/perception/`.

**Kad rezultatas būtų sąžiningas:** promptas derinamas tik pagal T37 ėjimus, o galutinai tikrinamas pagal T43; žymės patvirtinamos prieš pirmą paleidimą; kiekvienas variantas leidžiamas 3 kartus.

**Ribos naujam formatui:** teisingai suprastos visos sakinio dalys – bent 85 % ir bent 15 punktų geriau nei dabar; apversta prasmė – 0; išgalvota dalis be kliento žodžių – ne daugiau nei dabar; skaitymo delsos mediana – ne daugiau kaip +200 ms; kaina už ėjimą užrašoma, sprendžia Andrius. Jei ribos nepasiektos, sustojame ir aptariame; T45 tada nepradedama. (Pastaba: jei dabartinis formatas jau surenka labai daug, „+15 punktų“ ribą persvarstyti prieš bandant naują formatą.)

## Andriaus dalis
Patvirtinti žymes (lentelė dalimis, abejotini ėjimai pirma) ir paleisti matavimą pagrindiniame checkout'e. Pradedama nuo 10 ėjimų, pagal juos apskaičiuojama visa kaina.

## Atlikta, kai
- [x] ėjimai pažymėti ir Andriaus patvirtinti;
- [x] visi variantai išmatuoti, rezultatų lentelė šiame faile;
- [x] klaidos suskirstytos pagal priežastį;
- [x] D-32 projektas aptartas ir Andriaus patvirtintas arba atmestas;
- [x] testai ir ruff žali, `/code-review high` padarytas.

## Sprendimai eigoje
- **S1.** (Andrius patvirtino planą, 2026-12-29) Alternatyvus modelis – `gpt-6-luna` be „mąstymo“: OpenAI 2027-01-14 išjungia
  `gpt-4o-mini` (atsarginį) ir `gpt-4.1-mini` ir pakaitalu nurodo jį. Atsarginio modelio keitimas agente – atskira užduotis.
- **S2.** Matuojami ėjimai, kuriuos šiandien skaito perception modelis arba jo greitasis kelias, ir identifikacijos ar tiketo
  ėjimai, kuriuose pasakyta daugiau, nei klausta. Gryni „Taip.“ ir vardas į adreso ar vardo klausimą neįeina (D-29).
- **S3.** Dalis turi papildomą žymę „abejoja“ (dabartinis `hedged`); į pagrindinį balą ji neįeina.
- **S4.** Vertinimas automatinis, be LLM teisėjo. Dabartinio formato atsakymas verčiamas į dalis palankiausiu jam būdu; kur jis
  neturi vietos temai, užtenka rūšies. Atsarginis modelis matavimo metu išjungtas.
- **S5.** Pirma leidžiama dabartinio formato bazė. Jei ji ≥ 70 %, ribos persvarstomos prieš naują formatą.
- **S6.** Matuojami 123 ėjimai: T37 – 53, T43 – 70. Prie S2 pridėti uždarymo ėjimai su atsisveikinimu ar keliais dalykais (#171) ir
  Manto „Taip, palauk.“ (#172): tai ilgesnio sakinio gabalas, bet agentas į jį jau buvo paruošęs klaidingą atsakymą.
  Andrius žymes patvirtino 2026-12-29: [T44_ZYMES.md](../testing/T44_ZYMES.md).
- **S7.** Vertinimo tikslinimas: laisvo teksto reikšmė netikrinama žodis žodin, užtenka rūšies ir teisingos citatos. Atskirai rodomas
  balas tik tiems ėjimams, kuriuos skambutyje skaito perception (T37 – 50, T43 – 63): vardą, adresą ir tiketą skaito kitas skaitytuvas.
  Naujas promptas visada gauna problemų sąrašą, dabartinis – tik kol problema neaiški: tai formato, ne konteksto skirtumas.
- **S8.** Dabartinio formato lubos (be modelio, pagal žymes): T37 – 74 %, T43 – 74 % ėjimų; tik perception ėjimuose – po 78 %.
- **S9.** 10 ėjimų bandymas (2026-12-29, 0,026 USD): įrankis veikia su abiem modeliais, nepavykusių kvietimų nėra. Po jo pataisytas
  dabartinio formato vertimas jo naudai: `fix_wanted=yes` yra ir prašymas (S4). Perskaičiavus iš įrašytų atsakymų gemma dabartiniu
  formatu surinko 8 iš 10, o ne 7. Iš 10 ėjimų išvadų nedaroma.
- **S10.** Dabartinio formato bazė (2026-12-29, commit `8e9174d`, 0,28 USD): visos dalys suprastos T37 (3 kartai) – 57 % abiem
  modeliams, T43 (1 kartas) – gemma 39 %, `gpt-6-luna` 44 %. Mažiau nei 70 %, todėl ribos (85 % ir +15 punktų) nekeičiamos (S5).
  T43 žiūrėtos tik sumos. Andrius pritarė visai kainai, ~1,2 USD.
- **S11.** Naujo formato derinimas pagal T37 (po 1 kartą, visos dalys). 1 ratas (promptas iš `276524e`): gemma 75 %, `gpt-6-luna` 70 %.
  Pagrindinės klaidos: citata iš ankstesnės žinutės, spėjama paslauga, kai klientas jos nepasakė, praleistas klausimas sakinio gale.
  2 ratas (`4f4b99f`): gemma 85 %, `gpt-6-luna` 77 %, bet abu po vieną apverstą prasmę (t37-6-16: „Lektyvėlis pilkas. ir Wifi.“).
  3 ratas (`e59b57b`, tik gemma, 3 kartai): 81 %, ta pati apversta prasmė kiekviename; papildomos taisyklės nepadėjo.
  4 ratui grįžta prie 2 rato teksto, o kliento žodžiai JSON'e rašomi pirmi, prieš aiškinimą.
  Išmatuota (`8872dfd`, 1 kartas): 85 %, bet 2 apverstos prasmės ir 36 perteklinės dalys vietoj 16, todėl atmesta.
  5 ratas, paskutinis: 2 rato tekstas ir antras pavyzdys. Pavyzdyje sąmoningai yra t37-6-16 atvejis („režimas pilkas, Wi-Fi irgi“),
  tad jo pataisymas T37 nieko neįrodo; sprendžia T43.
  Išmatuota (`aef7531`, 1 kartas): 85 %, viena apversta prasmė (t37-6-19: nurodyta ir ankstesnė būsena „pilka“, ir galutinė
  „nusidažė“). Derinimas baigtas; ar ankstesnė būsena yra apversta prasmė, sprendžia Andrius prieš užšaldant.
- **S12.** Andriaus sprendimas (2026-12-29): svarbi tik gemma, atsarginis modelis laikinas. Promptas derinamas ir ribos vertinamos
  tik pagal gemma; `gpt-6-luna` lieka tik jau turima bazė ir pirmi du ratai, galutinis T43 matavimas – tik su gemma.
- **S13.** Andrius pritarė (2026-12-29, dar nematęs naujo formato T43 rezultatų): 1) galioja paskutinė būsena – ankstesnė reikšmė nėra apversta
  prasmė, jei vėlesnė dalis duoda teisingą to paties fakto reikšmę; 2) dalis su neteisingu rūšies pavadinimu, bet tiksliu katalogo
  faktu skaitoma kaip atsakymas. Abi naudingos tik naujam formatui. Su jomis T37 5 ratas: 87 %, apverstų 0. **Promptas užšaldytas.**
- **S14.** Andrius (per Patarėjo sesiją, 2026-12-29) pasirinko kryptį: naujas formatas su variklio saugikliais, nors ribos 85 % ir 0
  apverstų prasmių nepasiektos. Prieš D-32 saugiklių poveikis suskaičiuojamas iš jau įrašytų atsakymų, be modelio kvietimų.
- **S15.** Andrius (2026-12-29): temos saugiklis taikomas tik prieš veiksmą (3a). Taikyti jį visiems faktams svarstoma, kai kiekvienas
  klausimas pats pasakys, kokio rakto laukia.
- **S16.** Peržiūros radiniai (Andrius leido taisyti, 2026-12-29) pakeitė vertinimą: plikas „taip“ ar „ne“ nebetinka laisvo teksto žymei
  („Dauko klausimu“ → „taip“ nėra „neaišku“), o reikšmė su išgalvota citata laikoma išgalvota, ne apversta, nes agentas ją atmeta.
  Visi įrašyti atsakymai perskaičiuoti be modelio. T43 naujas formatas: 64 %, ne 67 %; dabartinio apverstos prasmės 6, 5, 5, ne 10, 9, 9.
  T37 skaičiai nepasikeitė. D-32 pataisytas; krypties tai nekeičia.

## Rezultatas
**Ribos pasiektos ne visos (2026-12-29); kryptis – S14.** Galutinis matavimas: T43, 70 ėjimų, gemma, po 3 kartus,
promptas iš `4c55d27`, vertinimas pagal S16, 0,41 USD.

| Matas | Dabartinis | Naujas | Riba | |
|---|---|---|---|---|
| Visos dalys suprastos | 40 % | 64 % | ≥ 85 % | nepasiekta |
| Skirtumas | | +25 punktai | ≥ +15 | pasiekta |
| Apversta prasmė per kartą (ėjimai) | 6, 5, 5 | 4, 5, 4 | 0 | nepasiekta |
| Išgalvotos dalys per kartą | 15, 16, 16 | 2, 4, 5 | ne daugiau nei dabar | pasiekta |
| Perteklinės dalys per kartą (žodžiai tikri, žymėse tokios prasmės nėra) | 22, 20, 21 | 39, 38, 40 | ribos nėra | daugiau |
| Delsos mediana (p90) | 890 ms (1504) | 943 ms (1847) | ≤ +200 ms | pasiekta |
| Kaina už ėjimą | 0,00086 USD | 0,00108 USD | sprendžia Andrius | +25 % |

Pagal 3 kartų daugumą naujas geresnis 20 ėjimų, blogesnis 2 (t43-3-11, t43-5-14). Vien rūšis teisinga: 66 % ir 90 %.
T37, pagal kurį promptas derintas, buvo 87 %, tad dalis to balo yra prisitaikymas prie T37 sakinių.

**Kodėl T43 skambučiuose agentas reagavo blogai (41 ėjimas; dabartinio formato skaitymas):**

| Priežastis | Ėjimų | Naujas formatas perskaito teisingai |
|---|---|---|
| variklis: perskaityta gerai, reakcija bloga | 14 | 13 (reakcijos tai nepakeičia) |
| modelis: buvo kur užrašyti, bet neužrašė ar suklydo | 14 | 6 |
| formatas: nėra kur užrašyti | 11 | 5 |
| atpažinimas | 2 | 1 (kitą perskaito kaip „taip“) |

**Teiginys „12 iš 15“** (skambučiai 3, 4, 5, 7, 8): kryptis teisinga, skaičiai kiti. Klaidingų ėjimų ten 31, `understood` įrašytas 26.
Vertinant ranka, jis teisingas 18, iš dalies teisingas 3, klaidingas 5. Iš tų 18 kaltas variklis 10, modelis 6, formatas tik 2.

**Naujo formato klaidos T43 (25 ėjimai pagal daugumą; grupuota ranka):**
- 9 – laisvam faktui parinktas netinkamas katalogo raktas („Mhm, matau“ → `device_ready=yes`, „laidinis telefonas“ → `device_os=generic`);
- 16 – praleista ar sulieta dalis, „taip“ vietoj „neaišku“ (2), ne ta rūšis, neteisingai suprastas iškraipytas žodis.

**Apverstos prasmės (visuose 3 kartuose):** t43-4-10 „dega… ai ne, čia televizorius“ ir t43-6-07 „Taip, palauk.“ – greta yra pataisymo
ar laukimo dalis, pagal kurią variklis galėtų reikšmę atmesti; t43-2-14 „Dauko klausimu“ → sutikimas registruoti ir t43-7-05 „lietas
internetas“ → neveikia – tokio ženklo nėra. 1 kartą iš 3: t43-7-14.

**Perteklinės dalys.** Naujas formatas jų duoda daugiau, bet tai daugiausia laisvas tekstas. Katalogo faktų, kurių nėra žymėse, per kartą:
su tikra citata – dabartinis 20–22, naujas 20–22; kartu su išgalvota citata – dabartinis 38–39, naujas 20–23.

### Saugiklių patikra be modelio
**Tai tik įvertis:** T43 klaidos matytos prieš parenkant saugiklius. Tikras patikrinimas – T45 ir naujas balso ratas.
Skaičiuota `run.py --guards` iš `t44-08` (T37, 1 kartas) ir `t44-09` (T43, 3 kartai). „Sulaikyta“ reiškia: perklausiama arba lieka
nugirstu faktu (sutarties 2.4.4), ne prarandama.

1. **Atšaukimas:** vėlesnė to paties ėjimo pataisymo ar laukimo dalis atšaukia prieš ją pasakytą reikšmę. Po jos pasakyta reikšmė galioja.
2. **Patikslinimas prieš veiksmą** (registruoti, užbaigti, laikyti išspręstu). Atsakymas **neaiškus**, jei klientas abejoja arba esami
   variklio žodžių skaitytuvai (`detect_yes_no`, `detect_restored`, `detect_farewell`) jo cituotuose žodžiuose negirdi tos pačios prasmės.
3. **Tema:** faktas priimamas tik tada, kai klausimas laukia jo rakto ir dalies „apie ką“ yra to rakto daiktas.
   **3a (siauras):** ta pati taisyklė, bet tik reikšmėms, kurios sukeltų veiksmą.

| T43, per kartą (3 kartai) | Iš viso | 1 | 2 | 3 | 3a | 1+2+3 | 1+2+3a |
|---|---|---|---|---|---|---|---|
| Klaidingi veiksmai sulaikyti | 4, 5, 4 | 1 | 1 | 2, 3, 2 | 2, 3, 2 | **visi** | **visi** |
| Apverstos reikšmės sulaikytos | 5, 6, 5 | 2 | 1 | 0, 1, 0 | 0, 1, 0 | 3, 4, 3 | 3, 4, 3 |
| Kitos žymėse nesančios reikšmės sulaikytos | 19, 18, 21 | 1 | 1 | 13, 12, 14 | 2 | 14, 13, 15 | 4 |
| Teisingos reikšmės sulaikytos be reikalo | 40, 41, 39 | 0 | 4 | 9, 10, 10 | 0 | **13, 14, 14** | **4** |
| iš jų teisingi veiksmai perklausti | 6 | 0 | 3 | 0 | 0 | 3 | 3 |

T37 (1 kartas): klaidingų veiksmų nebuvo; iš 39 teisingų reikšmių sulaikyta 8 (1+2+3) arba 6 (1+2+3a), iš 10 teisingų veiksmų perklausta 4.

- **Sulaikyti klaidingi veiksmai:** t43-2-14 „Dauko klausimu“ (2), t43-6-07 „Taip, palauk.“ (1), t43-5-26 „Veikia televizorius“ ir t43-7-33
  „Veikia pas mane“ (3), t43-7-14 (3, 1 kartas iš 3).
- **Praslysta:** t43-7-05 „lietas internetas“ → neveikia ir televizija; t43-7-15 „laidinis telefonas“ → `device_os=generic`; su 3a dar ir
  t43-5-14 „Mhm, matau“ → `device_ready=yes` bei panašūs faktai, kurie veiksmo nesukelia, bet gali pastumti žingsnį.
- **Be reikalo perklausiama (2):** iškraipytas atsisveikinimas („Sagaru“, „nieko“) ir „puslapis atsidaro“, kurio skaitytuvas nežino.
- **Be reikalo sulaikoma (3):** „Galėčiau“ (`reachable=yes`), „Prie routerę“, „tvirtai, ikištas“ (`cable_seated` vietoj `power_cable`), tikras
  problemos pakeitimas į lėtą internetą. Dalį lemia tai, kad žurnale nėra, kokio rakto klausimas laukė; T45 tai turėtų pasakyti pats klausimas.

## Sprendimas
D-32 Andrius patvirtino 2026-12-29: [DECISIONS.md](../DECISIONS.md). Dalių tvarka mišriame ėjime ir naujos sutarties eilutės (laukia,
prašymas) matavimu nepatikrintos; jas įgyvendina ir tikrina T45.

**Patikra:** pilni testai – 5205 passed, 13 skipped, 28 xfailed; ruff žalias; `/code-review high` – 3 svarbūs radiniai ištaisyti (S16).
Agento kodas ir veikiantys promptai nepakeisti. Modelio kvietimai kainavo ~1,14 USD.
