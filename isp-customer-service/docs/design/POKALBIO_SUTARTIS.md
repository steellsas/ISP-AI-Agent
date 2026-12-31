# Pokalbio sutartis – kaip agentas kalba su klientu (v1.0)

> Vieta: `docs/design/POKALBIO_SUTARTIS.md`. Sprendimas **D-30** (`docs/DECISIONS.md`).
> Sutartis sujungia D-23 (fazė turi tikslą), D-24 (fazės forma), D-25 (bendras sluoksnis),
> D-26 (problema pakartojama), D-27 (reakcijų vykdytojas), D-28 (vizitas tik su sutikimu) ir
> D-29 (variklis skaito Reading) į vieną standartą. Pavyzdžiai paimti iš T27 gyvų skambučių.
> Ribos, priežastys ir kortelės sutikrintos su `develop` po T28/T29.

**Kam jis skirtas:**
- **užduotims:** kiekviena užduotis nurodo, kurią eilutę įgyvendina;
- **peržiūrai:** pakeitimas, kuris laužo kurią nors eilutę, yra peržiūros radinys;
- **gyviems testams:** kontrolinis sąrašas sudaromas pagal lenteles;
- **testams:** kiekviena reakcijų lentelės eilutė turi savo testą per `stage.plan`.

---

## 1. Pagrindinis principas – vienas ėjimas

Klientas kalba, o agentas į tai **reaguoja** ir **veda** pokalbį link dabartinės fazės tikslo.

```
klientas kalba
  ① SUPRASTI    supratimo sluoksnis → Reading (8 atsakymo rūšys + faktai su citata)
  ② UŽRAŠYTI    kas pasakyta ne laiku (vardas, adresas, simptomas, kada prasidėjo) → bendros pastabos
  ③ SUREAGUOTI  į tai, ką klientas ką tik pasakė: patvirtinti, atsakyti, pakartoti savais žodžiais
  ④ VESTI       vienas kitas fazės žingsnis: klausimas arba veiksmas
```

**Ėjimo forma:** `[trumpa reakcija, ne daugiau 1 sakinio] + [vienas klausimas arba vienas veiksmas]`.
- Reakcija niekada nebūna tuščia, kai klientas pasakė ką nors nauja („Supratau — nuo vakar vakaro.“).
- Per ėjimą užduodamas vienas klausimas. Du klausimai vienu metu draudžiami.
- Kas pasakoma, sprendžia variklis (fazė ir taisyklė su pavadinta priežastimi). LLM tik suformuluoja, kaip tai pasakyti.

---

## 2. Bendros taisyklės (visoms fazėms)

### 2.1 Reakcija pagal atsakymo rūšį (numatytoji; fazė gali ją pakeisti savo lentelėje)

| Rūšis | Kas tai | Numatytoji reakcija | Riba / išėjimas |
|---|---|---|---|
| YES | aiškus „taip“ į klausimą, į kurį atsakoma taip arba ne | priimti, kitas žingsnis | – |
| NO | aiškus „ne“ | priimti; jei klausimas tikslino reikšmę, paklausti teisingos | – |
| VALUE | reikšmė laukiamam laukui | tikra (registre arba aiški) – pakartojama kitame klausime; spėta – „… — ar teisingai?“ | perklausimų riba |
| QUESTION | klientas klausia | jei sakinyje yra ir atsakymas, jis užrašomas pirmas; tada **atsakyti** (trumpai, tik iš faktų) ir grįžti prie fazės klausimo. „Ką daryt?“ atsako pats kitas žingsnis; „Tu robotas?“ – ▶ „Taip, esu dirbtinis intelektas.“ (T50) | klausimų riba (pvz. `debt_offer_explain_max` 3, `handover_offer_explain_max` 2); šalutinių temų iš eilės – `side_topic_streak_max` 3, tada grįžtama prie reikalo |
| REFUSAL | nenori ar neatsakys | gerbti; pasiūlyti kitą kelią arba pasakyti, ko be to negalime | antras atsisakymas → išėjimas (pvz. `ident_refusals_max` 2) |
| FAREWELL | nori baigti | „Ar tikrai baigti?“, jei liko neatlikta, kas klientui svarbu (atviras gedimas, tiketas); kitaip atsisveikinti. Pasisveikinimas („Labadienas“) niekada nėra atsisveikinimas. Taisymo viduryje atsisveikinimas, kurio žodžiuose nėra (išgirdo tik modelis, „Likiu šau“), → „Atsiprašau, neišgirdau.“ + tas pats klausimas (T53) | antras neaiškus iš eilės → „Ar tikrai baigti?“ |
| OTHER_ANSWER | atsakė į kitą klausimą arba pasakė faktą ne laiku | faktą užrašyti į pastabas, trumpai patvirtinti (▶ „Užsirašiau numerį.“, ▶ „Užsirašiau, kad persikraustėte.“), užduoti klausimą, kurio eilė. Faktas panaudojamas savo eilėje ir to paties neklausiama: numeris registruojant perskaitomas „Užrašiau … — ar teisingai?“, laikas neklausiamas (T50) | galioja aiškus pataisymas („ai ne“, „apsirikau“, „dabar dega“); nepaaiškintas pasikeitimas perklausiamas vieną kartą (D-05), o likus neaiškumui nė viena reikšmė nelieka užrašyta ir eina tikslinimo laiptai (T46); pakeitus adresą ar vėl atidarius „išspręstą“ skambutį numeris ir laikas išvalomi |
| *prašo* (D-32, T50) | „sujunkit su žmogumi“, „užregistruokit meistrą“ | žmogus: ▶ „Sujungti su žmogumi negaliu, bet galiu užregistruoti, kad kolega jums paskambintų artimiausią darbo dieną. Kodėl…?“; meistras: ▶ „…kam jo reikia?“ (kai pasakyta kodėl, neklausiama) → priežastis į tiketą → „Tęsiame kartu, ar registruoti?“. Neatpažintam pasakoma, kam reikia adreso | antras prašymas → registruojama; neaišku `person_unclear_max` 1, klausimų `person_explain_max` 2 → tęsiamas žingsnis; neatpažintas pakartojo → įrašas peržiūrai, be tiketo (D-14) |
| *laukia* (T45) | „palaukit“, „einu“, „dar ne prie jo“, „taip, palauk“ | ▶ „Gerai, palauksiu.“, iš eilės vėl – ▶ „Gerai, neskubėkite.“; klausimas lieka tas pats, niekas neužrašoma. Tai ne „ne“ ir ne „negaliu“. Po laukimo pasakyta reikšmė galioja („palauk… veikia“) | `step_doing_max` 3 iš eilės, tada žingsnio pagalba arba tas pats klausimas |
| UNCLEAR | nesuprasta | gedimo klausimai – **tikslinimosi laiptai** (T48, žemiau); kitos fazės – perklausti **kitais žodžiais** arba pasiūlyti pasirinkimą („internetas ar televizija?“) | gedimo klausimai – ④ laiptelis; nauja informacija pradeda iš naujo, `clarify_rounds_max` 3 ratai. Kitos fazės – 2 kartus → fazės išėjimas (pvz. `problem_confirm_max_asks`, `debt_offer_clarify_max` 2). Neaišku niekada nėra „ne“ |
| *padėjo ragelį* | – | sprendžiant → `TIKETAS(nebaigtas)` (peržiūra ir perskambinimas); variklis jau nusprendė registruoti → tiketas su **ta pačia priežastimi** (T49), be priežasties → `TIKETAS(padejo_rageli)`; ta pati problema jau turi atvirą tiketą → pastaba jame (`call_record/finalizer.py`) | – |
| *tyla / triukšmas* | ASR fantomas | ėjimu nelaikoma | – |
| *ASR neveikia* | kalbos atpažinimas negrąžino žodžių (klaida, limitas, laikas) | dalis išgirsta → „Išgirdau: „…“, o toliau nutrūko. Pasakykite tik pabaigą.“; nieko → „Atsiprašau, neišgirdau.“ + paskutinis agento klausimas (T38) | `asr_wait_max_s` 4 s; `asr_lost_max` 2 iš eilės, trečią kartą sąžininga pabaiga: neišspręstas gedimas → `TIKETAS(nebaigtas)` ir tai pasakoma |

