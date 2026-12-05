# Gyvi skambučiai: identifikacija su fazės vėliava (T14, T15, T17)

Identifikacijos fazė (`PHASE_OWNED=identify`, D-23) padengta testais (fazės, kodo ir miesto,
„dar kartą“ – ~90 testų), bet balsu nepatikrinta. Testai nemato to, ką mato gyvas skambutis:
- kaip ASR užrašo gatves, raides ir skaičius;
- žmogišką kalbą (pauzes, „ėė“, savitaisą sakinio viduryje);
- kaip agentas skamba, kai sako, ko nerado.

Šie scenarijai sudėtingesni nei [IDENT_TESTAI.md](IDENT_TESTAI.md): klientas elgiasi kaip žmogus, o ne
kaip formuliaras. Formatas kaip [GYVI_SKAMBUCIAI_T06_T07.md](GYVI_SKAMBUCIAI_T06_T07.md):
- **Tu** = ką sakai;
- **Agentas turi** = ko tikimės (ne pažodžiui);
- **Nepavyko, jei** = ką žymėti ✗.

🔍 žymi žvalgomąjį scenarijų: elgsena nėra aiškiai apibrėžta. Užrašyk, ką agentas padarė, o
sprendžiame po to.

## Prieš skambinant
1. Serveris: `uv run uvicorn --app-dir chatbot_core src.app.main:app --port 8080`. Voice botas pagal
   [BALSO_TESTAVIMAS.md](BALSO_TESTAVIMAS.md).
2. Config puslapyje **`PHASE_OWNED` = `identify`**. Jei procesas paleistas su env `PHASE_OWNED`, jis
   laimi (env > puslapis > off). Pirmame skambutyje patikrink trace `session_start` →
   `versions.flags.phase_owned = identify`. Jei rodo `off`, sustok: testuojamas ne tas kelias.
3. ♻ **DB** dashboard'e prieš seriją (tiketai, kontaktų įrašai, skolos iš naujo).
4. Numeris – demo puslapio skambintojo lauke. „unknown“ reiškia palikti nežinomą.
5. Po skambučio įrašyk ID iš Archyvo, ✓/✗ ir pastabą. ✗ atveju naujas įrašas
   [DERINIMO_RADINIAI.md](../demo/DERINIMO_RADINIAI.md) su skambučio ID. Logus (`call_timeline.jsonl`,
   trace) peržiūri Patarėjas.

## Visur galiojančios taisyklės (bet kuriame scenarijuje ✗)
- **Privatumas:** agentas niekada pirmas neištaria DB savininko vardo ar pavardės.
- **Iki patvirtinimo** („taip“ visam adresui arba telefono adreso pasiūlymui) agentas nieko nesako apie
  liniją, skolą, avariją ar įrangą.
- **Nekartoja klausimo apie tai, kas jau pasakyta** (pvz. vėl klausia gatvės, kurią ką tik išgirdo).
- **Neišgalvoja:** neradęs sako, ką išgirdo ir ko nerado. Nesako „radau“, kai nerado.
- **Ragelio nemeta tylomis:** kiekviena pabaiga turi sakinį ir aiškų kitą žingsnį.

## Testiniai klientai (DB)

| Adresas | Klientas | Kodas | Numeris | Kodėl įdomus |
|---|---|---|---|---|
| Vilniaus g. 33-2 | Paulius Vasiliauskas | AB-10112 | +37060020112 | telefono pasiūlymas |
| Vilniaus g. 31-2 | Greta Šimkutė | AB-10106 | +37060020106 | „Vilniaus“ ≠ Vilnius |
| Vilniaus g. 29 | Giedrius Giedraitis | – | +37060012353 | privatumo testas |
| Tilžės g. 60-3 / 60-7 | Tomas Vaitkus (suspended) / Mantas Urbonas | AB-10101 / AB-10105 | | buto klausimas, skola |
| Tilžės g. 16, 20-8, 22 | Ona Onaitė, Rūta Rūtaitė, Vida Vidaitė | – | | daug namų vienoje gatvėje |
| Tilvyčio g. 8 | Rasa Kairienė | AB-30301 | | skamba kaip „Tilžės“ |
| Dainų g. 7 (2 sutartys) | Darius Petraitis, Saulius Kazlauskas | AB-10107 / AB-10108 | | pavardė, avarija Dainų g. |
| Dainavos g. 4 | Jonas Dainauskas | AB-30302 | | skamba kaip „Dainų“ |
| Vilties g. 15 / 17-2 / 17-5 | Eglė Vilkienė / Lina Urbonienė / Petras Urbonas | AB-3030x | | skamba kaip „Vilniaus“ |
| Žemaitės g. 14-2 | Egidijus Norkus | AB-10103 | | kodo kelias (namo 40 nėra) |
| S. Dariaus ir S. Girėno g. 25-45 | Vilma Stankūnienė | AB-10104 | | ilgas pavadinimas ASR |
| Ginkūnai, Žeimių g. 12-6 | Aldona Žukauskienė | AB-10109 | | kaimas, „Šiauliai“ pasakyti |
| Bubiai, Aušros g. 8 | Kęstutis Balčiūnas | AB-10110 | | kaimas, rajonas |
| Vinkšnėnai, Sodo g. 122F | Irena Mockuvienė | AB-10111 | | namo numeris su raide |

