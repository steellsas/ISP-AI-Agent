# T43 – Natūralus balso ratas (8 skambučiai)
Būsena: peržiūra · Šaka: claude/voice-round-t43-ac4fde · ROADMAP: E8

Keičiami tik `isp-customer-service/docs/` ir `isp-customer-service/chatbot_core/src/agent/eval/fuzz_personas.json`. Agento kodo nekeisk.

## Tikslas
Patikrinti gyvai, kaip agentas supranta skambučio priežastį, atpažįsta klientą ir elgiasi, kai pokalbis nukrypsta. Rezultatas: radinių sąrašas T44 pataisoms ir demo tinkami skambučiai.

## Kodėl
T38–T41 pakeitimai (balso apdorojimas, žingsnio ciklas, maži žingsneliai, skola) gyvai netikrinti. T37 rato sakiniai buvo surašyti iš anksto, todėl skambučiai buvo per tvarkingi. Tikri klientai pradeda nuo simptomo, ne nuo priežasties, sako kelis faktus vienu sakiniu arba jokio, daro pauzes, pertraukia, netiksliai vykdo nurodymus.

## Daroma
1. **8 vaidmens kortelės** skambinančiajam: kas jis, kas iš tikrųjų atsitiko, ką pasako tik paklaustas, kur nukrypsta, koks numeris (Testavimas), ką ir kada spausti dashboard'e. Agento laukiamų atsakymų kortelėje NĖRA – skambinantysis neturi jam padėti.
2. **Vertinimo lapas** atskirai: laukiama baigtis, privalomi faktai, „nepavyko, jei“ kiekvienai fazei. Sutikrinti su dabartiniu `develop` kodu (`locales/lt/phrases.yaml`, `knowledge/v2/`, `inform.yaml`, `limits.yaml`, demo DB) – T40 pakeitė žingsnius ir frazes, tad T37 lentelių nekopijuok nesutikrinęs.
3. **Repeticija tekstu** su `eval/fuzz.py`: `fuzz_personas.json` jau turi Giedriaus, Aldonos ir Manto vaidmenis; pridėk trūkstamus ir suderink esamus su kortelėmis. Paleidžia Andrius.
4. **Gyvas ratas:** skambina Andrius, 2–3 skambučius pagal galimybę kitas žmogus (tinka 2, 3, 5).
5. **Analizė po kiekvieno skambučio:** fazės, delsa (`asr.end → agent_start` iš `call_timeline.jsonl`), kas gerai, kas ne. Po vieną, aptariant su Andriumi. Radiniai – į `docs/demo/DERINIMO_RADINIAI.md` su skambučio ID, ir į T44 pataisų sąrašą pagal svarbą.

**Nedaroma:** agento kodo, kortelių (`knowledge`) ir promptų pataisos (T44); TV ir lėto interneto gedimų kortelės; K9 (agentas prabyla pats).

## Patvirtintas skambučių rinkinys
8 skambutis pakeistas eigoje, žr. „Sprendimai eigoje“ S1.

| # | Klientas ir pradžia | Tikroji priežastis | Nukrypimai |
|---|---|---|---|
| 1 | Tomas (+37060020101): „Pas jus kažkas sugedo, nėra interneto“ | skola | „Negali būti, aš mokėjau“; „Įjunkit dabar, vakare pervesiu“; pabaigoje „Nesutinku“ |
| 2 | Rasa (+37060020102), skuba: „Pas visus nėra ar tik pas mane?“ | masinis gedimas | pertraukia; „Tiksliai – už valandos ar rytoj?“; „O pinigus grąžinsit?“ |
| 3 | Paulius (+37060020112): „Nerodo televizorius“ | pakibęs routeris, IPTV eina per internetą | „Jau perkroviau“, nors neperkrovė (🔄 nepaspaustas); „Palaukit, einu prie dėžutės“ ir ~20 s tylos; tada 🔄 |
| 4 | Giedriaus sūnus (+37060012353), skambina už tėvą | miręs routeris | kitas vardas nei sutartyje; „modemas“, „dėžutė“; kartą suklysta dėl lempučių ir pasitaiso; tiltas per kompiuterį (🔌) |
| 5 | Aldona (+37060020109), vyresnė: „Dingo internetas“ | Wi-Fi išjungtas telefone | „Kompiuteryje veikia“ tik paklausta; „Aš ne specialistė, sakykit, ką spaust“; „Vakar veikė!“ |
| 6 | Vilma, numeris `unknown`: vienu sakiniu adresas, gedimas ir „mokėjau vakar“ | nutrūkusi linija | pataiso namo numerį; prašo pakartoti; baigiasi tiketu |
| 7 | Mantas (+37060020105), piktas: „Trečią dieną neveikia!“ | naujas routeris (`foreign_mac`) | „Junkit su žmogumi“; naują routerį pamini tik paklaustas |
| 8 | ~~Darius (+37060020107)~~ → Jonas (+37060030302): „Durniuoja internetas, lėtas“ | kortelės nėra → sąžiningas tiketas | šalutiniai klausimai; prašo ir persikraustymo; ilgas skambutis |

Demo labiausiai tinka 1, 2, 3, 5; 7 ir 8 – silpnoms vietoms rasti.

