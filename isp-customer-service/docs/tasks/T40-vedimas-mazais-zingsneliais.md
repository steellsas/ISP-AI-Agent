# T40 – Vedimas mažais žingsneliais ir aiški išvada
Būsena: retro · Šaka: claude/small-step-guidance-f1c7c1 · Sutarties eilutė: K10, K12, 2.5, 6.5

## Tikslas
Klientas pirma išgirsta, ką radome, o tada gauna po vieną paprastą veiksmą ir vieną klausimą.

## Kodėl
Andriaus pastebėjimas: agentas skuba, daug pasako vienu metu, klientas nespėja (D5 Aldona: keturi veiksmai viename ėjime, 13,5 s, du kartus). Radiniai #138, #145, #147, #148, #149, #153. Priežastys ir skambučių ID: [GYVI_SKAMBUCIAI_DEMO.md](../testing/GYVI_SKAMBUCIAI_DEMO.md); planas ir eilė: [T37_TAISYMU_PLANAS.md](../testing/T37_TAISYMU_PLANAS.md).

Tikslinis dialogas:
```
AGENTAS  Patikrinau liniją – internetas iki jūsų routerio ateina. Panašu, kad bėda namuose.
         Kuriame įrenginyje neveikia?
KLIENTAS Telefone.
AGENTAS  Supratau. O kitame įrenginyje internetas veikia?          ← K10
KLIENTAS Kompiuteryje veikia.
AGENTAS  Vadinasi, routeris veikia, bėda telefone. Koks jūsų telefonas?
AGENTAS  Nubraukite pirštu nuo ekrano viršaus žemyn. Ar matote mygtukus?   ← K12
AGENTAS  Ar Wi-Fi mygtukas spalvotas, ar pilkas? → Paspauskite jį. → Ar internetas jau veikia?
```