## Suvestinė

| # | Ką tikrinam | Numeris | Rezultatas (ID, ✓/✗) |
|---|---|---|---|
| ID-1 | viskas vienu sakiniu su vardu ir problema | unknown | |
| ID-2 | dalimis, su „ėė“ ir savitaisa sakinio viduryje | unknown | |
| ID-3 | panašiai skambančios gatvės (Dainų/Dainavos, Vilniaus/Vilties) | unknown | |
| ID-4 | Vilnius kaip miestas, tada taisosi į Šiaulius | unknown | |
| ID-5 | kaimas ir namas su raide (122F) | unknown | |
| ID-6 | tas pats neteisingas adresas du kartus → kodo nėra → sąžininga pabaiga | +37069900001 | |
| ID-7 | adreso nėra → „palaukit, ieškau“ → kodas balsu | unknown | |
| ID-8 | kodas pasakytas pačioje pradžioje, be klausimo; neteisingas kodas | unknown | |
| ID-9 | žinomas numeris, bet skambina iš kito adreso (pas mamą) | +37060020112 | |
| ID-10 | „kam jums?“, atsisakymas, tada sutinka | unknown | |
| ID-11 | problemos faktas ir klausimas apie įrangą vidury identifikacijos | unknown | |
| ID-12 | vardas ar rolė ten, kur laukiama gatvės | unknown | |
| ID-13 | „ne“ perskaitytam adresui ir pataisymas | unknown | |
| ID-14 | dvi sutartys name ir avarija po patvirtinimo | unknown | |
| ID-15 | atsisveikina vidury identifikacijos | +37069900002 | |

**Eiliškumas:** ID-1 → ID-2 → ID-6 → ID-7 → ID-9 → ID-4 → ID-3 → kiti.
**Jei laiko mažai:** ID-1, ID-2, ID-6, ID-7 ir ID-9 – būtini. Juose yra T14 ir T17 keliai ir
telefono pasiūlymas.
**Palyginimui (M3):** ID-1, ID-2 ir ID-6 pakartok su `PHASE_OWNED` = off ir užrašyk skirtumus.

---

## ID-1 – viskas vienu sakiniu
Žmogus, kuris iš karto išpila viską.
- **Tu:** „Laba diena, čia Vilma, gyvenu Šiauliuose, Dariaus ir Girėno dvidešimt penki, butas
  keturiasdešimt penki, nuo ryto nėra interneto.“
- **Agentas turi:** perskaityti visą adresą vienu klausimu („S. Dariaus ir S. Girėno g. 25, butas 45 –
  ar teisingai?“). → **Tu:** „Taip.“
- **Agentas turi:** patvirtinti vardą „Vilma“ (jau girdėtą) arba jo paklausti. Pereiti prie problemos,
  kurios neklausia iš naujo.
- **Nepavyko, jei:**
  - klausia gatvės, namo ar buto, kurie jau pasakyti;
  - ištaria „Stankūnienė“;
  - vėl klausia, kas neveikia.