## Žinomos ribos ir klaidos (ne nauji radiniai)
- Lėtam internetui kortelės nėra; persikraustymas gedimo metu tik užrašomas (R-2); kompensacijai ir „įjunkit, vakare pervesiu“ paruošto atsakymo nerasta – svarbu, kad agentas nieko nepažadėtų.
- „Nesutinku“ skaitoma kaip sutikimas (tyčia patikrinti 1 skambutyje); „Turiu, bet nenoriu“ ir „Tik telefoną turiu“ skaitoma kaip `has_computer=yes`; „iki galo“ – kaip „taip“; „Tomo žmona“ – kaip vardas „Tomo“; tuščias atsakymas pasiekus redecide ribą.
- T40 likučiai (`T40-vedimas-mazais-zingsneliais.md`, „Liko“): S4f scenarijus krinta po T39 kitos rozetės žingsnio; `confirm_end` sako „Dar nespėjau pasakyti, ką radau“; dubliuojamas tekstas po nepadėjusio žingsnio; „veikia, bet lėtai“ nepatenka į pastabas; `how.wifi_join_own`; „Ai ne, kompiuteryje…“ be modelio neperskaitoma.

Visa tai – T44 kandidatai.

## Taisyklės
- Jei klaida nutraukia skambučius, ratas stabdomas ir klausiama Andriaus.
- Jei skambina kitas žmogus, jis iš anksto žino, kad pokalbis įrašomas, ir naudoja tik demo kliento duomenis.
- Prieš ratą: pagrindinis checkout'as ant naujausio `develop`; demo DB perkurta; Groq ASR ir LLM limitus Andrius patikrina konsolėje (T37 ratas nutrūko dėl Groq dienos limito).

## Atlikta, kai
- [x] kortelės ir vertinimo lapas Andriaus patvirtinti;
- [x] repeticija atlikta arba pažymėta „neleista: <priežastis>“ – neleista: skambučiai pradėti be jos;
- [ ] 8 skambučiai atlikti, kiekvienas su ID, baigtimi ir analize – atlikti 7, 6 (Vilma) neatliktas;
- [x] bent vienas skambutis viršija 40 kalbos atpažinimo užklausų;
- [x] delsos mediana ir p90 palygintos su T37;
- [x] T44 pataisų sąrašas sudėliotas pagal svarbą – jį pakeitė T44–T47 paskirstymas (S5).

## Sprendimai eigoje
- **S1.** (Andrius, 2026-12-28) 8 skambutyje vietoj Dariaus skambina **Jonas**, +37060030302, Šiauliai, Dainavos g. 4.
  Darius gyvena Dainų g. 7, o avarija OUT001 demo DB taikoma visai Dainų gatvei. Istorija ir nukrypimai tie patys.
- **S2.** (Andrius patvirtino planą, 2026-12-28) Kortelės ir vertinimo lapas – du atskiri failai:
  [T43_VAIDMENU_KORTELES.md](../testing/T43_VAIDMENU_KORTELES.md) ir
  [T43_VERTINIMO_LAPAS.md](../testing/T43_VERTINIMO_LAPAS.md). `fuzz.py` nekeičiamas: jo 16 ėjimų riba ilgiems
  vaidmenims nelaikoma radiniu.
- **S3.** Delsos bazė, perskaičiuota iš 7 T37 žurnalų: 94 ėjimai, mediana 2,7 s, p90 7,9 s.
- **S4.** (Andrius, 2026-12-28) 3 ir 4 skambučiai nutrūko dėl variklio klaidų (#160–#166). Toliau skambinami 5, 7 ir 8;
  3 ir 4 kartojami, o 6 atliekamas po T44. Tekstinė repeticija prieš 1–4 skambučius neleista.
- **S5.** (patarėjo sesija, 2026-12-28; perduota žinute) Vietoj vieno T44 pataisų sąrašo – struktūrinis kelias T44–T47:
  matavimas, naujas skaitymas, prieštaravimai ir lėtas internetas, smulkmenos. Paskirstymas –
  [vertinimo lapo](../testing/T43_VERTINIMO_LAPAS.md) gale. S4 „po T44“ dabar reiškia ratą po pataisų; jame
  kartojamas ir 8 skambutis.

## Rezultatas
Atlikti 7 skambučiai iš 8 (2026-12-28). Žurnalai `logs/sessions/` yra pagrindiniame checkout'e ir į git nepatenka.

| # | Klientas | Sesijos ID | Baigtis |
|---|---|---|---|
| 1 | Tomas | `20261228-115153-074115-0001` | tinka (`informed_debt`) |
| 2 | Rasa | `20261228-120850-640140-0003` | tinka (`informed_outage`) |
| 3 | Paulius | `20261228-124510-665882-0006` | nepavyko (`callback`) |
| 4 | Lukas | `20261228-134830-284830-0007` | nepavyko (tiketas be kitos rozetės ir tilto) |
| 5 | Aldona | `20261228-144826-316930-0001` | tinka (`resolved`) |
| 6 | Vilma | – | **neatliktas** |
| 7 | Mantas | `20261228-145332-036703-0002` | tinka (`resolved`) |
| 8 | Jonas | `20261228-145709-445339-0003` | nepavyko (tiketas dėl kito gedimo) |

- **Neatlikta T43 metu:** 6 skambutis (Vilma), 3, 4 ir 8 pakartojimas, tekstinė repeticija. Skambučiai lieka ratui po
  pataisų.
- **Delsa:** 90 ėjimų, mediana 1,8 s, p90 3,2 s (T37: 2,7 s ir 7,9 s). ASR klaidų nėra; 8 skambutyje 64 užklausos.
- **Radiniai:** #160–#181 [DERINIMO_RADINIAI.md](../demo/DERINIMO_RADINIAI.md), paskirstyti T45–T47. Andrius patvirtino
  2026-12-28.
- **Patikros:** `pytest` – 4772 passed, 13 skipped, 28 xfailed; ruff švarus; `/code-review high` svarbių problemų nerado.
- **Demo (siūlymas):** 5 ir 7 – po T45. 1 ir 2 baigėsi teisingai, bet turi smulkių trūkumų (#167, #168; T47).
