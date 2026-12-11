# Pokalbio sutartis – kaip agentas kalba su klientu (JUODRAŠTIS v0.3)

> Juodraštis aptarimui (patarėjas, 2026-12-10). Kai jį patvirtinsi, jis taps dokumentu `docs/` ir
> sprendimu D-30. Jis nieko nekeičia: sujungia D-23 (fazė turi tikslą), D-25 (bendras sluoksnis),
> D-26 (problema pakartojama), D-27 (reakcijų vykdytojas) ir D-28 (vizitas tik su sutikimu)
> į vieną standartą. Pavyzdžiai paimti iš T27 gyvų skambučių (2026-12-10).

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
| QUESTION | klientas klausia | **pirma atsakyti** (trumpai, tik iš faktų), tada grįžti prie fazės klausimo | klausimų riba vienai temai |
| REFUSAL | nenori ar neatsakys | gerbti; pasiūlyti kitą kelią arba pasakyti, ko be to negalime | antras atsisakymas → išėjimas |
| FAREWELL | nori baigti | „Ar tikrai baigti?“, jei liko neatlikta, kas klientui svarbu (atviras gedimas, tiketas); kitaip atsisveikinti | – |
| OTHER_ANSWER | atsakė į kitą klausimą arba pasakė faktą ne laiku | faktą užrašyti į pastabas, trumpai patvirtinti („Užsirašiau.“), pakartoti savo klausimą | – |
| UNCLEAR | nesuprasta | perklausti **kitais žodžiais** arba pasiūlyti pasirinkimą („internetas ar televizija?“) | 2 kartus → fazės išėjimas |
| *padėjo ragelį* | – | registracija pagal `padejo_rageli`, jei to reikia | – |
| *tyla / triukšmas* | ASR fantomas | ėjimu nelaikoma | – |

**Mišrus ėjimas** („Ne, mano vardas Jonas, internetas neveikia“): visos dalys skaitomos ir užrašomos. Reaguojama į svarbiausią dalį, kitos lieka pastabose ir nedingsta.

### 2.2 Agentas visada
1. **Pakartoja tai, ką suprato**, kai tai lemia tolesnę eigą: problemą, adresą, vardą, sumą. Nepaneigta laikoma priimta. Spėta tikslinama atskiru klausimu.
2. **Atsako į kliento klausimą** prieš grįždamas prie savojo.
3. **Pasako, kas bus toliau**, kai keičiasi fazė („Dabar patikrinsiu jūsų liniją.“). Tai sakoma tik tada, kai darbas tikrai prasideda.
4. **Pastebi progresą:** nauja informacija atstato skaitiklius. Agentas nepasiduoda anksčiau už klientą (D-23, T21).
5. **Baigia aiškiai:** klientas žino, kas padaryta, kas bus toliau ir kada (jei laikas yra faktuose).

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
3. **Ėjimo pabaigoje žinoma, ar atsakyta.** Neatsakytas klausimas perklausiamas, kol pasiekiama riba;
   tada fazės išėjimas su pavadinta priežastimi.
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