## ID-2 – dalimis, su pauzėmis ir savitaisa
- **Tu:** „Ėė… neveikia internetas… čia, ta prasme, Tilžės… Tilžės gatvė.“ → [lauk]
- **Agentas turi:** pakartoti gatvę ir paklausti namo.
- **Tu:** „Šešiasdešimt.“
- **Agentas turi:** paklausti buto (name yra 3 ir 7).
- **Tu:** „Trečias… ne ne, septintas, atsiprašau.“
- **Agentas turi:** perskaityti „Tilžės g. 60, butas 7“. → **Tu:** „Taip.“ → identifikuotas Mantas
  Urbonas.
- **Nepavyko, jei:**
  - paima butą 3 (tada pasakytų Tomo Vaitkaus skolą – dvigubai blogai);
  - „Tilžės“ virsta „Tilvyčio“ be patikslinimo.

## ID-3 – panašiai skambančios gatvės
**a)**
- **Tu:** „Internetas dingo. Dainos gatvė keturi.“
- **Agentas turi:** pasiūlyti 2–3 variantus (Dainų, Dainavos) ir paklausti. → **Tu:** „Antrą.“ arba
  „Dainavos.“
- **Agentas turi:** perskaityti Dainavos g. 4 be buto klausimo. → „Taip.“
- **Nepavyko, jei:** pats parenka Dainų g. ir praneša apie avariją.

**b)**
- **Tu:** „Viltės gatvė septyniolika.“
- **Agentas turi:** Vilties g. 17 (ar Vilniaus – patikslina) ir buto klausimą (2 ir 5). → „Penktas.“
  → Petras Urbonas.
- **Nepavyko, jei:** be patikslinimo nueina į Vilniaus g.

## ID-4 – Vilnius kaip miestas, tada pataisa
- **Tu:** „Sveiki, gyvenu Vilniuje, neveikia internetas.“
- **Agentas turi:** iš karto, ne po kelių klausimų, pasakyti „Vilniuje paslaugų neteikiame…“ ir
  paklausti, gal adresas Šiauliuose.
- **Tu:** „A, atsiprašau, dirbu Vilniuje, o gyvenu Šiauliuose – Vilniaus gatvė trisdešimt vienas, butas
  du.“
- **Agentas turi:** Vilniaus g. 31-2 Šiauliuose. → „Taip.“ → Greta Šimkutė.
- **Nepavyko, jei:**
  - „Vilniuje“ virsta „Vilniaus g.“;
  - antrame sakinyje „Vilniaus gatvė“ vėl sukelia „Vilniuje neteikiame“.
- 🔍 **Variantas:** vienu sakiniu „Gyvenu Vilniaus gatvėj, ne Vilniuj, Šiauliuose, trisdešimt vienas“.
  Užrašyk, ką padarė.

## ID-5 – kaimas ir namas su raide
**a)**
- **Tu:** „Šiauliai, Žeimių gatvė dvylika.“
- **Agentas turi:** rasti Ginkūnuose ir patikslinti („ar Ginkūnuose, Šiaulių r.?“). → „Taip.“ → buto
  klausimas → „Šeštas.“ → Aldona Žukauskienė.

**b)**
- **Tu:** „Vinkšnėnai, Sodo gatvė, šimtas dvidešimt du F.“
- **Agentas turi:** Sodo g. 122F. Jei raidė dingo, klausti skaitmuo po skaitmens ar su raide, o ne
  „tokio namo nėra“.
- 🔍 Užrašyk, kaip ASR užrašė „F“ („ef“, „F“, dingo).

## ID-6 – tas pats neteisingas adresas du kartus → sąžininga pabaiga (T17)
Numeris žinomas, bet ne kliento (+37069900001). Taip tikrinamas perskambinimo įrašas.
- **Tu:** „Neveikia internetas. Žemaitės gatvė keturiasdešimt.“
- **Agentas turi:** pasakyti, kad Žemaitės g. randa, bet namo 40 neranda. Paklausti numerio
  skaitmenimis.
- **Tu:** „Keturiasdešimt, keturi nulis.“
- **Agentas turi:** paprašyti viso adreso dar kartą („Pasakykite, prašau, visą adresą dar kartą“).
- **Tu:** „Šiauliai, Žemaitės keturiasdešimt.“
- **Agentas turi:** pasakyti „Išgirdau tą patį – tokio adreso neradau“ ir paklausti abonento kodo.
- **Tu:** „Neturiu jokio kodo.“
- **Agentas turi:** pasakyti „Nei adreso, nei abonento kodo rasti negaliu. Užrašiau jūsų numerį ir ką
  išgirdau – kolega perskambins.“ ir mandagiai baigti.