**Mišrus ėjimas** („Ne, mano vardas Jonas, internetas neveikia“): visos dalys skaitomos ir užrašomos, į kiekvieną reaguojama (T50). Tvarka: atsakymas užrašomas → trumpa reakcija į klausimą, prašymą ar faktą → klausimas, kurio eilė. Klausimas atsakymo neištrina.

**Vienakryptis žingsnis** (registruoti, baigti pokalbį, laikyti išspręstu; D-32, T45) daromas tik iš žodžių, kurie galioja:
klientas jų pats neatšaukė („Dega… ai ne, čia televizorius“, „Taip, palauk“), jie neabejojantys ir apie tą patį daiktą
(„Veikia televizorius“ nėra „internetas veikia“). Taip pat saugomas įrenginio pririšimas linijoje (T53): „nežinau, kažką keičiau“ → „Ar gerai supratau, kad pasikeitėte routerį?“, pririšama tik po „taip“. Pasiūlymas ar atsisveikinimas perklausiamas **vieną kartą**; po antro
neaiškaus atsakymo į pasiūlymą neregistruojama, lieka tas pats žingsnis, o neaiškus atsisveikinimas antrą kartą priimamas.
Neaiškus „veikia“ tikslinamas laiptais ir niekada nelaikomas išspręstu. Sutikimas („gerai“) į prašymą ką nors padaryti yra laukimas, ne rezultatas.

**Tikslinimosi laiptai** (T48) – viena tvarka visiems gedimo dalies klausimams, neaiškiam atsakymui:

| Laiptelis | Ką agentas sako | Pavyzdys |
|---|---|---|
| ① primena | ką klientas pasakė ir ar kalbama apie tą patį; kai nėra ko priminti, pradedama nuo ② | „Sakėte, kad internetas veikia. Kalbate apie internetą telefone?“ |
| ② duoda pasirinkti | galimus atsakymus | „Puslapiai atsidaro greitai, lėtai ar visai neatsidaro?“ |
| ③ klausia kitu būdu | ko dar nesupranta ir ką pažiūrėti | „Dar nesuprantu, ar internetas veikia. Atidarykite bet kurį puslapį ir pasakykite, ką matote.“ |
| ④ išeina | ko nepavyko išsiaiškinti; tas pats įrašoma į tiketą | „Nepavyko išsiaiškinti, ar internetas jums dabar veikia. Perduosiu kolegai, jis jums paskambins.“ |

- Per kliento ėjimą kylama daugiausia vienu laipteliu; tas pats sakinys nesakomas du kartus iš eilės, nebent klientas prašo pakartoti.
- „Palaukit“ ir kliento klausimas laiptelio nekelia. Naujas faktas ar reikšmė pradeda laiptus iš naujo.
- Primenama tik tai, kas pasakyta ir neatšaukta. „Taip“ į ① patvirtina reikšmę, „ne“ ją išmeta; plikas „taip“ į ② nieko nepasirenka.
- ④: jei kortelė gali tęsti be atsakymo, tęsia su prielaida ir įrašo, ko neišsiaiškinta; jei ne – `TIKETAS(neaiskus_rezultatas)`
  („ar veikia?“) arba `TIKETAS(nesusikalbame)` (kiti). Meistras, vizitas ar laikas nežadami, „meistrą ar pabandome kartu?“ neklausiama.
- „Lėtai“ yra atsakymas: ne „išspręsta“, o peržiūra su „veikia, bet lėtai“.
- Žingsniai kliento telefone ar kompiuteryje lieka kantresni: sakomi kitais jų pačių žodžiais, `guided_*` ribos.

### 2.2 Agentas visada
1. **Pakartoja tai, ką suprato**, kai tai lemia tolesnę eigą: problemą, adresą, vardą, sumą. Nepaneigta laikoma priimta. Spėta tikslinama atskiru klausimu.
2. **Atsako į kliento klausimą** prieš grįždamas prie savojo.
3. **Pasako, kas bus toliau**, kai keičiasi fazė („Dabar patikrinsiu jūsų liniją.“). Tai sakoma tik tada, kai darbas tikrai prasideda.
   **[trūksta]** fazės perėjimo frazės (K1) kode nėra; šiandien yra tik modulių `announce` frazės (pvz. prievado perkrovimas).
4. **Pastebi progresą:** nauja informacija atstato skaitiklius. Agentas nepasiduoda anksčiau už klientą (D-23, T21).
5. **Baigia aiškiai:** klientas žino, kas padaryta, kas bus toliau ir kada (jei laikas yra faktuose).
6. **Pasako, ką išgirdo ar suprato ir ko dar trūksta**, kai ko nors neišgirdo ar nesuprato: klientas kartoja tik trūkstamą dalį, ne viską nuo pradžių (Andrius, 2026-12-21).
   ASR klaidai tai yra (T38). **[trūksta]** variklio „Nesupratau…“ frazėms (vardas, adresas, numeris, žingsniai).