## Apimtis
**Daroma**
1. Telefono, kompiuterio ir routerio nurodymai (`equipment`, `modules`) suskaidyti: vienas veiksmas + vienas klausimas (K12, #147).
2. Išvada „ką patikrinau + ką manau“ prieš pirmą klausimą sakoma visada – **variklio frazė** iš YAML, prieš modelio ėjimą; išspręsti prieštaraujančius nurodymus modelio kortelėje („Nothing else in this reply“ vs „DID NOT UNDERSTAND“); po rezultato nebeklausiama „Ar teisingai supratau jūsų atsakymą?“ (#148, #138).
3. „Ar kitame įrenginyje internetas veikia?“ iškart po įrenginio; atsakymas keičia kelią: veikia → įrenginys, neveikia → routeris (K10, #149).
4. Miręs routeris: „ar dega bent viena lemputė?“ (#145). Po tilto linijoje sakomas tikras įrenginys (#153), įskaitant T39 rastą: `device_registered` po pririšimo lieka „foreign“.

**Nedaroma:** žingsnio ciklo logika (T39, sujungta), K9 – agentas prabyla pats (atskira užduotis), nauji gedimai ir kortelės, barge-in, kiti T39 pakeliui rasti skaitytuvo dalykai („iki galo“, „Turiu, bet nenoriu“ – atskira užduotis).

**Atmetimo atvejai K10 skaitytuvui (minimalus sąrašas, plane papildyti):** „neveikia“ ≠ „veikia“; „kompiuteryje irgi neveikia“; „veikia, bet lėtai“; „neturiu kito“; „nebandžiau“; „nežinau“; klausimas („O kaip patikrinti?“); mišrus ėjimas („Kompiuteryje veikia, telefonas Samsung“).

**Naujos frazės ir promptų pakeitimai:** Andrius tvirtina prieš įrašant; promptai – į `docs/review/PROMPTAI.md`. Jei pakeitimas prieštarauja `docs/DECISIONS.md` – sustok ir klausk.

## Atlikta, kai
- [ ] testas: nė vienas vedimo nurodymas neturi dviejų veiksmų;
- [ ] „telefone neveikia“ eina pagal tikslinį dialogą (testas pagal Aldonos `…100957…`);
- [ ] K10 klausimo atsakymų rūšys išvardytos ir ištestuotos kartu su ėjimu po jų (ISP CLAUDE.md);
- [ ] naujas golden eval scenarijus K10 („telefone neveikia, kompiuteryje veikia“);
- [ ] testai žali (`uv run pytest`), ruff švarus; `/code-review high` padarytas;
- [ ] eval: Wi-Fi, miręs routeris ir naujas K10 scenarijus – šakos kodui pagrindiniame checkout'e leidžia Andrius PRIEŠ PR merge; rezultatas įrašytas prieš compare URL, arba aiškiai „eval neleistas: <priežastis>“;
- [ ] ARCHITECTURE.md, sutarties „[trūksta]“ žymos ir radinių būsenos atnaujintos tame pačiame PR.

## Sprendimai eigoje
Andrius patvirtino prieš paleidimą (2026-12-22):
- **S1.** Išvadą „ką patikrinau + ką manau“ sako variklio frazė (YAML), ne modelis su `required` patikra.
- **S2.** K10: „neturiu kito“ ir „nežinau“ → tęsiamos neveikiančio įrenginio kopėčios, išvados apie routerį nėra; „nebandžiau“ → vieną kartą pasiūloma patikrinti („Ar galite pažiūrėti kompiuteryje?“), negalint – tęsiama taip pat.
- **S3.** Skaidymas: vienas veiksmas + vienas klausimas per ėjimą be išimčių; ėjimas iki 2 trumpų sakinių (2.5), net jei skambutis ilgėja.
- **S4.** Eval'ui pridedamas naujas golden scenarijus K10.

Andrius patvirtino plane (2026-12-23):
- **S5.** Routerio perkrovimas – du ėjimai: „Ištraukite routerio maitinimo laidą.“ → „Palaukite penkias sekundes ir įkiškite laidą atgal.“; „palaukite“ nelaikomas atskiru veiksmu.
- **S6.** Telefonui ir kompiuteriui sistemos klausimas („Koks jūsų telefonas?“) pakeičia pasirengimo klausimą (`wifi_ready`) ir klausiamas visada prieš Wi-Fi žingsnius; jau pasakyta sistema nebeklausiama.
- **S7.** K10 „veikia, bet lėtai“ – kitame įrenginyje veikia (`one`), „lėtai“ lieka pastabose; plikas „ne“ – tikslinama, ne „niekur neveikia“.
- Naujos frazės – plano priedas A; likusios sistemų frazės ta pačia forma.

Įgyvendinant (2026-12-23, laukia Andriaus peržiūros):
- **S8.** Rezultato ėjimą (vardas pasakytas) paima Case, kai išvadą turi variklio žodžiai: išvada ir pirmas
  klausimas eina viename ėjime, o klausimas užregistruojamas. Taip užsidarė žinoma spraga „pirmas atsakymas
  po radinio neperskaitomas“ (xfail `test_the_answer_to_the_first_question_is_read_by_the_engine` dabar
  praeina), o testų keliai nebekartoja pirmo atsakymo du kartus.
- **S9.** K10 „nežinau“ reikšmė – `unsure`, ne `unknown`: „unknown“ sistemoje jau reiškia „neperskaityta“.
  Kortelės laukas `tells_nothing: [unsure]`: vėlesnis atsakymas ją pakeičia be prieštaravimo klausimo, o
  `isolate` `other_devices` klausia iš naujo.
- **S10.** „Nebandžiau“ – esamas `again` ir `case_fact_asks_max` (2), o ne nauja riba `k10_try_offers_max`:
  pasiūlymas skamba vieną kartą, kitas neatsakytas ėjimas → `unsure`.
- **S11.** K10 klausimas – kortelės `fail_scope` poreikis su `reader: others` (taip/ne klausimas) ir
  `prefer_ask` (kortelės klausimas prieš `other_devices` modulį). Įrenginio šakos – `fail_scope!=none`, kad
  „visur neveikia“ be atsakymo apie perkrovimą grąžintų įrenginio šaką, kaip buvo.
- **S12.** Paklausimas (`case.asks`) įskaitomas tik tada, kai ėjimą sako Case. Ėjimas, kurį paėmė kita
  taisyklė (atsisveikinimas), klausimo neišeikvoja.
- **S13.** Neįgyvendinta: S7 „lėtai“ į pastabas („veikia, bet lėtai“ skaitomas kaip `one`, pastaba
  neužrašoma).

Andrius patvirtino (2026-12-23, OS žingsnio ir K12 frazių lentelė):
- **S14.** Sistemos klausimas – du moduliai, `phone_os` ir `computer_os` (savas skaitytuvas kiekvienam:
  „Apple“ telefonui yra iPhone, kompiuteriui – Mac). Abu su `worded_only`: žodžius turi tik tas įrenginys,
  kitur žingsnis praleidžiamas. `wifi_ready` / `cable_ready` liko tik bendram įrenginiui. „Nežinau“ →
  `device_os=generic` (bendri žodžiai), „negaliu dabar“ → `reachable=no`.
- **S15.** Papildomi moduliai, kad niekur neliktų dviejų veiksmų: `wifi_password` (prisijungti su
  slaptažodžiu po „Pamiršti“), `power_on` (iPhone įjungti po išjungimo), `nic_open` (laidinė jungtis:
  Windows+R → `ncpa.cpl` → įjungti).
- **S16.** Smulkių žingsnių „padariau“ žodžiai – naujas modulio laukas `done_words`. Jis galioja tik
  dabartiniam žingsniui ir turi neiginio apsaugą („Nematau“ ≠ „matau“). `reported` lieka šuoliui į priekį.
  Bendri žodžiai („matau“, „prisijung“) per `reported` būtų nunešę skambutį į kopėčių galą.
- **S17.** Kai žingsnis baigiasi savo klausimu („Ar matote mygtukus?“), plikas „ne“ / „taip“ atsako į jį,
  o ne į „ar internetas veikia“. Rezultatu laikomi tik aiškūs žodžiai („neveikia“, „atsirado“). Toks
  žingsnis negauna uodegos „Pasakykite, kai padarysite.“.
- **S19.** (Andrius patvirtino 2026-12-23) Kai linijoje nematyti perkrovimo (`router_hung`, `no_flap`),
  pakartojama nuo `unplug`. `on_fail` perkeltas ant `unplug`, o `_retry_or_give_up` grįžta į artimiausią
  ankstesnį nurodymą su `on_fail`. Antras bandymas – irgi du ėjimai. „Perkroviau“ / „Ištraukiau ir įkišau“
  prie `unplug` uždaro ir `reboot` (šuolis leidžiamas tik į iškart sekantį žingsnį). Ankstesni
  `reported_reboot` žodžiai „išjungiau iš elektros“ ir „ištraukiau maitinimo“ perkelti į `reported_unplug`.
- **S18.** Šuolis į priekį perskaito kiekvieno peršokamo klausimo atsakymą („Pilkas, dabar paspaudžiau“ →
  `wifi_on=no`). „Ką tik pasakytas pataisymas“ (`fix_said`) žymimas tik žingsniui, kuris keičia faktą.
- **S20.** Eval scenarijų zondas (fake LLM) parodė spragas, kurios ištaisytos variklyje:
  - Sistemos klausimui „Patikrinau…“ nebeužrašo `device_os=yes`. Klausimas turi uždarymą: po
    `case_fact_asks_max` (2) neatsakytų kartų – `device_os=generic` (prielaida), kaip „nežinau“.
  - `wifi_open` praleidžiamas, kai `wifi_on` jau žinomas (`done_when: [wifi_on=any]`).
  - Klausimu pasibaigiantį nurodymą („Ar matote „Wi-Fi“?“) užbaigia kito žingsnio atsakymas („Išjungtas“).
  - „Dabar veikia“, pasakytas prie nurodymo prieš patikrą, kurią atsako klientas, užbaigia patikrą
    (`_works_now`), o ne paslenka vieną žingsnį. Linijos tikrinamos patikros žodžiai neuždaro.
  - „Paspaudžiau“ – `wifi_enable` atlikimo žodis. „Pasakykite, ką matote.“ nededamas po klausimo.
    Uodegos patikra nejautri didžiosioms raidėms (`plug_power` buvo su dviguba uodega).
  - Identifikuotam klientui Case klausimų metu (kol tiketo etapas neprasidėjo) nebesiūlomas abonento
    kodas (`stuck_backstop`).
  - Žodyno žymė `" on"` → `" on "`: „OnePlus“ nebeužrašo `wifi_on=yes` (anksčiau nematoma, dabar
    `done_when` praleistų žingsnį).
- **S21.** (Andrius patvirtino 2026-12-23) K10 pasiūlymas po „Nebandžiau“ – „Pažiūrėkite, prašau,
  kompiuteryje ar kitame telefone — ar ten internetas veikia?“: „Taip“ į jį yra rezultatas. „Pažiūrėsiu“,
  „palaukite“, „tuoj“ – ne atsakymas. Vedamos kortelės klausimui variklis atsako „Gerai, palauksiu.“, klausimo
  neskaičiuoja ir prielaidos nedaro, kol baigsis `step_doing_max`.
- **S22.** Eval scenarijai pritaikyti naujai eigai: S9, S9b, C2 – sistema ir smulkūs Wi-Fi žingsniai; D8 –
  perkrovimas dviem ėjimais. S6 ir C1 palikti kaip „sutrumpinto atsakymo“ atvejai („ištraukiau ir įkišau“,
  „perkroviau“). S9c – gyvo skambučio ASR tekstas, nekeičiamas. Naujas `S9d_k10_phone_other_works`.
- **S23.** (Andrius: „Fix all“ peržiūros radiniams) `/code-review high` radiniai ištaisyti atskiru commit'u:
  - „dabar veikia“ prie nurodymo prieš patikrą uždaro patikrą (anksčiau – pasenęs `restored=yes` ir žingsnis toliau);
  - „dar nematau“ / „dar ne“ nėra rezultatas (`names_the_result` – tik `works_words` ir naujas `result_no`);
  - K10 atsakymas su „palaukite“ tame pačiame ėjime skaitomas; triukšmas ar „mhm“ – ne „Gerai, palauksiu.“;
  - sistemos klausimo uždarymas neperima „Negaliu dabar“;
  - OS žodžiai – nuo žodžio pradžios, trumpi – visu žodžiu, su neiginiu ir pakeliui („informacija“, „maciau“ ≠ Mac);
  - einant į priekį neužduotas klausimas atsakomas tik vertę įvardijančiu žodžiu, ne plikiu „taip“;
  - K10 pasiūlymas pagal įrenginį (`fail_scope.again_on.<įrenginys>`): kompiuterio klientui – „telefone ar kitame
    kompiuteryje“;
  - po kortelės keitimo išvada sakoma kortelės `told` žodžiais (be „sugedęs“ prieš lemputes);
  - `wifi_list` ir `nic_open` praleidžiami, kai jų klausimo atsakymas jau žinomas;
  - pakeitus gedusį įrenginį, ankstesnio įrenginio sistema pamirštama.
- **S24.** (Andrius pritarė rekomendacijai) Eval šakos kodui: 12/14. S6 krito, nes „ištraukiau ir įkišau“ prie
  „Ar galite prieiti?“ dabar atsako abi perkrovimo puses (S5), ir nurodymas nebeskamba. Tai norimas elgesys, tad
  pakeistas scenarijus, ne variklis: S6 klientas eina vedamu perkrovimu dviem ėjimais („Ištraukiau laidą“, „Įkišau
  atgal“). S4f krinta dėl T39 žingsnio `power_other_socket` (scenarijaus klientas į jį neatsako); `develop` bazė
  `e58a9b2` dar neturėjo T39 – tikrinama `develop` paleidimu.

## Rezultatas

- **Kas padaryta.** Išvada – variklio frazė prieš pirmą klausimą (S1, #148, #138); „O kitame įrenginyje
  internetas veikia?“ iškart po įrenginio (K10, #149); telefono / kompiuterio sistema prieš žingsnius ir vienas
  veiksmas su vienu klausimu per ėjimą (S6, K12, #147); miręs routeris – „ar dega bent viena lemputė?“ (#145);
  po tilto linijos faktai – apie kompiuterį (#153); routerio perkrovimas dviem ėjimais (S5).
- **Testai.** Pilnas rinkinys po peržiūros pataisų: 4772 passed, 13 skipped, 28 xfailed; ruff švarus.
  Aldonos skambutis eina pagal tikslinį dialogą (`test_aldonas_call_goes_one_step_a_turn`).
- **Peržiūra.** `/code-review high`: 11 radinių, visi ištaisyti atskiru commit'u (S23).
- **Eval (šakos kodas, Andrius, 2026-12-23).** S9, S9b, S9c, S9d, C2, S4, S4b–S4e, D8, C1 – praėjo. S6 po
  scenarijaus pakeitimo (S24) – praėjo. S4f – krinta (5/8); krinta ir `develop` (`95334e0`) su tomis pačiomis
  patikromis: T39 žingsnis `power_other_socket` scenarijuje neatsakomas – T39 skola, ne T40.
- **Liko (kandidatai tolesnei užduočiai).** S4f scenarijus po T39 kitos rozetės žingsnio; `confirm_end` sako „Dar
  nespėjau pasakyti, ką radau“; po nepadėjusio žingsnio dubliuojasi tekstas; S7 „lėtai“ į pastabas neįgyvendinta;
  `how.wifi_join_own` į „Kurį tinklą?“ rodo tinklų sąrašo atidarymą; įrenginio pataisymo sakinys („Ai ne,
  kompiuteryje…“) be modelio neperskaitomas.
- **Retro (2026-12-23).** PR #232 sujungtas. Pamokos – `docs/lessons.md` (atmetimo lentelė visiems paliečiamiems
  skaitytuvams; naujas kortelės žingsnis → visi tos kortelės eval scenarijai).