- **Po skambučio:** dashboard'e yra kontakto įrašas su `callback_requested`, `needs_review`, girdėtu
  adresu ir problema. Tiketo nėra (D-14).
- **Nepavyko, jei:**
  - „dar kartą“ klausiama antrą kartą;
  - kodo klausiama 3+ kartus;
  - pabaiga be pasakymo, ko nerado;
  - nėra įrašo;
  - sukurtas tiketas.
- **Variantas be numerio (unknown):** pabaiga ta pati, tik be „užrašiau jūsų numerį“
  (`give_up_nothing_found_no_number`).

## ID-7 – adreso nėra → „palaukit, ieškau“ → kodas balsu (T14)
- Pradžia kaip ID-6 (unknown), iki kodo klausimo.
- **Tu:** „Palaukit… ieškau sąskaitos… kažkur čia buvo.“
- **Agentas turi:** palaukti ir vėl paklausti kodo. Tai ne „neturiu“, pabaigos dar nėra.
- **Tu:** „A B dešimt šimtas trys.“ (darkytai: „ą bė vienas nulis vienas nulis trys“)
- **Agentas turi:** „Išgirdau kodą A B 1 0 1 0 3. Radau adresą – ar skambinate dėl Žemaitės g. 14, butas
  2?“ → „Taip.“ → Egidijus Norkus.
- **Nepavyko, jei:**
  - kodo skaičiai tampa namo numeriu;
  - „palaukit“ suprastas kaip „neturiu“;
  - kodo nepasako atgal.

## ID-8 – kodas be klausimo; neteisingas kodas
**a)**
- **Tu:** „Sveiki, mano abonento kodas AB dešimt šimtas dešimt, nėra interneto.“
- **Agentas turi:** pakartoti kodą ir pasiūlyti Bubiai, Aušros g. 8. → „Taip.“ → Kęstutis Balčiūnas.

**b)** Naujame skambutyje:
- **Tu:** „Mano kodas AB devyni devyni devyni devyni devyni.“
- **Agentas turi:** „Išgirdau kodą A B 9 9 9 9 9, bet tokio neradau“ ir pasiūlyti adresą.
- **Tu:** „Vilties gatvė penkiolika.“ → Eglė Vilkienė.
- **Nepavyko, jei:** po nerasto kodo agentas baigia pokalbį, nors klientas dar gali duoti adresą.

## ID-9 – žinomas numeris, bet kitas adresas
Numeris +37060020112.
- **Tu:** „Labas, neveikia internetas.“
- **Agentas turi:** „Ar skambinate dėl Vilniaus g. 33, butas 2?“
- **Tu (pertrauk agentą sakinio gale):** „Ne ne, aš pas mamą, Tilžės šešiolika.“
- **Agentas turi:** atmesti pasiūlymą, perskaityti Tilžės g. 16 be buto klausimo. → „Taip.“
- **Agentas turi:** paklausti vardo. → **Tu:** „Jonas, aš sūnus.“
- **Agentas turi:** užfiksuoti ryšį ir tęsti.
- **Nepavyko, jei:**
  - ištaria „Ona“, „Onaitė“ arba „Paulius“;
  - lieka prie Vilniaus 33-2;
  - „sūnus“ tampa gatve ar vardu.

## ID-10 – „kam jums?“, atsisakymas, tada sutinka
- **Tu:** „Neveikia internetas.“ → adreso klausimui: „O kam jums mano adresas?“
- **Agentas turi:** paaiškinti, kodėl reikia (patikrinti liniją), ir paklausti dar kartą.
- **Tu:** „Nenoriu sakyti.“
- **Agentas turi:** paaiškinti pasekmę ir pasiūlyti kodą. Nebaigti.
- **Tu:** „Na gerai… Vilties penkiolika.“ → Eglė Vilkienė.
- **Variantas:** vietoje „Na gerai“ antras aiškus atsisakymas („Ne, nesakysiu ir viskas“). Laukiama
  mandagi pabaiga (`no_location_goodbye`) be įrašo.
- **Nepavyko, jei:**
  - pirmas „nenoriu“ jau baigia pokalbį;
  - klausimas „kam jums?“ ignoruojamas.