### 2.3 Agentas niekada
1. **Nežada žmogaus, skambučio ar vizito be tiketo** (#116). Žmogus pasiekiamas tik per registraciją.
2. **Neišgalvoja faktų ir laikų** („ryšys atsistatys per valandą“, #116). Laikas sakomas tik tas, kuris yra faktuose (avarijos ETA).
3. **Nesako sąskaitos ar paslaugos duomenų**, kol identifikacija nebaigta.
4. **Nepradeda analizės garsiai** („Tuoj patikrinsiu ryšį…“) ir nesako rezultato, kol identifikacija nebaigta (#114). Fone tikrinti galima, sakyti ne.
5. **Nekartoja tos pačios žinios antrą kartą** (#117: skola pakartota 4 kartus). Nebent klientas paprašo.
6. **Nesako „Geros dienos!“**, jei pokalbis nesibaigia (#117).
7. **Nespėja problemos iš pliko „neveikia“** (#111). Jei neaišku, klausia.
8. **Neperjungia gyvai** (sprendimas: žmonės tik per tiketą).
9. **Nepriima veiksmo** (registruoti, uždaryti) **iš klausimo** („O kodėl taip yra?“ ≠ sutikimas, B).

### 2.4 Vienas klausimas – vienas savininkas (T27 antras ratas: #121–#124, #126, #130)

```
ėjimas:  atviras klausimas (VIENAS, jo savininkas – dabartinė fazė)
  kliento sakinys ─► Reading
    ├─ atsakė į MANO klausimą ──► handler, klausimas uždaromas
    ├─ klausė ──────────────────► atsakyti + tas pats klausimas
    ├─ ne / neaišku ────────────► perklausti kitais žodžiais (riba)
    └─ šalutiniai faktai ───────► tik į pastabas; VEIKSMO nesukelia, kol jų fazė neatidaryta
```

1. **Klausimą atidaro tik dabartinė fazė.** Fone dirbantys dalykai (Case, tiketo dialogas, analitikas)
   klausimų neatidaro ir kliento atsakymų neperima, kol kita fazė dar atvira (#121, #122).
2. **Kiekvienas klausimas turi handler'į** visoms rūšims iš 2.1, būtinai QUESTION, FAREWELL ir mišriam
   ėjimui („Ne, Tomas“). Tai tikrina testas (`dispatch.check()`), o ne peržiūra (#124, #130).
   `dispatch.check()` tikrina handler'į kiekvienai rūšiai ir mišriam ėjimui (T31: kiekvienas klausimas
   deklaruoja savo arba `BY_KIND`); **[trūksta]** Case klausimai (`case_rule.py`, N3), kurie dar
   neregistruoti `dispatch` sąraše (Case savininkas knygoje, D-31, bet tekstą skaito pats).
3. **Ėjimo pabaigoje žinoma, ar atsakyta.** Neatsakytas klausimas perklausiamas, kol pasiekiama riba;
   tada fazės išėjimas su pavadinta priežastimi. Knyga ėjimo pabaigoje žymi `answered` / `asked_again`;
   kiekvieno klausimo riba `limits.yaml`, o klausimas, perklaustas daugiau nei `question_asks_max`
   kartų iš eilės, testuose yra klaida (`asked_over_cap`, T31).
   Klausimas, kurio klientas neišgirdo (nutrauktas ar iškritęs iš atsakymo), plikų „taip“, „ne“,
   „turiu“ nepriima ir užduodamas vėl, vieną kartą ir savo ribos nenaudodamas; jei tą patį klausimą
   klientas girdėjo ankstesniame atsakyme, ankstyvas „taip“ galioja; „ne, aš sakiau …“ taiso ankstesnį atsakymą, o ne atsako (T53).
4. **Faktas, išgirstas atsakant į kitą klausimą, yra „nugirstas“.** Jis gali tik pakeisti klausimų eilę,
   bet negali atmesti kortelės ar pradėti registracijos, kol klientas jo nepatvirtina (#121).

### 2.5 Agentas pasakoja, ką daro ir kodėl

Formulė: `[ką patikrinau] + [ką tai reiškia / ką manau] + [ką darysime ir kodėl]`.

> „Patikrinau liniją – iki routerio ryšys geras, bet srauto nėra. Panašu, kad routeris pakibęs.
> Dabar jį perkrausime iš maitinimo – tai dažniausiai padeda.“

| Kada | Kas pasakoma |
|---|---|
| Įeinant į analizę | ką patikrinau, ką radau |
| Hipotezė pasikeičia (kortelė atmesta, imama kita) | „Tai nepadėjo, vadinasi, ne X. Dabar patikrinsime Y, nes…“ |
| Prieš kiekvieną naują žingsnį | kodėl šis žingsnis (`needs.why`, modulio paaiškinimas) |
| Prieš tiketą | ką patikrinome, ko telefonu nepavyko, ką darys meistras |

- Pasakojimą sudaro **variklis** iš Case (faktai, kortelės, `explain`, `needs.<faktas>.why` per `case.reason_for`). LLM tik suformuluoja.
  ✓ T32: linijos išvada prieš pirmą klausimą, kai kortelė dar nenusistovėjusi; atmesta kortelė pasakoma prieš
  naują kryptį (`case.pivot.*` + `verdict.<gedimas>.not`); kiekvienas klausimo ar nurodymo žingsnis turi
  `step_why` arba `needs.why` (testas); suvestinės priežastys – `knowledge/narration.yaml`.
- Priežastis visada imama iš faktų, ne iš šablono, kuris jai netinka (#131: „pasirinkote specialistą“).
  ✓ T32: „pasirinkote“ tik su kliento pasirinkimo faktu (`chosen`).
- Ilgis toks pat kaip ėjimo formoje: ne daugiau 2 trumpų sakinių prieš klausimą.

---

## 3. Fazės

```
1. KODĖL SKAMBINA ─► 2. KAS KLIENTAS ─► 3. ANALIZĖ ─► 4. SPRENDIMAS ─► 5. UŽDARYMAS
```
Fazės persidengia (D-25): kiekviena kito fazei skirtą faktą užrašo į pastabas, bet savo klausimą klausia tik tol, kol jos tikslas nepasiektas. Ne gedimo priežastys (sąskaita, tiketo būsena, persikraustymas, atjungimas, pageidavimas, „ne mūsų“) turi savo trumpą kelią, bet eilė ta pati: **priežastis → identifikacija → atsakymas**.

### 3.1 Kodėl skambina (intake)

| | |
|---|---|
| **Tikslas** | Priežastis iš katalogo (`intents.yaml`) aiški, **pakartota** klientui ir nepaneigta |
| **Renka (pastabos)** | kada prasidėjo, kas tai sukėlė, simptomai, įranga, ką klientas jau bandė, kitos problemos |
| **Keliai** | 1) aiški frazė su objektu → pakartojimas („Supratau — neveikia internetas.“); 2) neaiškus daiktas → pasirinkimas („Kas neveikia — internetas ar televizija?“); 3) neaiški istorija → spėjimas su „ar teisingai?“ (T25) |
| **Baigta, kai** | priežastis pakartota ir klientas jos nepaneigė |
| **Išėjimas** | neaiški tik paslauga → po `problem_service_asks_max` (2) tikrinama linija (`internet_down`); problemos nėra → po `problem_gate_max_turns` (4) tuščių ėjimų mandagus uždarymas (`no_problem_goodbye`). Paslauga be kortelės (TV) → identifikacija, tada `TIKETAS(neaiskus_gedimas)` |
| **Specifinė reakcija** | adresas ar vardas → pastabos, klausimas lieka tas pats; dvi problemos → abi į pastabas, pirma ta, kurią klientas pasakė pirmą (žr. K2) |
| **Pavyzdys ✗** | #111: „Neveikia tas jūsų daiktas“ → iškart „internetas“, klausiamas adresas |
| **Užduotis** | T25 ✓, T28 ✓ (trigeriai, pasirinkimas, pakartojimas, #111); **[trūksta]** simptomų pastabos, kad analizė neklaustų iš naujo (fazių rėmas) |

### 3.2 Kas klientas (identifikacija)

| | |
|---|---|
| **Tikslas** | Sutartis rasta ir patvirtinta: **adresas + vardas** (+ savininkas, jei vardas nesutampa ir ryšys dar nepasakytas). Rezultatas, taip pat skola ir avarija, sakomas tik po to (T53) |
| **Renka** | adreso dalys (lokalumas → gatvė → namas → butas), abonento kodas, vardas, ryšys su savininku |
| **Keliai** | 1) žinomas numeris → pirma telefono adreso pasiūlymas; 2) adreso kopėčios pagal registrą; 3) abonento kodas |
| **Baigta, kai** | adresas patvirtintas registre **ir** vardas patvirtintas (ir savininkas, jei reikia) |
| **Išėjimas** | variantas A: atgalinio skambučio įrašas su tuo, kas išgirsta (D-14, D-23) |
| **Specifinė reakcija** | tikra dalis pakartojama kitame klausime; spėta (tik iš modelio, ne registre) neveda klausimo (#115); vardas imamas tik iš sakinio su vardo žymeniu (#113) |
| **Pavyzdys ✗** | #114: rezultatas ir „ar galite prieiti prie routerio?“ pasakyti prieš savininko klausimą |
| **Užduotis** | T19–T24 ✓, T28 ✓ (vardas ir savininkas į tikslą, #113–#115, #120); T31 (atsakymą skaito tik identifikacijos klausimas, #121, #122) |

### 3.3 Analizė (kodėl neveikia)

| | |
|---|---|
| **Tikslas** | **Verdiktas** (kortelė, `verdicts.yaml`): kodėl paslauga neveikia |
| **Renka** | telemetrija (tyliai, pirma), kliento stebėjimai (lemputės, laidai, įrenginiai) pagal kortelės žingsnius; skaito 3.1 pastabas ir neklausia to, kas jau pasakyta |
| **Keliai** | 1) telemetrija iškart duoda verdiktą (skola, avarija, tinklo gedimas) → 4 (pranešimas); 2) kortelės žingsniai su klientu; 3) trūkstamas faktas → kita formuluotė, kitas klausimas arba telemetrija |
| **Baigta, kai** | verdiktas yra |
| **Išėjimas** | kelių nebėra → santrauka klientui („patikrinome X, nepavyko sužinoti Y, greičiausiai Z“) → tiketas (D-28) |
| **Specifinė reakcija** | problema pasikeitė („Man televizija neveikia“) → „Supratau — neveikia televizija, ne internetas?“ → keičiama kortelė (#112); „nežinau“, „negaliu“ → kitas kelias, ne kartojimas |
| **Pavyzdys ✗** | #112: TV laikomas įrenginiu, toliau „ar televizorius prisijungęs prie Wi-Fi“ |
| **Užduotis** | **N3 = ši fazė** (`case_rule.py` D-27 etapai: išskaidyti → supratimas per sluoksnį → reakcijos į fazės YAML) |

### 3.4 Sprendimas

| | |
|---|---|
| **Tikslas** | Klientas turi vieną iš trijų: **veikia** (patikrinta), **užregistruota** (tiketas su kontaktais) arba **žino** (skola, avarija: kas ir kas toliau) |
| **Keliai** | 1) vedamas pataisymas („perkraukite maršrutizatorių“) → patikra telemetrija; 2) tiketas: tinklo gedimas automatiškai, vizitas tik su sutikimu (D-28); 3) pranešimas: skola (ginčas → faktai → pasiūlymas, T26), avarija (ETA iš faktų) |
| **Baigta, kai** | patikra rodo, kad veikia, tiketas užregistruotas ir perskaitytas atgal, arba žinia pasakyta ir suprasta |
| **Išėjimas** | pataisymas nepadėjo (`verify`, verdikto vėliava `unresolved_after_fix`) → `on_fail` arba kita kortelė; nebeliko → `TIKETAS(sprendimas_baigtas / telefonu_nepataisoma)`, kurį variklis keičia: kartu nueitos visos kopėčios → `visi_veiksmai`, linija rodo „veikia“, o klientas sako „ne“ → `linija_veikia`, gedimo nustatyti nepavyko → `neaiskus_gedimas` (abu – kolegos peržiūra, T49; `case_rule._escalate`); klientas negali dabar → modulis `homework` arba atgalinis skambutis, nežino kada → `TIKETAS(klientas_negali)` (kolegos peržiūra); ne namie, bet prašo meistro ir patvirtina → `TIKETAS(klientas_praso)` (T49) |
| **Specifinė reakcija** | prašo žmogaus → „Perduoti galiu tik per registraciją — užregistruoti?“ (#116); klausimas į pasiūlymą → atsakyti ir paklausti dar kartą, bet ne kaip sutikimas (B) |
| **Užduotis** | T26 ✓ (skola), T29 ✓ (#116, pažadų sargas); T31 ✓ (#123 atsisakymas registracijai, #126 „galiu dabar“, B) |

### 3.5 Uždarymas

| | |
|---|---|
| **Tikslas** | Pokalbis baigiasi aiškiai: santrauka, kitos problemos iš pastabų, atsisveikinimas |
| **Keliai** | 1) kitos problemos pastabose → „Minėjote dar televiziją — patikrinti?“; 2) „Ar dar kuo galiu padėti?“ **vieną kartą**; 3) atsisveikinimas |
| **Baigta, kai** | atsisveikinta |
| **Išėjimas** | po sprendimo: `closing_max_turns` (2) ėjimai, tada ragelis; po žinios (skola, avarija): `wrap_turns_max` (3) ėjimai, tada vienas registracijos pasiūlymas, atsisveikinimas tik po atsisakymo ar išnaudotų pasiūlymų (`news_handover_offers_max` 2) |
| **Specifinė reakcija** | „Nežinau“ į „Ar dar kuo?“ → trumpas uždarymas, ne žinios kartojimas; „Nebenoriu kalbėti“ → baigti |
| **Pavyzdys ✗** | #117: 10 ėjimų, skola ×4, „Geros dienos!“ ir pokalbis tęsiasi |
| **Užduotis** | T23 ✓, T29 ✓ (#117 riba); T31 ✓ (#124 „Ne, <vardas>“ nėra atsisakymas, #130 klausimas po „Ar dar kuo?“) |

---

## 4. Kaip tai virsta kodu

```
Šis dokumentas (elgsena žmonių kalba)
   ├─ 2.1 lentelė ─► bendras sluoksnis: AnswerKind → numatytoji reakcija (D-25, D-27 veiksmai:
   │                 say · reask · confirm · explain · assume · offer_homework · callback · escalate · exit)
   ├─ 2.3 „niekada“ ─► kalbos sargas (speak/guard.py) + variklio sargai (taisyklė su priežastimi)
   ├─ 3.x fazė ─────► <fazė>.yaml (D-24: goal · done_when · reads · notes · behaviour · speak · exit)
   │                 + <fazė>_phase.py (mechanika); specifinės reakcijos YAML
   └─ kiekviena eilutė ─► testas per stage.plan + gyvo skambučio scenarijus
```

**Darbų eilė pagal sutartį** (ta pati kaip `docs/ROADMAP.md` Stage 2):
1. T28 (3.1 + 3.2) ir T29 (3.4 + 3.5) ✓.
2. **T30** – ši sutartis ir D-30.
3. **N4a** (T33) – legacy kelio ir `UNDERSTANDING` jungiklio šalinimas ✓.
4. **T31 „klausimo savininkas“** (2.4): #121–#124, #126, #130, B.
5. **T32 „pasakojimas iš Case“** (2.5): #131.
6. Lygiagrečiai: smulkių pataisų paketas (#125, #127, #129, #132, „koks“) ir balso užduotis (#128, #119; numeris vėliau).
7. Gyvų skambučių ratas pagal šias lenteles.
8. **Fazių rėmas:** vienas fazės YAML formatas (D-24) ir bendra 2.1 lentelė kaip kodas; ant to intake (3.1 su simptomų pastabomis), sprendimas ir uždarymas (3.4, 3.5).
9. **N3 = analizės fazė (3.3):** D-27 etapai; TV ir #112 čia.
10. **N4b:** lemos ir CI patikra, kad `decide/` neskaito teksto.

---

## 5. Sprendimai K1–K12 (Andrius pritarė visoms rekomendacijoms; K8–K12 – 2026-12-21, T37)

| # | Klausimas | Sprendimas |
|---|---|---|
| K1 | Ar keičiant fazę agentas garsiai pasako, ką darys („Dabar surasiu jūsų sutartį“, „Dabar patikrinsiu liniją“)? | **Taip**, trumpai, tik kai darbas tikrai prasideda |
| K2 | Dvi problemos vienu metu (internetas ir TV) | Pirma ta, kurią klientas pasakė pirmą; antra lieka pastabose ir uždarymo metu pasiūloma |
| K3 | Ne gedimo priežastys (sąskaita, tiketo būsena): ar irgi identifikacija prieš atsakymą? | **Taip**, kai atsakymui reikia sąskaitos duomenų; bendri klausimai (DUK) atsakomi be identifikacijos |
| K4 | Bendras klientų klausimas (DUK) fazės viduryje | Atsakyti trumpai ir grįžti prie fazės klausimo (QUESTION eilutė) |
| K5 | Piktas ar skubantis klientas („tiesiog atsiųskite meistrą“) | Fazių nepraleidžiame, bet trumpiname: analizė tik telemetrija, tada tiketas su sutikimu. **[trūksta]** atskiro kelio kode nėra; šiandien prašymas meistro → `klientas_praso` po `escalate.only_after` (6.4) |
| K6 | Kreipimasis vardu | Vieną kartą po identifikacijos ir per atsisveikinimą, ne kiekviename sakinyje. Po identifikacijos – „Malonu, X!“ (`decide/rules/reply.py`); **[trūksta]** vardas atsisveikinime (`closing.goodbye` be vardo) |
| K7 | Kur dokumentas gyvena | `docs/design/POKALBIO_SUTARTIS.md` (LT, kaip demo/testing) + D-30 `DECISIONS.md` (EN, trumpai su nuoroda) |
| K8 | Vardas sutampa su sutarties savininku | „Ar teisingai?“ nebeklausiama. Tik **tikslus** sutapimas (raidžių dydis, diakritika ir linksnis nesvarbu); panašus ar iškraipytas vardas tikslinamas kaip iki šiol, savininko vardas nesakomas (#78 privatumas). Paprieštaravus kitame ėjime („Ne, mano vardas Jonas“) vardas tikslinamas. T41 ✓ |
| K9 | Ar agentas gali prabilti pirmas, ne po kliento ėjimo | **Taip**, tik žingsnio metu: linijoje pamato kliento veiksmą („Matau, kad prijungėte kompiuterį.“) arba baigia savo darbą („sekundėlę“). Kliento ėjime linijos pokytis jau baigia žingsnį, o po savo veiksmo agentas tame pačiame ėjime eina iki patikros (✓ T39). **[trūksta]** prabilti pačiam tylos metu – iškelta iš T39 į atskirą užduotį |
| K10 | Kada klausti „Ar kitame įrenginyje internetas veikia?“ | Iškart, kai žinomas neveikiantis įrenginys, prieš kopėčias: „Supratau — internetas neveikia telefone. O kitame įrenginyje internetas veikia?“ Veikia → „Vadinasi, routeris veikia, bėda telefone.“; niekur → routeris; kito nėra / nežino → įrenginio kopėčios be išvados apie routerį; „nebandžiau“ → vieną kartą „Pažiūrėkite… — ar ten internetas veikia?“; „pažiūrėsiu“ → „Gerai, palauksiu.“ (✓ T40) |
| K11 | Kiek pasakyti apie skolą | Trumpai: paslauga ribota dėl dviejų neapmokėtų mėnesių (mėnesiai iš faktų). Suma ir paskutinis mokėjimas – tik klientui paklausus; iki tol jų nemato ir modelis. T41 ✓ |
| K12 | Kiek veiksmų viename nurodyme | **Vienas** veiksmas ir, jei reikia, vienas klausimas apie jo rezultatą („Nubraukite pirštu žemyn. Ar matote mygtukus?“). Telefonui ir kompiuteriui pirma klausiama sistema („Koks jūsų telefonas — Samsung ar kitas Android, ar iPhone?“); routerio perkrovimas – du ėjimai. Statinis testas tikrina, kad nė vienas nurodymas neturi dviejų veiksmų (✓ T40) |

---

## 6. Pokalbio srautai pagal fazes

Žymėjimas schemose: `{…}` – sąlyga (if), `↺` – ciklas su riba iš `limits.yaml`,
`▶` – agento veiksmas, `TIKETAS(priežastis)` – registracija su priežastimi iš `registracija.yaml`.
**[trūksta]** – taip turėtų būti, bet šiandien kode to nėra.

### 6.0 Kas atsakingas už supratimą

Kiekvieną kliento sakinį skaito kopėčios: pigiai ir tikrai pirmiausia, modelis tik prireikus.

```
kliento sakinys
  │
  ├─① taisyklių skaitytuvai (understanding/rules, perceive fast_read)  be LLM
  │     trumpi atsakymai: taip/ne, adresas, telefonas, ačiū/viso gero, modulio žingsnio atsakymai
  ├─② LLM skaitytuvas (rolė reader)       tik kai taisyklės nežino; grąžina rūšį + citatą
  ├─③ validatorius                        citata turi būti kliento žodžiuose; vien modelio
  │                                       „ne/atsisakau“ negrįžtamam veiksmui → UNCLEAR
  ▼
Reading (rūšis, reikšmė, citata, šaltinis, pasitikėjimas)
  ▼
VARIKLIS: tos fazės klausimo handler'is pagal rūšį  →  sprendimas
  ▼
KALBĖTOJAS (LLM): tik suformuluoja, ką nusprendė variklis; sargas (guard) išmeta pažadus be pagrindo

šalia: ANALITIKAS (kas 3 ėjimus, fone) – tik signalai varikliui, pats nieko nedaro
       INTAKE KLASIFIKATORIUS – L1 žodžių sąrašai, L2 LLM: ≥0.8 imama, 0.5–0.8 „Ar gerai suprantu…?“, <0.5 klausiama dar
```

| Kas | Atsako už | Neatsako už |
|---|---|---|
| Taisyklių skaitytuvai | greitą ir tikrą trumpų atsakymų skaitymą | nieko nesprendžia |
| LLM skaitytuvas | laisvą kalbą, kai taisyklės nežino | negrįžtamus veiksmus be kliento žodžių |
| Validatorius | kad reikšmė tikrai pasakyta | – |
| **Variklis** | **visus veiksmus** (klausti, tikrinti, registruoti, uždaryti) | formuluotę |
| Kalbėtojas | žodžius | veiksmus, pažadus, laikus |

**Kaip žinoti, ar agentas suprato gerai** – trys lygiai:

| Lygis | Kaip | Kur matyti |
|---|---|---|
| Pokalbio metu | agentas pasako atgal (D-26 „Supratau – …“), abejonė → „… – ar teisingai?“; klientas gali pataisyti | pats pokalbis |
| Po skambučio | kiekvienas skaitymas trace'e `understanding_reading`: rūšis, šaltinis (rule/llm), citata, pasitikėjimas | dashboard, `logs/` |
| Testais | golden rinkinys (`perception/run.py --reading`, T29: 215/232), eval scenarijai (162/162), gyvų skambučių ratai (T27) | `logs/eval/history.jsonl` |

**[trūksta]** metrika pagal fazę: kiek ėjimų baigėsi UNCLEAR, kiek kartų klientas taisė („Ne, aš sakiau…“),
kiek sprendimų rėmėsi vien LLM. Tai parodytų, kurioje fazėje supratimas silpniausias.

### 6.1 Visas skambutis – nuo pasisveikinimo iki pabaigos

```mermaid
flowchart TD
  G["▶ Pasisveikinimas<br/>(caller ID = tik kandidatas)"] --> S["Klientas kalba"]
  S --> R{"Kodėl skambina?<br/>(intake)"}
  R -->|"neaišku / tik 'neveikia'"| Q["▶ Patikslinantis klausimas"] --> S
  Q -.->|"↺ problem_gate_max_turns 4"| X1["▶ Nesusikalbame → uždarymas"]
  R -->|"interneto gedimas<br/>(neveikia / lėtas)"| SOLVE
  R -->|"TV gedimas"| SOLVE
  R -->|"sąskaita, sutartis, atjungimas,<br/>persikraustymas, pageidavimas"| REG
  R -->|"tiketo būsena"| ANS
  R -->|"ne mūsų sritis<br/>(kompiuteris, programos, kita įmonė)"| NO["▶ Ribos atsakymas:<br/>ką galime ir ko ne<br/>(be identifikacijos)"]
  R -->|"tik pasikalbėti"| CH["▶ Šiltas atsakymas,<br/>pasakoma sritis"]

  SOLVE["solve"] --> ID1["IDENTIFIKACIJA"] --> AN["ANALIZĖ"] --> SO["SPRENDIMAS"] --> CL
  REG["register"] --> ID2["IDENTIFIKACIJA"] --> T1["▶ Kliento žodžiai į tiketą,<br/>kontaktai → TIKETAS(ne_musu_klausimas)"] --> CL
  ANS["answer"] --> ID3["IDENTIFIKACIJA"] --> A1["▶ Atsakymas iš duomenų<br/>(būsena, laikas)"] --> CL
  NO --> CL
  CH --> CL
  CL["UŽDARYMAS"]
```

Pastaba dėl „IT support“: agentas sprendžia tik interneto ir TV gedimus. Įrenginio dalykai, susiję su
internetu (telefonas neprisijungia prie Wi-Fi), sprendžiami analizėje (kortelė `healthy_to_router`).
„Kompiuteris lėtas“, „neveikia Word“ – ribos atsakymas; po diagnozės, kai bėda kliento įrenginyje,
siūloma mokama meistro pagalba (`kliento_pagalba`, su sutikimu).

### 6.2 Fazė 1 – kodėl skambina (intake)

```
klientas pasako problemą
  │
  {L1 žodžiai atpažino?} ──taip──► tipas aiškus ───────────────────────────────┐
  │ ne                                                                         │
  {L2 LLM pasitikėjimas}                                                       │
  ├─ ≥0.8 ───────────────────────────────────────────────────────────────────►│
  ├─ 0.5–0.8 ─► ▶ „Ar gerai suprantu – {problema}?“                            │
  │              ├─ taip ──────────────────────────────────────────────────────►│
  │              ├─ ne / kita problema ─► ▶ „Papasakokite, kas neveikia?“ ↺     │
  │              └─ neaišku ─► ↺ problem_confirm_max_asks 2                     │
  ├─ tik „neveikia“ / neaiškus daiktas ─► ▶ „Kas neveikia – internetas ar      │
  │     televizija?“ (#111: be paslaugos nespėjama)                            │
  │     ↺ problem_service_asks_max 2 → tikrinama linija (internet_down) ───────►│
  └─ <0.5 / problemos nėra ─► ▶ klausimas, kiekvieną kartą paaiškinant daugiau │
                               ↺ problem_gate_scripted_asks 3, 4-as tuščias     │
                               ėjimas (problem_gate_max_turns) → uždarymas     │
                                                                               ▼
                              ▶ pasakoma atgal (D-26) + K1 „Dabar surasiu jūsų sutartį“ [trūksta] → IDENTIFIKACIJA
```

Dvi problemos (K2): imama pirma pasakyta, antra užrašoma ir pasiūloma uždaryme.

### 6.3 Fazė 2 – kas klientas (identifikacija)

```
▶ „Koks jūsų paslaugos adresas?“  (caller ID adresas pasiūlomas, jei yra: „Ar tai {adresas}?“ ↺ ident_offer_asks_max 2)
  │
  ┌─► ciklas: renkamos adreso dalys (miestas → gatvė → namas → butas)
  │     ├─ dalis rasta registre ──────► kita dalis
  │     ├─ miestas neaiškus ──────────► ▶ pasiūlomi 3 artimiausi (ident_choices_max 3)
  │     ├─ namo registre nėra ────────► ▶ paklausiama dar ↺ ident_house_again_asks_max 2
  │     ├─ ėjimas be naujos dalies ───► po 3 → ▶ „Gal turite sutarties kodą?“ ↺ ident_code_asks_max 2
  │     ├─ klausimas / ne į temą ─────► ▶ trumpas atsakymas + tas pats klausimas (K4)
  │     ├─ atsisako duoti adresą ─────► ↺ ident_refusals_max 2 → uždarymas
  │     └─ 6 ėjimai be progreso ──────► ▶ perskambinimo prašymas → uždarymas
  └──┘
  │ adresas rastas
  ▼
▶ „Kaip jūsų vardas?“ → {vardas sutampa su savininku?}
  ├─ taip ──► identifikuota (be „Ar teisingai?“, K8 ✓ T41)
  └─ ne ───► ▶ „Ar jūs sutarties savininkas?“ (holder_clarify) → identifikuota / pastaba tikete
  ▼
▶ K1: „Dabar patikrinsiu jūsų liniją“ [trūksta] (K6: „Malonu, X!“ vieną kartą, `reply.py`)   → ANALIZĖ
```

Niekada šioje fazėje: sąskaitos duomenų prieš identifikaciją, analizės rezultato prieš vardą ir
savininką (#114, T28), vardo iš atsakymo apie namą (#113, T28).

### 6.4 Fazė 3–4 – analizė ir sprendimas: „neveikia internetas“ (bylos medis)

Variklis nesirenka kelio pats: kiekviena gedimo kortelė (`knowledge/v2/cards/`) pasako, kada ji tinka
(`when`), kas ją atmeta (`rules_out`), ko dar reikia paklausti (`needs`) ir koks sprendimas (`solution`).
Faktai gaunami nuo pigiausio: telemetrija → modulis → klausimas klientui.

```mermaid
flowchart TD
  A["Identifikuota, problema: internetas neveikia"] --> B{"Paslauga sutartyje?"}
  B -->|"ne"| B1["▶ Pasakoma, kad šios paslaugos neturi → uždarymas"]
  B -->|"taip"| C{"Jau yra atviras tiketas<br/>šiai problemai?"}
  C -->|"taip"| C1["▶ Pakartotinis skambutis įrašomas į tiketą,<br/>pasakoma būsena → uždarymas"]
  C -->|"ne"| D["▶ Telemetrijos patikra<br/>(diagnose_connection)"]
  D -->|"sistema neatsako"| D1["TIKETAS(sistemos_neatsako)<br/>kolegos peržiūra"]
  D --> E{"Naujiena?<br/>(pigiausi faktai pirmi)"}
  E -->|"skola"| E1["▶ Paslauga sustabdyta: suma, mėnesiai<br/>→ ginčas / mokėjimo klausimai ↺ debt_*_max"]
  E -->|"registruota avarija"| E2["▶ Vieta ir laikas iš inform.yaml<br/>(be išgalvotų laikų)"]
  E -->|"mazgo / komutatoriaus gedimas"| E3["TIKETAS(musu_tinklo_gedimas) automatiškai<br/>▶ „Meistrai užregistruoti“"]
  E -->|"ne"| F{"Kortelių teismas:<br/>kiek tinka?"}
  F -->|"kelios galimos"| F1["▶ Klausiama faktas, kuris<br/>geriausiai jas atskiria (needs)<br/>↺ case_fact_asks_max 2 → assume"] --> F
  F -->|"nė viena"| U["unclear_fault kortelė → TIKETAS(neaiskus_gedimas)<br/>kolegos peržiūra<br/>▶ pasakoma, kas patikrinta"]
  F -->|"linija nukritusi / CRC klaidos"| L["▶ Kabelio kopėčios:<br/>patikrinti, perkišti kabelį"]
  F -->|"įrenginio linijoje nematyti"| M["▶ Lemputės, maitinimas,<br/>įjungti routerį"]
  F -->|"routeris matomas, srauto nėra"| H["▶ Prieiti prie routerio →<br/>perkrauti iš maitinimo"]
  F -->|"DHCP tylus / svetimas MAC"| K["▶ Routerio nustatymai / susiejimas"]
  F -->|"tinklas iki routerio veikia"| W["KLIENTO PUSĖ (6.5)"]
  L --> V{"▶ Patikra:<br/>telemetrija + kliento žodis"}
  M --> V
  H --> V
  K --> V
  V -->|"veikia"| OK["▶ Išspręsta → uždarymas"]
  V -->|"neveikia"| OF{"on_fail dar nebandytas?"}
  OF -->|"taip (pvz. perkrovimo flap nematytas)"| H2["▶ Patikslinama ir kartojama 1 kartą"] --> V
  OF -->|"ne"| RE["Kortelė išnaudota → teismas iš naujo"] --> F
  RE -.->|"nieko neliko"| T2["TIKETAS(sprendimas_baigtas /<br/>telefonu_nepataisoma)<br/>kopėčios nueitos → visi_veiksmai<br/>linija veikia, klientas sako ne → linija_veikia"]
```

Kiekvienas sprendimo žingsnis yra tas pats mažas ciklas:

```
▶ instrukcija („Ištraukite routerio maitinimą, palaukite 10 s…“)
  └─► klientas: atlikau / dar darau / negaliu / klausimas
        ├─ atlikau ──────► patikra (verify): telemetrija IR kliento žodis turi sutapti; patikra eina
        │                  po kiekvieno pasakyto pataisymo, net kai jis pakeitė patikros sąlygą (✓ T39)
        ├─ dar darau ────► ▶ „Gerai, palauksiu.“ (parašyta); faktas nerašomas, nurodymas nekartojamas;
        │                  po step_doing_max 3 → žingsnio pagalba (✓ T39)
        ├─ linija pasikeitė po nurodymo ► žingsnis atliktas, kad ir ką klientas sakė (✓ T39);
        │                  variklio veiksmas (pririšimas) ir patikra – tame pačiame ėjime:
        │                  ▶ „Matau linijoje jūsų kompiuterį — pririšau…“ (tik jei įrankis pavyko)
        ├─ „jau perkroviau“ dar neprašius ► pirma tikrinama linija; perkrovimo nematyti ► ▶ „Patikrinau liniją – perkrovimo nematau…“
        │                  (1 kartą; tvirtina toliau ► patikros klausimas, tikete pažymima) (✓ T50)
        ├─ „atėjau“ ─────► ▶ „Puiku, tęsiame.“ + sustojęs žingsnis (✓ T50)
        ├─ (tyli, bet linija pasikeitė) ► ▶ agentas prabyla pats (K9) [trūksta] – atskira užduotis
        ├─ klausimas ────► ▶ atsakymas iš žinių bazės + tas pats žingsnis
        ├─ negaliu dabar ► ▶ namų darbai arba perskambinimas; nežino kada → TIKETAS(klientas_negali), kolegos peržiūra
        ├─ nenori ───────► ▶ „Registruoti meistrą?“ → TIKETAS(klientas_nenori) su sutikimu
        └─ prašo meistro ► TIKETAS(klientas_praso)  (escalate.only_after: perkrovimas pirmiau, jei įmanomas)
  ↺ tas pats žingsnis ne daugiau kaip step_repeat_max 3
```

### 6.5 Kliento pusė – tinklas iki routerio veikia (`healthy_to_router`)

```
▶ ką patikrinau ir ką manau (2.5, variklio frazė `verdict.<fault>.told`, T40)
{koks įrenginys neveikia?}  (dažnai jau pasakyta; nepasakė → laikoma „kitas“)
{ar kitame įrenginyje veikia?}  (K10 ✓ T40: klausiama iškart po įrenginio)
  ├─ nebandžiau ─► ▶ „Pažiūrėkite… — ar ten internetas veikia?“ (vieną kartą); pažiūrėsiu ─► ▶ „Gerai, palauksiu.“
  ├─ kito nėra / nežino ─► įrenginio kopėčios, be išvados apie routerį
  ├─ veikia ─► ▶ „Vadinasi, routeris veikia, bėda telefone.“
  │    ├─ telefonas ──────────────► {sistema?} ─► Wi-Fi kopėčios (po vieną veiksmą, K12)
  │    ├─ kompiuteris ─ {Wi-Fi ar laidu?} ─ Wi-Fi ► {sistema?} ─► Wi-Fi kopėčios
  │    │                                  └ laidu ► {sistema?} ─► laido kopėčios
  └─ „niekur neveikia“ ─► ▶ „Vadinasi, bėda greičiausiai routeryje.“
                          {routerį jau perkrovė?} ─ ne ► routerio kopėčios (ištraukti → įkišti) ─► patikra
                                                └ taip ► TIKETAS(visi_veiksmai)
  ▼ nepadėjo
įrenginio kopėčios (perkrauti įrenginį, išjungti/įjungti tinklą)
  ▼ nepadėjo
izoliacija: {kituose įrenginiuose veikia?}
  ├─ veikia ─► {tas pats Wi-Fi?} ─ ne ► ▶ prijungti prie to paties
  │                              └ taip ► bėda įrenginyje → ▶ siūloma mokama pagalba
  │                                                          → sutinka: TIKETAS(kliento_pagalba)
  └─ irgi ne / kito nėra ─► routerio kopėčios ─► nepadėjo ─► TIKETAS(visi_veiksmai)
```

### 6.6 TV gedimas

```
identifikuota → tie patys patikrinimai: paslauga sutartyje? → atviras tiketas? → telemetrija → naujiena?
  ├─ interneto kortelė laikosi (TV važiuoja internetu) ─► pirma sprendžiamas internetas (6.4)
  └─ linija tvarkinga ─► TV kortelės nėra ─► TIKETAS(neaiskus_gedimas), kolegos peržiūra: ▶ „Gedimo priežasties
                                               telefonu nustatyti nepavyko…“ (T49), klausiama tik numerio
[trūksta] TV kortelės (dėžutė, kanalai, signalas) ir TV problemos perėmimas pokalbio viduryje (#112) → N3
```

### 6.7 Sąskaitos, sutartis, persikraustymas, pageidavimas (register)

```
identifikuota → ▶ „Papasakokite, ko norėtumėte“ (kliento žodžiai)
  → kontaktai (telefonas, laikas; perklausiama) ─► TIKETAS(ne_musu_klausimas, ticket_type pagal intents.yaml)
  klausimas apie sumą/tarifą ─► ▶ „Į tai atsakys kolega“, nespėliojama
[trūksta] sutikimo klausimas „Užregistruoti atsakingam žmogui?“ ir kelias „ne → kur kreiptis pačiam“:
          `ne_musu_klausimas` turi `sutikimas: taip`, bet kodas sutikimo neklausia (D-28 „Not built“)
Skirtumas: skola, rasta telemetrijoje skambinant dėl interneto, yra ANALIZĖS naujiena (6.4), ne šis kelias.
```

### 6.8 Uždarymas

**Kam atitenka tiketas (T49).** Priežastis `knowledge/registracija.yaml` turi grupę; mūsų tinklo gedimas visada lieka tinklui.

| Grupė | Kada | Ko klausiama | Ką girdi klientas |
|---|---|---|---|
| meistras | aišku, ką daryti vietoje, arba klientas pats prašo meistro | numeris ir laikas | „Registruoju meistrą…“ |
| peržiūra | liko neaišku: `nesusikalbame`, `sistemos_neatsako`, `klientas_negali`, `vel_neveikia`, `linija_veikia`, `neaiskus_*`, `zmogaus_prasymas`, `nebaigtas` | tik numeris | kodėl perduodama ir kad **kolega** peržiūrės ir paskambins; meistras, atvykimas ir laikas nežadami. Kai klientas pats prašo žmogaus (`zmogaus_prasymas`), sakoma „artimiausią darbo dieną“ (T50) |
| tinklas | gedimas mūsų tinkle | nieko | žinia, kad gedimas mūsų pusėje |
| skyrius | klausimas ne apie gedimą | numeris ir laikas | „paskambins atsakingas žmogus“ |

Ko kolegai paklausti ir ko trūko, rašoma tik į tiketą ir skambučio įrašą: nei klientui, nei modelio kortelei to nerodoma.

```
▶ santrauka: kas padaryta / kas užregistruota (tik tai, kas tikrai įvyko – be pažadų be tiketo, #116)
▶ „Ar dar kuo galiu padėti?“
  ├─ antra problema (K2; pastabose `intake.secondary_problems`) ─► uždarymas jos paklausia vieną kartą;
  │     [trūksta] grįžimas į intake su jau žinomu klientu (identifikacija nekartojama)
  ├─ klausimas (ir „Taip, turiu klausimą“, „Ne, <vardas>“) ─► atsakymas, tada vėl „Ar dar kuo?“ (T31, #124, #130)
  │              ↺ po sprendimo closing_max_turns 2 → ragelis;
  │                po žinios wrap_turns_max 3 → vienas registracijos pasiūlymas (T29)
  ├─ prašo žmogaus ─► TIKETAS(zmogaus_prasymas): sprendžiant po „kodėl“ ir pasirinkimo (2.1, T50), po žinios su sutikimu (T29)
  ├─ prašo meistro ─► TIKETAS(klientas_praso) (T50: pirma „kam jo reikia?“, jei tai dar neaišku)
  ├─ ne / ačiū ─► ▶ atsisveikinimas (K6: vardu) → ragelis
  ├─ „vis tiek neveikia“ po „išspręsta“ ─► TIKETAS(vel_neveikia), kolegos peržiūra; „registruokite“ ─► TIKETAS(klientas_praso) (T49)
  └─ tyla closing_silence_s 5 s ─► atsisveikinimas → ragelis
```

### 6.9 Kas iš šių srautų jau veikia, o kas ne

| Srautas | Būsena |
|---|---|
| Intake su patikslinimu | veikia; #111 (tik „neveikia“) ✓ T28 |
| Identifikacija | veikia; #113–#115, #120 ✓ T28; kitų klausimų įsikišimas (#121, #122) – T31 |
| Analizė internetui (kortelės, naujienos, kopėčios) | veikia |
| TV analizė | **tik tiketas**; N3 |
| Register keliai | veikia; sutikimo klausimas **trūksta** |
| Uždarymas | veikia; #116, #117 ✓ T29; klausimas po „Ar dar kuo?“ (#130) ✓ T31 |
| Vienas klausimas – vienas savininkas (2.4) | veikia (T31, D-31): klausimų knyga, mišraus ėjimo patikra, riba testuose; Case klausimai sluoksnyje – N3 |
| Pasakojimas iš Case (2.5) | veikia (T32) |
| Fazių rėmas (fazė = YAML su tikslu, išėjimu, reakcijų lentele) | **trūksta**; tik identifikacija yra tikra fazė |
| Supratimo metrika pagal fazę | **trūksta** |

---

## 7. Radinys → sutarties eilutė

Gyvų skambučių radiniai #111–#159 (`docs/demo/DERINIMO_RADINIAI.md`; #121–#132 iš T27 antro rato, #133–#159 iš T37) ir B:
kurią sutarties eilutę jie laužo ir kuri užduotis juos uždaro.

| # | Kas atsitiko | Laužoma eilutė | Uždaro |
|---|---|---|---|
| 111 | „Neveikia tas jūsų daiktas“ → iškart internetas | 2.3.7, 3.1 | T28 ✓ |
| 112 | TV laikomas įrenginiu, problema nepasikeičia | 3.3 (problema pasikeitė), 6.6 | N3 |
| 113 | vardas paimtas iš atsakymo apie namą | 3.2 (vardas tik su vardo žymeniu) | T28 ✓ |
| 114 | rezultatas pasakytas prieš savininko klausimą | 2.3.4, 6.3 | T28 ✓ |
| 115 | spėta adreso dalis vedė klausimą, telefono adresas nepasiūlytas | 3.2 (spėta neveda; žinomas numeris pirmas) | T28 ✓ |
| 116 | „vadybininkas paskambins“ be tiketo, išgalvotas laikas | 2.3.1, 2.3.2, 3.4 | T29 ✓ |
| 117 | 10 uždarymo ėjimų, skola ×4, „Geros dienos!“ ir tęsiama | 2.3.5, 2.3.6, 3.5 | T29 ✓ |
| 118 | ASR iškraipyti skaičiai („Penkisdešimt“) | 2.1 VALUE (spėta → „ar teisingai?“; veikė) | nepriskirta, mažas prioritetas |
| 119 | ėjimas perdaromas, atsakymas kartojamas; delsa | 2.3.5 | balso užduotis |
| 120 | numeris su tarpu → nežinomas klientas | 3.2 (kelias 1: žinomas numeris) | T28 ✓ |
| 121 | kortelės įrodymų skaitytuvas perėmė identifikacijos „Ne“ → tiketas | 2.4.1, 2.4.4 | T31 ✓ |
| 122 | tiketo dialogas perėmė vardo pataisymą; „koks“ paimtas vardu | 2.4.1; 3.2 | T31 ✓; „koks“ – T34 ✓ |
| 123 | „Nebenoriu meistro“ prarastas, tiketas užregistruotas | 2.1 REFUSAL, 2.4.2 | T31 ✓ |
| 124 | „Ne, Tomas“ uždarymo metu laikytas atsisakymu | 2.1 mišrus ėjimas, 2.4.2 | T31 ✓ (ėjimo skilimas – balso užduotis) |
| 125 | „vakare“ neperskaitytas, tikete „bet kada“ | 2.1 VALUE (po ribos rašoma, ką sakė) | T34 ✓ |
| 126 | „Galiu, einu prie routerio“ nepaleido žingsnio | 2.4.2, 6.4 (žingsnio ciklas: atlikau / dar darau) | T31 ✓ |
| 127 | vardas „Net“ vietoj „Paulius“ | 3.2 (vardas iš vardo žymens) | T34 ✓ |
| 128 | delsa ir pakartotiniai ėjimai telefono linijoje | 2.3.5 | balso užduotis |
| 129 | raidžių diktavimas („V kaip Vilnius“) laikytas miestu | 3.2, 2.1 VALUE | T34 ✓ |
| 130 | klausimas po „Ar dar kuo?“ → atsisveikinta | 2.1 QUESTION, 2.2.2, 6.8 | T31 ✓ |
| 131 | „pasirinkote specialistą“, nors klientas nesirinko | 2.5 (priežastis iš faktų) | T32 ✓ |
| 132 | „PauLius“ → „Pau“ → savininko neatitikimas | 3.2 | T34 ✓ |
| B | „taip“ klausimo viduje („O kodėl taip yra?“) laikytas sutikimu | 2.3.9, 3.4 | T31 ✓ |
| 133 | skolos ginče trys klausimai iš karto (kada, kiek, kaip) | 1, 3.4 | T41 ✓ |
| 134 | mokėjimo data ir suma prarastos, pataisymas „Ne, 49 mokėjau“ dingo; tikete tik „per Swedbank“ | 2.1 VALUE | T41 ✓ |
| 135 | sujungto ėjimo tekstas dubliuojasi | 2.3.5 | T38 ✓ |
| 136 | savininko vardas vis tiek klausiamas „Ar teisingai?“ | K8 | T41 ✓ |
| 137 | patvirtintas adresas kartojamas dar kartą | 2.3.5 | T41 ✓ |
| 138 | „Ar teisingai supratau jūsų atsakymą?“ po rezultato | 2.5 | T40 ✓ |
| 139 | „dar darau“ → kartojama visa instrukcija | 6.4 (dar darau) | T39 ✓ |
| 140 | prašymas atsiųsti meistrą po avarijos žinios – pakartota žinia | 2.2.2, 6.8 | T41 ✓ |
| 141 | modelio kalbos klaidos („pasižengti“, „patikrinsin“) | 2.5 | T41 ✓ |
| 142 | „Bet kada?“ laikoma klausimu | 2.1 VALUE | T41 ✓ |
| 143 | „Ar dar kuo galiu padėti?“ du kartus | 6.8 | T41 ✓ |
| 144 | „turiu kompiuterį“ laikoma sutikimu, „galo?“ – „galiu“ | 2.1, 2.3.9 | T39 ✓ |
| 145 | klausiama apie vieną lemputę su ženklu | 6.4 | T40 ✓ |
| 146 | ASR atsakymas šokteli iki ~6,5 s | – | T38 iš dalies (riba 4 s ir žurnalas; priežastis – po mokamo plano) |
| 147 | keturi veiksmai viename ėjime, 13,5 s, du kartus | K12 | T40 ✓ |
| 148 | nepasakyta, kas patikrinta ir ką manome | 2.5 | T40 ✓ |
| 149 | neklausiama, ar kitur veikia | K10 | T40 ✓ |
| 150 | linija kompiuterį mato, agentas kartoja nurodymą dar 25 s | K9 | T39 ✓ kliento ėjime; tyla – atskira užduotis (K9) |
| 151 | „palaukit, tikrinu“ → „routeris sugedęs“ | 6.4 (dar darau) | T39 ✓ |
| 152 | po „sekundėlę“ 15 s tylos, tęsiama tik klientui prakalbus | K9 | T39 ✓ |
| 153 | „routeris yra linijoje“, nors ten kompiuteris | 2.3.2, 2.5 | T40 ✓ |
| 154 | įjungus Wi-Fi nepatikrinta, ar veikia; siūloma pamiršti tinklą | 6.4 (patikra) | T39 ✓ |
| 155 | „pabandykite kitą rozetę“ nukerpa vieno klausimo sargas | 6.4 | T39 ✓ |
| 156 | klientas negirdimas per ilgą agento sakinį | – | atidėta |
| 157 | tyla, kol agentas galvoja | – | atidėta |
| 158 | „25, 45“ suprasta kaip namas 2545 | 3.2 | T41 ✓ |
| 159 | dingus ASR (Groq 429) klientas negauna atsakymo, žurnale klaidos nėra | 2.2.5 | T38 ✓ |