- Pasakojimą sudaro **variklis** iš Case (faktai, kortelės, `explain`, `why`). LLM tik suformuluoja.
- Priežastis visada imama iš faktų, ne iš šablono, kuris jai netinka (#131: „pasirinkote specialistą“).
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
| **Išėjimas** | po ribos neaišku → `neaiskus_gedimas` kelias: identifikacija, tada tiketas su tuo, kas išgirsta (D-23) |
| **Specifinė reakcija** | adresas ar vardas → pastabos, klausimas lieka tas pats; dvi problemos → abi į pastabas, pirma ta, kurią klientas pasakė pirmą (žr. K2) |
| **Pavyzdys ✗** | #111: „Neveikia tas jūsų daiktas“ → iškart „internetas“, klausiamas adresas |
| **Užduotis** | T25 ✓, T28 (trigeriai, pasirinkimas, pakartojimas); likę: simptomų pastabos, kad analizė neklaustų iš naujo |

### 3.2 Kas klientas (identifikacija)

| | |
|---|---|
| **Tikslas** | Sutartis rasta ir patvirtinta: **adresas + vardas** (+ savininkas, jei vardas nesutampa) |
| **Renka** | adreso dalys (lokalumas → gatvė → namas → butas), abonento kodas, vardas, ryšys su savininku |
| **Keliai** | 1) žinomas numeris → pirma telefono adreso pasiūlymas; 2) adreso kopėčios pagal registrą; 3) abonento kodas |
| **Baigta, kai** | adresas patvirtintas registre **ir** vardas patvirtintas (ir savininkas, jei reikia) |
| **Išėjimas** | variantas A: atgalinio skambučio įrašas su tuo, kas išgirsta (D-14, D-23) |
| **Specifinė reakcija** | tikra dalis pakartojama kitame klausime; spėta (tik iš modelio, ne registre) neveda klausimo (#115); vardas imamas tik iš sakinio su vardo žymeniu (#113) |
| **Pavyzdys ✗** | #114: rezultatas ir „ar galite prieiti prie routerio?“ pasakyti prieš savininko klausimą |
| **Užduotis** | T19–T24 ✓, T28 (vardas ir savininkas į tikslą, #113, #115, #120) |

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
| **Išėjimas** | pataisymas nepadėjo → tiketas (`unresolved_after_fix`); klientas negali dabar → `homework` arba atgalinis skambutis |
| **Specifinė reakcija** | prašo žmogaus → „Perduoti galiu tik per registraciją — užregistruoti?“ (#116); klausimas į pasiūlymą → atsakyti ir paklausti dar kartą, bet ne kaip sutikimas (B) |
| **Užduotis** | T26 ✓ (skola), T29 (#116, pažadų sargas) |

### 3.5 Uždarymas

| | |
|---|---|
| **Tikslas** | Pokalbis baigiasi aiškiai: santrauka, kitos problemos iš pastabų, atsisveikinimas |
| **Keliai** | 1) kitos problemos pastabose → „Minėjote dar televiziją — patikrinti?“; 2) „Ar dar kuo galiu padėti?“ **vieną kartą**; 3) atsisveikinimas |
| **Baigta, kai** | atsisveikinta |
| **Išėjimas** | uždarymo ėjimų riba (`wrap_turns_max`) → registracijos pasiūlymas (jei Case jos reikia) arba atsisveikinimas |
| **Specifinė reakcija** | „Nežinau“ į „Ar dar kuo?“ → trumpas uždarymas, ne žinios kartojimas; „Nebenoriu kalbėti“ → baigti |
| **Pavyzdys ✗** | #117: 10 ėjimų, skola ×4, „Geros dienos!“ ir pokalbis tęsiasi |
| **Užduotis** | T23 ✓, T29 (#117 riba) |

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

**Siūlomas darbų eiliškumas pagal sutartį:**
1. T28 (3.1 + 3.2) ir T29 (3.4 + 3.5): jau vyksta, atitinka sutartį.
2. **Fazių karkasas:** vienas fazės YAML formatas (D-24) ir bendra 2.1 lentelė kaip kodas; ant to perkeliamas intake (3.1 su simptomų pastabomis).
3. **N3 = analizės fazė (3.3):** D-27 etapai; #112 čia.
4. Sprendimas ir uždarymas (3.4, 3.5) kaip fazės YAML.
5. Gyvų skambučių ratas pagal šias lenteles, po kiekvieno etapo.
6. T30 balsas (#119): lygiagrečiai, nesusijęs.

---

## 5. Klausimai K1–K7 — PRITARTA (Andrius, 2026-12-10, visos rekomendacijos)

| # | Klausimas | Sprendimas |
|---|---|---|
| K1 | Ar keičiant fazę agentas garsiai pasako, ką darys („Dabar surasiu jūsų sutartį“, „Dabar patikrinsiu liniją“)? | **Taip**, trumpai, tik kai darbas tikrai prasideda |
| K2 | Dvi problemos vienu metu (internetas ir TV) | Pirma ta, kurią klientas pasakė pirmą; antra lieka pastabose ir uždarymo metu pasiūloma |
| K3 | Ne gedimo priežastys (sąskaita, tiketo būsena): ar irgi identifikacija prieš atsakymą? | **Taip**, kai atsakymui reikia sąskaitos duomenų; bendri klausimai (DUK) atsakomi be identifikacijos |
| K4 | Bendras klientų klausimas (DUK) fazės viduryje | Atsakyti trumpai ir grįžti prie fazės klausimo (QUESTION eilutė) |
| K5 | Piktas ar skubantis klientas („tiesiog atsiųskite meistrą“) | Fazių nepraleidžiame, bet trumpiname: analizė tik telemetrija, tada tiketas su sutikimu |
| K6 | Kreipimasis vardu | Vieną kartą po identifikacijos ir per atsisveikinimą, ne kiekviename sakinyje |
| K7 | Kur dokumentas gyvena | `docs/design/POKALBIO_SUTARTIS.md` (LT, kaip demo/testing) + D-30 `DECISIONS.md` (EN, trumpai su nuoroda) |

---

## 6. Pokalbio srautai pagal fazes (v0.2)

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
| Testais | golden rinkinys (`perception/run.py --reading`, dabar 205/222), eval scenarijai (162/162), gyvų skambučių ratai (T27) | `logs/eval/history.jsonl` |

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
  REG["register"] --> ID2["IDENTIFIKACIJA"] --> T1["▶ Kliento žodžiai į tiketą<br/>su sutikimu → TIKETAS(ne_musu_klausimas)"] --> CL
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
  └─ <0.5 / tik „neveikia“ ─► ▶ „Kas neveikia – internetas ar televizija?“ ↺   │
                               (#111: be paslaugos nespėjama)                  │
                               ↺ 3 klausimai, 4-as tuščias ėjimas → uždarymas  │
                                                                               ▼
                              ▶ pasakoma atgal (D-26) + K1 „Dabar surasiu jūsų sutartį“ → IDENTIFIKACIJA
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
  ├─ taip ──► identifikuota
  └─ ne ───► ▶ „Ar jūs sutarties savininkas?“ (holder_clarify) → identifikuota / pastaba tikete
  ▼
▶ K1: „Dabar patikrinsiu jūsų liniją“ (K6: vardu vieną kartą)   → ANALIZĖ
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
  D -->|"sistema neatsako"| D1["TIKETAS(sistemos_neatsako)"]
  D --> E{"Naujiena?<br/>(pigiausi faktai pirmi)"}
  E -->|"skola"| E1["▶ Paslauga sustabdyta: suma, mėnesiai<br/>→ ginčas / mokėjimo klausimai ↺ debt_*_max"]
  E -->|"registruota avarija"| E2["▶ Vieta ir laikas iš inform.yaml<br/>(be išgalvotų laikų)"]
  E -->|"mazgo / komutatoriaus gedimas"| E3["TIKETAS(musu_tinklo_gedimas) automatiškai<br/>▶ „Meistrai užregistruoti“"]
  E -->|"ne"| F{"Kortelių teismas:<br/>kiek tinka?"}
  F -->|"kelios galimos"| F1["▶ Klausiama faktas, kuris<br/>geriausiai jas atskiria (needs)<br/>↺ case_fact_asks_max 2 → assume"] --> F
  F -->|"nė viena"| U["TIKETAS(neaiskus_gedimas)<br/>▶ pasakoma, kas patikrinta"]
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
  RE -.->|"nieko neliko"| T2["TIKETAS(sprendimas_baigtas /<br/>telefonu_nepataisoma)"]
```

Kiekvienas sprendimo žingsnis yra tas pats mažas ciklas:

```
▶ instrukcija („Ištraukite routerio maitinimą, palaukite 10 s…“)
  └─► klientas: atlikau / dar darau / negaliu / klausimas
        ├─ atlikau ──────► patikra (verify): telemetrija IR kliento žodis turi sutapti
        ├─ dar darau ────► ▶ laukiama; po 2 tylų → pagalba (waits_before_help)
        ├─ klausimas ────► ▶ atsakymas iš žinių bazės + tas pats žingsnis
        ├─ negaliu dabar ► ▶ namų darbai arba perskambinimas; nežino kada → TIKETAS(klientas_negali)
        ├─ nenori ───────► ▶ „Registruoti meistrą?“ → TIKETAS(klientas_nenori) su sutikimu
        └─ prašo meistro ► TIKETAS(klientas_praso)  (escalate.only_after: perkrovimas pirmiau, jei įmanomas)
  ↺ tas pats žingsnis ne daugiau kaip step_repeat_max 3
```

### 6.5 Kliento pusė – tinklas iki routerio veikia (`healthy_to_router`)

```
{koks įrenginys neveikia?}  (dažnai jau pasakyta; nepasakė → laikoma „kitas“)
  ├─ telefonas ──────────────► Wi-Fi kopėčios
  ├─ kompiuteris ─ {Wi-Fi ar laidu?} ─ Wi-Fi ► Wi-Fi kopėčios
  │                                  └ laidu ► laido kopėčios
  └─ „niekur neveikia“ ──────► {routerį jau perkrovė?} ─ ne ► routerio kopėčios ─► patikra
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
  └─ linija tvarkinga ─► TV kortelės nėra ─► TIKETAS(neaiskus_gedimas), pasakoma, kas patikrinta
[trūksta] TV kortelės (dėžutė, kanalai, signalas) ir TV problemos perėmimas pokalbio viduryje (#112) → N3
```

### 6.7 Sąskaitos, sutartis, persikraustymas, pageidavimas (register)

```
identifikuota → ▶ „Papasakokite, ko norėtumėte“ (kliento žodžiai)
  → ▶ „Užregistruoti atsakingam žmogui, kuris jums paskambins?“
      ├─ taip ─► kontaktai (telefonas, laikas; perklausiama) ─► TIKETAS(ne_musu_klausimas, tipas pagal intents.yaml)
      ├─ ne ──► ▶ kur galima kreiptis pačiam → uždarymas
      └─ klausimas apie sumą/tarifą ─► ▶ „Į tai atsakys kolega“, nespėliojama
Skirtumas: skola, rasta telemetrijoje skambinant dėl interneto, yra ANALIZĖS naujiena (6.4), ne šis kelias.
```

### 6.8 Uždarymas

```
▶ santrauka: kas padaryta / kas užregistruota (tik tai, kas tikrai įvyko – be pažadų be tiketo, #116)
▶ „Ar dar kuo galiu padėti?“
  ├─ antra problema (K2) ─► atgal į intake su jau žinomu klientu (identifikacija nekartojama)
  ├─ klausimas ─► atsakymas ↺ wrap_turns_max 3 (T29), tada atsisveikinimas
  ├─ prašo žmogaus ─► TIKETAS(klientas_praso / zmogaus_prasymas, T29)
  ├─ ne / ačiū ─► ▶ atsisveikinimas (K6: vardu) → ragelis
  └─ tyla 5 s ─► atsisveikinimas → ragelis
```

### 6.9 Kas iš šių srautų jau veikia, o kas ne

| Srautas | Būsena |
|---|---|
| Intake su patikslinimu | veikia; #111 (tik „neveikia“) – T28 |
| Identifikacija | veikia; #113, #114, #115, #120 – T28 |
| Analizė internetui (kortelės, naujienos, kopėčios) | veikia |
| TV analizė | **tik tiketas**; N3 |
| Register keliai | veikia |
| Uždarymas | veikia; #116, #117 – T29 |
| Fazių rėmas (fazė = YAML su tikslu, išėjimu, reakcijų lentele) | **trūksta**; tik identifikacija yra tikra fazė |
| Supratimo metrika pagal fazę | **trūksta** |