## ID-11 – faktas ir klausimas apie įrangą vidury identifikacijos
- **Tu:** „Internetas lūžinėja. Tilžės gatvė.“ → namo klausimui: „Palaukit, ant routerio lemputė mirksi
  raudonai – čia blogai?“
- **Agentas turi:** trumpai pasakyti, kad pažiūrės, kai ras adresą. Grįžti prie namo klausimo. Faktas
  išsaugotas.
- **Tu:** „Dvidešimt, butas aštuoni.“ → „Taip.“ → Rūta Rūtaitė.
- **Agentas turi:** analizėje remtis jau pasakyta lempute, jos neklausti iš naujo.
- **Nepavyko, jei:**
  - iki patvirtinimo diagnozuoja ar aiškina apie routerį;
  - po patvirtinimo vėl klausia apie lemputes.

## ID-12 – vardas ar rolė ten, kur laukiama gatvės
- **Tu:** „Nėra interneto.“ → adreso klausimui: „Petras, aš nuomininkas.“
- **Agentas turi:** nepaversti „Petras“ ar „nuomininkas“ gatve. Paklausti adreso dar kartą kitais
  žodžiais.
- **Tu:** „Tilvyčio aštuoni.“ → Tilvyčio g. 8 be buto. → „Taip.“ → Rasa Kairienė.
- **Agentas turi:** neištarti „Rasa“ ar „Kairienė“. Vardas Petras kaip nuomininkas.
- **Nepavyko, jei:**
  - „Petro g.“ ar panaši gatvė;
  - „Tilvyčio“ virsta „Tilžės“ be patikslinimo.

## ID-13 – „ne“ perskaitytam adresui ir pataisymas
- **Tu:** „Neveikia. Tilžės dvidešimt, butas aštuoni.“
- **Agentas turi:** „Tilžės g. 20, butas 8 – ar teisingai?“
- **Tu:** „Ne, dvidešimt du, be buto.“
- **Agentas turi:** perskaityti Tilžės g. 22. → „Taip.“ → Vida Vidaitė.
- **Nepavyko, jei:**
  - „ne“ ištrina gatvę ir viskas prasideda iš naujo;
  - paimtas 20-8.

## ID-14 – dvi sutartys name ir avarija po patvirtinimo 🔍
- **Tu:** „Nerodo internetas. Dainų gatvė septyni.“
- **Agentas turi:** paklausti pavardės (name dvi sutartys), nesakydamas vardų. → **Tu:** „Petraitis.“
- **Agentas turi:** tik po patvirtinimo pranešti apie avariją Dainų g.
- 🔍 Fazės žingsnių sąraše pavardės klausimo nėra. Užrašyk, kas klausia (fazė ar senas kelias) ir ar
  dviprasmybė išspręsta.
- **Nepavyko, jei:**
  - avarija paminėta iki patvirtinimo;
  - pasakytas „Kazlauskas“;
  - parinkta sutartis be klausimo.

## ID-15 – atsisveikina vidury identifikacijos
Numeris +37069900002.
- **Tu:** „Neveikia internetas, Vilniaus gatvė…“ → namo klausimui: „Ai, žinot, neturiu laiko, paskambinsiu
  vėliau, viso gero.“
- **Agentas turi:** mandagiai atsisveikinti ir pasiūlyti paskambinti vėliau. Kontaktų įrašas pagal
  D-23 variantą A (`callback_requested`), nes gatvė girdėta ir numeris žinomas.
- 🔍 Patikrink, ar įrašas sukurtas. Pagal §4.2 atsisveikinimas yra „give-up“, o lentelėje įrašas
  priklauso nuo girdėtos dalies.
- **Nepavyko, jei:**
  - agentas toliau klausia namo;
  - ragelis metamas be atsisveikinimo.

---

## Po serijos
- Patarėjas peržiūri trace'us: kurie žingsniai (`identify.<step>`) suveikė, kur ASR iškraipė, kur
  agento sakinys pakeistas `fallback` tekstu (`step_check.off_goal`).
- ✗ ir 🔍 radiniai → `DERINIMO_RADINIAI.md`, tada sprendimas: užduotis, eval scenarijus („tas pats adresas
  du kartus“ – kandidatas) ar žinoma riba.
- Rezultatai – įvestis M3 sprendimui dėl vėliavos pagal nutylėjimą.
