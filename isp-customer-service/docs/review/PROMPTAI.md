# Promptų ir LLM parametrų žurnalas (v3 6 etapas)

Kiekvienas prompto ar LLM parametro pakeitimas užrašomas čia: **ką** keičiame, **kodėl**, **kaip
matuojame** ir **koks rezultatas**. Andrius (2026-10-12): *„kiekvienam prompto koregavimui
pasirašysime, ką keičiame ir kodėl"*; kiekvieną žingsnį prieš keičiant aptariame.

## Kaip matuojama

```
uv run python src/agent/eval/run_eval.py --runs 3 --json ../logs/eval_<žingsnis>.json
uv run python src/agent/eval/metrics.py ../logs/eval_base.json --compare ../logs/eval_<žingsnis>.json
```

`metrics.py` iš eval ataskaitos ir trace'ų suskaičiuoja:

- LLM vaidmenims (suvokimas, kalbėjimas, analitikas): kvietimai, įeinantys / išeinantys tokenai,
  vėlavimo mediana ir p90;
- atsakymai: kiek parašė variklis, kiek LLM, ilgis (vidurkis / max);
- scenarijai: praėję visus paleidimus, **nestabilūs** (kartą praeina, kartą ne), krentantys visada;
- suvokimo stabilumas: tas pats kliento sakinys skirtinguose paleidimuose — kiek kartų perskaitytas
  skirtingai.

Terminai (Andrius, 2026-10-12): „maršrutizatorius" yra taisyklingas lietuviškas žodis, ne klaida.

## Žingsniai

| Žingsnis | Kas | Būsena |
|---|---|---|
| 6.0 | Matavimo pagrindas (`metrics.py`, eval ×3 dabartiniu kodu) | ✅ |
| 6c | Parametrai pagal vaidmenį | ✅ paliekama; stabilumo pagerėjimas nepasitvirtino |
| 6a | Kalbėjimo promptas pagal fazę | ✅ −22 % tokenų; 39/40, 0 nestabilių |
| 6b | Suvokimo LLM nekviesti, kai atsakymą perskaitė skaitytuvas | ✅ suvokimo kvietimai −65 %; 46/48 |
| 6d | Lietuvių kalbos taisyklės ir terminai | ✅ nežinomi žodžiai −31 %; `kalba.yaml` |

---

### 6.0 Pagrindas (2026-10-12)

Kodas: develop po `fix/live-calls-1012`. Eval ×3 (`logs/eval_base.json`).

| Vaidmuo | Kvietimai | Įeina tok. | Išeina tok. | ms mediana | ms p90 |
|---|---|---|---|---|---|
| Suvokimas | 547 | 1 890 | 66 | 626 | 949 |
| Kalbėjimas | 541 | 2 508 | 49 | 465 | 670 |
| Analitikas | 207 | 827 | 14 | 312 | 606 |

- Atsakymai: 1 026 (variklis 485 / LLM 541), ilgis vidutiniškai 108 simb., max 271.
- Scenarijai: 39/40 praeina visus 3 paleidimus; nestabilių 0; visada krenta **I2** — Gemma rašo
  „nerodu" vietoj „nerandu" (kalbos klaida, 6d kandidatas), todėl patikra žodžio neranda.
- Suvokimas: **8 iš 182** sakinių skirtinguose paleidimuose perskaityti skirtingai.

---

### 6c Parametrai pagal vaidmenį (2026-10-12, Andrius pritarė)

| Vaidmuo | Buvo | Dabar | Kodėl |
|---|---|---|---|
| Suvokimas ir tiketo skaitytuvas (JSON: ką klientas pasakė, telefonas / laikas) | temperature 0.3 (numatyta), max_tokens 500 (numatyta) | **0**, **200** | Tai skaitymas, ne kūryba: su 0.3 tas pats sakinys kartais perskaitomas kitaip (eval S4: „Vis tiek nedega" kartą „laidas ištrauktas", kitą „neaišku"). Didžiausias matytas atsakymas 131 tok. — 200 palieka atsargą, bet nebeleidžia išsiplėsti |
| Kalbėjimas (ką girdi klientas) | 0.3, 150 | **0.2**, 150 | Mažiau atsitiktinių žodžių ir kalbos klaidų („lemputžių"), tonas lieka gyvas. Riba 150 jau tinkama |
| Analitikas (fone) | 0.2, 700 | nekeista | atsakymo laikui įtakos neturi |
| Klasifikatorius | 0, 150 | nekeista | jau tinkama |

Reikšmės — `knowledge/limits.yaml` (`perception_temperature`, `perception_max_tokens`,
`speak_temperature`), kad jas būtų galima keisti be kodo.

Laukiama: stabilesni eval rezultatai (mažiau nestabilių scenarijų ir skirtingai perskaitytų
sakinių), šiek tiek trumpesnis suvokimas. Rizika maža; blogiau — grąžinam.

**Rezultatas (eval ×3, `logs/eval_6c.json`, palyginta su pagrindu):**

| | Pagrindas | 6c |
|---|---|---|
| Suvokimas: tas pats sakinys perskaitytas skirtingai | **8 / 182** | **3 / 182** |
| Scenarijai, praėję visus 3 kartus | 39 / 40 | 38 / 40 |
| Nestabilūs | 0 | 2 — I2 (Gemma „nerodu", 6d) ir K1 (ilgis 1 iš 3) |
| Visada krentantys | 1 (I2) | 0 |
| Atsakymo ilgis vid. / max | 108 / 271 | 109 / 259 |
| Suvokimo vėlavimas med. / p90 | 626 / 949 ms | 691 / 1 002 ms |

- ~~Pagrindinis tikslas pasiektas: suvokimo skaitymai beveik trigubai stabilesni (8 → 3).~~
  **Pataisyta po pakartotinių matavimų:** tolesniuose eval ×3 (su tuo pačiu suvokimo promptu ir
  temperatūra 0) skirtingai perskaitytų sakinių buvo 7, 5 ir 8 — tiek pat, kiek pagrinde. „3"
  buvo vieno paleidimo sėkmė: Scaleway atsakymai nėra deterministiniai net su temperatūra 0.
  6c paliekamas (skaitymui temperatūra 0 vis tiek teisinga, riba 200 saugi), bet stabilumo
  pagerėjimo **nepatvirtina**; stabilumą mažins 6b (mažiau sakinių per modelį).
- Vėlavimas +60 ms — ne dėl parametrų (temperatūra skaičiavimo nekeičia, tokenų tiek pat), o
  tiekėjo (Scaleway) svyravimas tarp paleidimų skirtingu paros metu.
- I2 iš „visada krenta" tapo „kartais praeina"; K1 — žinomas ilgio svyravimas (6a/6d).

Sprendimas: **paliekama** (laukia Andriaus patvirtinimo).

---

### 6a Kalbėjimo promptas pagal fazę (2026-10-12, Andrius pritarė)

**Kodėl.** Kalbėjimo kvietimo prefiksas buvo ~6 700 simbolių (79 % viso kvietimo), iš jų ~4 700
bendros dalies kiekviename ėjime. Joje taisyklės kartojosi (vienas klausimas ×3, „nieko, ko nėra
kortelėje" ×3, „ne užregistravau" ×2), keliavo kitų fazių taisyklės (identifikacija ir tiketas
tikrinant lemputes) ir pasenusios („kviesk įrankius tik su tikrais duomenimis" — kalbėtojas
įrankių neturi nuo M5).

**Kaip dabar sudedama.** `branduolys` + `fazės blokas` + `įgūdis`:

```
speak/system.md (+ partials/identity.md)    visada
phases/identify.md                           pasisveikinimas, kreipimosi priežastis, identifikacija
phases/investigate.md                        tyrimas
phases/ticket.md                             registracija (tik čia — kliento telefono numeris)
skills/<įgūdis>.md                           kaip iki šiol
```

**Kiekviena taisyklė — kur buvo, kur dabar:**

| Taisyklė | Buvo | Dabar | Kodėl |
|---|---|---|---|
| Kas tu esi (technikas, šiltas) | identity | branduolys | visada reikia |
| Interneto ir TV gedimai — tavo sritis | identity | branduolys (1 eil.) | visada reikia |
| Sąskaitos, sutartys ne tavo — atsakingas žmogus paskambins | identity | **išmesta iš branduolio** | jau yra `inform_news` įgūdyje; šalutinei temai atsakymą duoda kortelės SIDE TOPIC eilutė |
| Trumpi sakiniai, 5–10 žodžių, be markdown | identity + system | branduolys, **1 kartą** | dublikatas |
| Vienas klausimas atsakyme | identity + system + kortelės skyrius (×3) | branduolys, **1 kartą** | dublikatas |
| Reakcija tik į tai, ką pasakė; nesakyti „gerai, kad perkrovėte"; kaitalioti pradžią | identity + kortelės skyrius | branduolys, sujungta | dublikatas |
| Pirma KODĖL, pasitikėjimas su pagrindu; nekaltinti | identity | branduolys | visada reikia |
| Vardas — kada | identity | branduolys | visada reikia |
| Vardas šauksmininku (Andriau) | identity + kalbos instrukcija | **tik kalbos instrukcijoje** | dublikatas (ten išsamiau) |
| Ne aklavietė | identity | branduolys | visada reikia |
| Tyla — neatsiprašinėti | system | branduolys | visada reikia |
| Neturi įrankių, variklis sprendžia | system | branduolys | visada reikia |
| Kortelė yra tiesa; nieko, ko nėra kortelėje | system + identity + facts_integrity (×3) | branduolys, **1 kartą** | dublikatas |
| Nesakyti to, kas neįvyko | identity | branduolys | visada reikia |
| PLAN GOAL eilės tvarka; WORD FOR WORD; Backup | system | branduolys | identifikacija ir tiketas jas naudoja |
| CHECK BACK baigiasi „ar taip?" | system | **išmesta** | jau parašyta pačioje CHECK BACK eilutėje |
| FINDINGS MOMENT 2–3 sakiniai, be sąrašų | system | **išmesta** | jau parašyta pačioje FINDINGS MOMENT eilutėje |
| TICKET STEP: „užregistruosiu", ne „užregistravau"; REGISTERED | system + identity | **išmesta** | jau parašyta TICKET STEP eilutėje ir `inform_news` / `ticket_offscript` įgūdžiuose |
| SYMPTOMS — klausti tik to, ko trūksta | system | **kortelės SYMPTOMS eilutėje** | taisyklė keliauja tik kartu su eilute |
| Skaičiai skaitmenimis („dvylika" → 12) | facts_integrity | `phases/identify` | adresai ir butai — identifikacija |
| Neaiškus STT — pakartoti, ką išgirdai; adresas, kurį klientas PATVIRTINA | facts_integrity | `phases/identify` | identifikacija |
| Sutarties savininko vardo nesakyti | system | `phases/identify` | identifikacija |
| Sakyk, ką MATAI linijoje, abi puses | identity | `phases/investigate` | tyrimas |
| Kviesk įrankius tik su tikrais duomenimis | facts_integrity | **išmesta** | kalbėtojas įrankių neturi (M5) |
| Kliento telefono numeris | system | `phases/ticket` | reikia tik registruojant |

Kalbos instrukcija (Jūs forma, šauksmininkas, gramatika) — nekeista, tai 6d.

**Dydis:** prefiksas ~6 700 → **3 500–5 000** simbolių (pagal įgūdį ir fazę; ~−35 %). Testas
`test_skills` riba 7 300 → 5 300, kad nebeaugtų nepastebimai.

**Rezultatas (eval ×3, `logs/eval_6a2.json`, palyginta su 6c):**

| | 6c | 6a |
|---|---|---|
| Kalbėjimo įeinantys tokenai | 2 507 | **1 946 (−22 %)** |
| Kalbėjimo vėlavimas med. / p90 | 490 / 714 ms | **435 / 648 ms** |
| Atsakymo ilgis vid. / max | 109 / 259 | 106 / 259 |
| Praėję visus 3 kartus | 38 / 40 | 37 / 40 |
| Nestabilūs | I2, K1 | X_dhcp (1/3, žinomas žargonas) |
| Visada krenta | — | I2 (Gemma „nerodu"), S4b |
| Suvokimas: skirtingai perskaityta | 3 / 182 | 7 / 181 (suvokimo promptas nekeistas; pagrinde buvo 8) |

- **S4b praeidavo atsitiktinai**: Gemma pasakydavo pavyzdinį sakinį iš senos bendros dalies
  („…užregistruosiu jūsų klausimą"), ir pažado sargas jį paversdavo registracija. Tikroji klaida
  buvo ir anksčiau: šalutinis klausimas vidury sprendimo („Gerai, ačiū, veikia. Alio, kada dėl
  routerio paskambinsit?") užšaldo Case, „veikia" neįskaitomas, Gemma išsigalvoja žingsnį.
  Siūlytas variklio pataisymas — laukia Andriaus sprendimo.
- **Patikslinimo pataisymas pakeliui** (S9 krito dėl jo, ne dėl 6a): kliento būtojo laiko
  žodžiai („patikrinau", „pažiūrėjau") yra „padaryta"; nuogas „Gerai" ir „turiu rankoje" po
  nurodymo — „darau", agentas laukia, neklausia; konkretesni klausimai („Ar jau įkišote tą
  laidą į kompiuterį?"). S9 — 3/3.

Sprendimas: **paliekama** (kalbėjimas −22 % tokenų, −55 ms), S4b — atskiras variklio taisymas.

**Variklio taisymai, kuriuos atidengė 6a** (Andrius pritarė 2026-10-12):

1. *Rezultatas ir klausimas viename sakinyje* („Gerai, ačiū, veikia. Alio, kada dėl routerio
   paskambinsit?"): šalutinė tema nebeužšaldo Case, kai teiginyje yra sprendimo rezultatas
   („veikia" / „neveikia") ar „padariau"; Case pasiima rezultatą, į klausimą atsakoma tame
   pačiame atsakyme. Rezultatas skaitomas tik iš teiginių, ne iš klausimų.
2. *Patikra nebeklausia to, ką klientas jau pasakė*: linija rodo, kad veikia, ir klientas jau
   pasakė „veikia" — „ar jums jau veikia?" nebeklausiama.
3. *Atsisveikinimas be diakritikų*: „Ne, ačiu, viskas" (ASR be nosinės) buvo palaikytas
   „vis dar neveikia" ir atidarė išspręstą skambutį (S1, S1v). Dabar lyginama sulyginus
   diakritikus.

Abu S4b ir S1 anksčiau praeidavo **atsitiktinai** — perteklinis klausimas ar prompto pavyzdys
paslėpdavo klaidą.

**Galutinis rezultatas (eval ×3, `logs/eval_6a4.json`, palyginta su 6c):**

| | 6c | 6a + taisymai |
|---|---|---|
| Kalbėjimo įeinantys tokenai | 2 507 | **1 949 (−22 %)** |
| Kalbėjimo vėlavimas med. / p90 | 490 / 714 ms | **457 / 668 ms** |
| Atsakymo ilgis vid. / max | 109 / 259 | 105 / 259 |
| Praėję visus 3 kartus | 38 / 40 | **39 / 40** |
| Nestabilūs | 2 | **0** |
| Visada krenta | — | I2 (Gemma „nerodu" — 6d) |

---

### Išspręsto gedimo išvada ir sargas (2026-10-13, Andrius)

Ne prompto, o variklio pakeitimas, bet keičia tai, ką modelis gauna kaip PLAN GOAL:

- **Išvada** visada: koks buvo gedimas (`summary.resolved.<gedimas>` arba `fixes:` priežastis),
  ką padarėme (`summary.did`), kad veikia — ir tik tada „ar dar turite klausimų?". Atsisveikinus
  tame pačiame sakinyje — išvada ir atsisveikinimas, be klausimo.
- **Sargas**: patikra su klausimu („ar veikia?") užbaigiama tik kai linija IR klientas sutinka;
  „vis tiek neveikia" / „vėl nebeveikia" — neištaisyta; kita — perklausiama.
- Eval ×3: 41/42, 0 nestabilių (`logs/eval_concl.json`).

---

### 6d Lietuvių kalba (2026-10-13, Andrius pritarė)

**Kodėl.** ~9 400 agento atsakymų (eval + gyvi skambučiai): ~5 % LLM atsakymų turėjo aiškią
kalbos klaidą — dažniausios „sutvarkėsi" (55), „lemputžių" (42), „nerodu" (25), sugadintas
„Telefonu šio … neišspręsim" (29), išgalvoti žodžiai („pusmogaudis", „sušlykštėjo").

**Kur gyvena kalbos taisymai** — `locales/lt/kalba.yaml` (Andriaus sprendimas: ne į promptus):

| Sąrašas | Kam |
|---|---|
| `taisymai` | klaida → teisinga forma; taisytuvas keičia prieš balsą (pilni žodžiai, didžioji raidė išlaikoma), kiekvienas pakeitimas — trace `language_fix` |
| `i_prompta` | kurios iš jų keliauja į promptą kaip „nesakyk → sakyk" (tik dažniausios) |
| `teisingi` | teisingi žodžiai, kurių nėra kirčiavimo žodyne — kad matavimas jų nelaikytų klaida |

Naujas žodis — viena eilutė šiame faile; kodo ir prompto keisti nereikia.

**Pakeitimai:**

| Žingsnis | Kas | Kodėl |
|---|---|---|
| 6d.1 | `metrics.py`: atsakymai su žodžiu, kurio nėra žodyne (balso kirčiavimo žodynas + mūsų frazės + `teisingi`), taisytuvo pataisymai, 15 įtartiniausių žodžių | be skaičiaus nežinotume, ar padėjo; įtartini žodžiai — kandidatai į `taisymai` / `teisingi` |
| 6d.2 | `summary.did` frazės bendrine forma („pažiūrėjome", ne „pasižiūrėjom"); „Telefonu neišspręsim" → „Telefonu šio gedimo neišspręsime" | modelis perrašydavo šnekamąsias formas ir nepilną sakinį — ir sugadindavo |
| 6d.3 | Kalbos instrukcijoje: „tik žodžiai, kuriais tikras; jei ne — paprastas kasdienis; neišgalvok"; „kortelės cituojamų žodžių nelinksniuok"; „nesakyk → sakyk" eilutė iš `i_prompta` | konkretūs pavyzdžiai veikia geriau nei bendras „rašyk taisyklingai" |
| 6d.4 | Taisytuvas sakinių sarge (kartu su kirilicos keitimu) | kas praslysta pro promptą — klientas vis tiek išgirsta teisingai |

Prompto dydis +~450 simbolių; testo riba 5 300 → 5 600.

**Pagrindas (prieš 6d, `logs/eval_concl.json`):** 36 / 1 077 atsakymų su žodžiu, kurio nėra
žodyne (3,3 %); visada krenta I2 („nerodu").

**Rezultatas (eval ×3, `logs/eval_6d.json`, palyginta su pagrindu):**

| | Prieš 6d | 6d |
|---|---|---|
| Atsakymai su žodžiu, kurio nėra žodyne | 29 / 1 077 | **20 / 1 077 (−31 %)** |
| Taisytuvo pataisytos klaidos | — | 9 (pajungti ×6, nesusprendau, dalykštį, išgirta) |
| I2 („nerodu") | krenta 3/3 | praeina 2/3 |
| Kalbėjimo įeinantys tokenai | 1 947 | 2 114 (+167 — kalbos taisyklės) |
| Praėję visus 3 kartus | 41 / 42 | 39 / 42 |

- Nauji įtartini žodžiai (kandidatai į `taisymai`): nedėgamės, skoningos, perkišėme,
  išsaugtumėte, užtrūkimus, nenuradinau, nesužinau, prispaudžtas.
- S1 ir S4b nestabilumas — ne dėl 6d: abiem atvejais modelis pats pasako „užregistruosiu",
  ir pažado sargas paleidžia registraciją (S1 — identifikacijos metu, netikra; S4b — prie
  išvados prideda telefono klausimą, atsakymas 305 simb.). Tas pats S1 atvejis buvo ir prieš
  6d (1/3). Atskiras klausimas — kada modelio žodis gali paleisti veiksmą (aptarti).

Sprendimas: **paliekama**.

---

### Registracija tik variklio sprendimu (2026-10-13, Andrius pritarė)

Kortelės ir pavyzdžių pakeitimai (prompto dalis; visa — `STRUKTURA_V3.md` §6.1):

| Kur | Buvo | Dabar | Kodėl |
|---|---|---|---|
| STUCK (neidentifikuotas) | „…or register the problem for a call-back" | „Promise no registration — the engine decides that." | registraciją siūlė modelis, ne variklis |
| STUCK (identifikuotas) | „…or offer to register the fault (a technician will get in touch)" | „a smaller, simpler question. Promise no registration or technician" | — „ — |
| ONE MORE CHANCE | „…say that if it does not work you will register a technician" | „Promise nothing about a technician or a registration — the engine decides" | — „ — |
| LONG WAIT | „…or offer to register the fault" | „Promise no registration — the engine decides that." | — „ — |
| `skill_answer_side` pavyzdys | „…atsakingas žmogus, užregistruosiu klausimą" | „Tai ne mano sritis — šiuo klausimu geriausiai atsakys atsakingas žmogus" | pavyzdį modelis kartodavo ne vietoje |

**Rezultatas (eval ×3, `logs/eval_reg.json`, palyginta su 6d):**

| | 6d | Registracija tik variklio |
|---|---|---|
| Praėję visus 3 kartus | 39 / 42 | **40 / 42** |
| S1 (netikra registracija identifikacijos metu) | nestabilus | **3/3** |
| I2 („nerodu") | 2/3 | **3/3** |
| Nestabilūs | 3 | 2 — S4b (ėjimo ilgis 298 > 280, 1/3; buvo ir prieš), X_dhcp (žargonas, 1/3) |
| Ilgiausias atsakymas | 305 | 259 |

Sprendimas: **paliekama**.

---

### D Analitiko signalai (2026-10-14, Andrius pritarė)

Analitiko prompto (`prompts/sensors/analyst.md`) pakeitimas — du nauji signalų tipai:

| Signalas | Ką analitikas praneša | Ką daro variklis | Kodėl |
|---|---|---|---|
| `dead_end` | kelis ėjimus klientas negali atlikti ar atsakyti, ko reikia žingsniui; `value` — kas neveikia | žingsnis laikomas užstrigusiu: dar vienas šansas → išvada → registracija („nesusikalbame") | aklavietę mato ir modelis, bet sprendžia variklis |
| `wants_technician` | klientas užsiminė, kad mieliau norėtų meistro (ne klausimas apie kainą) | paklausia; „taip" → registracija („klientas prašo"); „ne" → toliau | tai spėjimas — patikslinti, ne spėti |

Taisyklė „NEVER suggest a diagnosis, an action, a step or a reply" lieka — signalas yra
pastebėjimas, ne veiksmas.

**Rezultatas (eval ×3, `logs/eval_D.json`, palyginta su ankstesniu):** 40/42 — kaip ir buvo;
nestabilūs S4b (ėjimo ilgis) ir I2 (Gemma); analitiko įeinantys tokenai 832 → 973. Nauji
signalai eval'e nesuveikė — scenarijuose nėra aklaviečių ir užuominų; juos tikrina unit testai.
Visų vaidmenų vėlavimas šiame paleidime ~2× (ir kalbėjimo, kuris nekeistas) — Scaleway apkrova.

Naujas scenarijus D8d (aiškus prašymas vidury tyrimo) atidengė dviejų taisyklių susidūrimą —
„klientas prašo → registruoti" ir „meistras tik po perkrovimo" (`only_after`) — laukia sprendimo.

Sprendimas: **paliekama**.

### Identifikacija pirma; vienas atviras klausimas (2026-10-14, Andrius pritarė)

Kalbėjimo kortelės (`speak/context_card.py`) pakeitimai po dviejų gyvų skambučių:

| Kas | Buvo | Dabar | Kodėl |
|---|---|---|---|
| Sutarties savininko vardas | eilutė „Contract holder: …" su taisykle „niekada nesakyk" | eilutės nėra | modelis pats paklausė „sutartis Giedriaus Giedraičio vardu?" — privatumas; ko nemato, to nepasakys |
| Švelnus sutarties patikslinimas | prisidėdavo prie radinio ėjimo | išjungtas; patikslinimas — atskiras variklio sakinys | identifikacija baigiama prieš radinį |
| Nėra PLAN GOAL | modelis pats sugalvodavo klausimą („ar visame bute?") | „OPEN QUESTION — still waiting for: „…“" arba „NO QUESTION of your own" | kliento „taip" buvo įrašytas kaip atsakymas į variklio klausimą, kurio niekas neuždavė |

Nauja variklio frazė: `identification.name_confirm` — „Atsiprašau, noriu įsitikinti — ar teisingai
išgirdau, jūsų vardas {name}?" (vardas — tas, kurį pasakė klientas).

### Laikino interneto pasiūlymas — abu keliai (2026-10-14, Andrius pritarė)

Frazė `modules.offer_bridge.question` (variklio žodžiai, modelis gali tik sutrumpinti):

| Buvo | Dabar | Kodėl |
|---|---|---|
| „Routeris tikėtinai sugedęs — jį reikės pakeisti. Kol kas galiu laikinai paleisti internetą į vieną įrenginį: ar turite kompiuterį, kurį galėtume pajungti?" | „Routeris greičiausiai sugedęs — jį reikės pakeisti, gedimą perduosime meistrui. Kol jis atvyks, galiu laikinai paleisti internetą į kompiuterį. Ar turite kompiuterį?" | Andrius: išvada iš karto ir abu keliai — meistras bus bet kuriuo atveju, laikinas internetas tik pasiūlymas. Be „užregistruosiu" — pažadą sako variklis |

Kortelė: „THE STEP WAITS" nebeslepia naujo, dar nepasakyto žingsnio (gyvai pasiūlymas nebuvo
pasakytas, modelis sugalvojo „patikrinkite kitą rozetę").

### 6b Suvokimo LLM tik ten, kur jo reikia (2026-10-15, Andrius pritarė)

**Kodėl:** suvokimo LLM buvo kviečiamas 221 ėjime iš 255 (eval), 123 iš jų — 1–3 žodžių
sakiniai, kuriuos fazės skaitytuvas jau perskaito („Bet kada" modelis net perskaitė blogiau —
„other").

**Kas pakeista** (`perceive/perception.py` `_engine_read`; `limits.fast_read_max_words` 8 → 6):

| Fazė | Variklio skaitytuvas | Pavyzdžiai |
|---|---|---|
| Tiketas | telefono / valandų skaitytuvai | „Tiks", „860012345", „Bet kada" |
| Pasisveikinimas | problemos raktiniai žodžiai | „Labas, neveikia internetas" |
| Identifikacija | identifikacijos žingsniai | „Petras, nuomininkas" |
| Pabaiga | tik padėka / atsisveikinimas | „Aišku, ačiū" |
| Tyrimas | žingsnio skaitytuvas (riba 3 → 6) | „Vis tiek nedega" |

LLM lieka: klausimui, „nesupratau", >6 žodžių, neperskaitytam sakiniui, „Ne, ne šis" kontaktų
klausime.

**Rezultatas (eval ×3, `logs/eval_6b.json` prieš `logs/eval_call1014b.json`):**

| | Prieš | Po |
|---|---|---|
| Suvokimo kvietimai | 690 | **240 (−65 %)** |
| Suvokimo vėlavimas med / p90 | 550 / 815 ms | 514 / 657 ms |
| Stabilūs scenarijai | 47/48 | 46/48 |
| Nestabilūs | X_dhcp_silent | X_dhcp_silent, I2 (adreso ėjimas, suvokimas ten nekviečiamas — ne 6b) |

Kiekvienas praleistas kvietimas — ~0,5 s greičiau iki pirmo garso tame ėjime.

---

### T01 Tiketo kontaktai tik iš kliento žodžių (2026-11-26, Andrius pritarė: S1=B)

**Kodėl:** projekto peržiūra P0-1 — `ticket_reader` perskaitytas telefonas ir laikas buvo
įrašomi į tiketą nelyginant su tuo, ką klientas pasakė; kitą numerį klientas išgirsdavo tik po
registracijos.

**Kas pakeista** (`decide/rules/ticket.py`, promptai nekeisti):

| | Prieš | Po |
|---|---|---|
| Telefonas iš `ticket_reader` | ≥ 6 skaitmenys → į tiketą | tik jei skaitmenys yra kliento frazėje (taip pat po `normalize_numbers`) |
| Numeris ≠ caller ID | įrašomas iškart | perklausiamas: „Užrašiau {phone} — ar teisingai?" |
| „Ne" į perklausimą | — | „Gerai — pasakykite numerį dar kartą, skaitmenimis." |
| Laikas | `ticket_reader` reikšmė | konkretus laikas iš `hours_words(kliento frazė)` laimi; „bet kada“ / dienos dalį gali patikslinti reikšmė, sudaryta iš kliento žodžių (skaičiai ir žodžių kamienai frazėje) |

**Naujos frazės** (`locales/lt/phrases.yaml`, `identification.`): `ticket_phone_confirm`,
`ticket_phone_reask`. Abi skriptinės (ne narratoriui): pakartojime tikslumas svarbiau už stilių.

**Matavimas:** eval `--only` su tiketo dialogu — rezultatas užduoties faile
`docs/tasks/T01-tiketo-kontaktu-grounding.md`.

---

### T04 Numeris po registracijos tik perklausus (2026-11-27, Andrius pritarė planui)

**Kodėl:** T01 peržiūros radinys — po „Užregistravau“ bet kokia frazė su ≥ 6 skaitmenimis iškart
keitė tiketo kontaktą ir pridėdavo pastabą be perklausimo.

**Kas pakeista** (`decide/rules/closing.py`, promptai nekeisti):

| | Prieš | Po |
|---|---|---|
| Kitas numeris po registracijos | iškart `contact_phone` + pastaba | „Užrašiau {phone} — ar teisingai?“ (T01 frazė); į tiketą tik po „taip“ |
| „Ne“ į perklausimą | — | „Gerai — pasakykite numerį dar kartą, skaitmenimis.“ (T01 frazė) |
| Numeris = esamas kontaktas / caller ID | pastaba vis tiek | jokios pastabos, „Užsirašiau — skambinsime numeriu {phone}.“ |
| Atsisveikinimas / ragelis per perklausimą | — | pastaba „nepatvirtintas“, kontaktas nekeičiamas |

**Naujos ištariamos frazės:** nėra. **Tiketo pastabų tekstai** perkelti iš kodo į
`locales/lt/phrases.yaml`: `ticket.details.phone_amend` („Skambinti kitu numeriu: {phone}“, kaip
buvo) ir naujas `ticket.details.phone_amend_unconfirmed` („Klientas paminėjo kitą numerį
(nepatvirtintas): {phone}“) — jį skaito meistras, ne klientas.

**Peržiūros pataisos** (`/code-review high`, Andrius pritarė 1–3):
- Narratoriaus kortelė (`speak/context_card.py` `_ticket_dialogue`): kai klientas per perklausimą
  paklausia, kortelė liepia po atsakymo pakartoti **perklausimą** „Užrašiau {phone} — ar teisingai?“
  (kontaktų dialoge anksčiau – „Ar tiks numeris, iš kurio skambinate?“). Po registracijos – nauja
  eilutė `NUMBER READ-BACK: …`; `_open_question` jos nebeperrašo „NO QUESTION of your own“.
- Variklio sargas: jei atsakymas į klausimą perklausimo nepakartojo (numerio nėra paskutinėje
  agento frazėje), kitas „taip / ne / neaiškus“ nelaikomas atsakymu – perklausimas kartojamas skriptu.
- Tiketo pastaba „nepatvirtintas“ žymima `[NEPATVIRTINTA]` (CRM `NOTE_KINDS.unconfirmed`), ne
  `[PATIKSLINTA]`.

**Matavimas:** eval `--only` scenarijai su registracija — užduoties faile
`docs/tasks/T04-numeris-po-registracijos.md`.

### T06 Trumpesnė skolos ginčo frazė (2026-11-28, Andrius pritarė)

**Kas:** `identification.debt_offer_claim` (`locales/lt/phrases.yaml`), tik frazės galas po `{seen}`.

| | Prieš | Po |
|---|---|---|
| Tekstas | „Ačiū. {seen} Jūsų nurodyto mokėjimo ({claim}) sistemoje nematau. Galiu perduoti jūsų klausimą atsakingam asmeniui — jis paieškos mokėjimo pagal šiuos duomenis ir jums paskambins. Ar registruoti?“ | „Ačiū. {seen} Jūsų mokėjimo ({claim}) sistemoje nematau. Atsakingas asmuo jį paieškos ir jums paskambins — ar registruoti?“ |
| Ilgis R4 scenarijuje | 301 simb. (> 280, `reply_len` krenta 3/3) | 228 simb. |

**Kodėl:** balse ilga frazė vargina, o eval R4 krito kiekvieną kartą. Prasmė ta pati: mokėjimo
nematau, atsakingas asmuo jo ieškos ir paskambins, klausimas „ar registruoti?“.

**Matavimas:** eval `--only R4_debt_dispute_request --runs 3` — užduoties faile
`docs/tasks/T06-trumpas-taip-ir-eval.md`.
### T07 Faktų konflikto klausimas be vidinių reikšmių (2026-11-28, Andrius pritarė planui)

**Kodėl:** gyvas skambutis 2026-11-27 (skolos ginčas) — agentas pasakė „Norėčiau patikslinti dėl
„restored“: pirmiau supratau „neturite“, o dabar — „paid“.“ Analitikas „Mokėjau“ priskyrė faktui
`restored` su reikšme, kurios tas faktas neturi; frazė sakė rakto pavadinimą ir žalią reikšmę, o
klausimas du kartus perėmė skolos dialogo eilę (taip pat „Registruokit“).

**Kas pakeista** (promptai nekeisti):

| | Prieš | Po |
|---|---|---|
| `identification.evidence_conflict` | „…dėl „{topic}“: pirmiau supratau „{a}“, o dabar — „{b}“…“ (`gloss_label`/`gloss_value`, atsarginis — raktas/reikšmė) | „Norėčiau patikslinti: pirmiau supratau, kad {a}, o dabar — kad {b}. Kaip yra iš tiesų?“ — {a}/{b} tik paruošti `evidence.said_back` sakiniai |
| Reikšmė be LT sakinio | sakoma žalia | klausimas nesakomas, konfliktas išsprendžiamas tyliai (lieka naujausias kliento žodis) |
| Atviras kito variklio klausimas (`safety`/`ident`/`inform`/`ticket`, skolos dialogas) | konfliktas perima eilę | konfliktas atmetamas, eilę gauna laukiamas atsakymas |
| Analitiko `contradiction` signalas | priimamas bet koks | atmetamas, jei reikšmės nėra fakto kataloge, ji sutampa su esama arba raktas šiame skambutyje jau išspręstas |

**Matavimas:** testai `tests/understanding/test_evidence_conflict.py`; eval `R4c_debt_dispute_bare_paid` (`--only`).

### T09 Identifikacijos fazė su tikslu: skaitytuvas ir žingsnio skill'as (2026-12-01, Andrius pritarė)

**Kodėl:** gyvas skambutis 2026-11-30 (#105–#107): identifikaciją vedė LLM be tikslo
(`identification.free_reply`) — klausė lempučių, „Ar mane girdite?“, kortelėje buvo RAG. D-23:
variklis renkasi žingsnį, LLM jį tik suformuluoja; kai taisyklės kliento žodžių neperskaito,
LLM duoda signalą, kurį variklis tikrina (skyrius „Kur LLM padeda varikliui suprasti“, 1, 2, 4, 6).
Abu veikia tik su `PHASE_OWNED=identify`; senas kelias ir `ask_identity.md` nekeisti.

**Kas pakeista:**

| | Prieš | Po |
|---|---|---|
| `prompts/sensors/ident_reader.md` (naujas, rolė `ident_reader`, `PERCEPTION_MODEL`, t=0, ≤200 tok.) | — | JSON: adreso dalys su citata ir pasitikėjimu, atsakymo rūšis, vardas. Kviečiamas tik kai taisyklės neperskaitė nieko (≥2 žodžiai); dalis be kliento žodžių ar < `ident_reader_min_confidence` (0,6) atmetama; dalis — tik „išgirsta“, tikrinama registre ir patvirtinama su klientu; „atsisveikinimas“ iš modelio nepriimamas. Išjungiamas `IDENT_READER=off` (testuose išjungtas) |
| `prompts/skills/identify_step.md` (naujas) + `locales/lt/examples/skill_identify_step.md` | `identify.*` ėjimai — `ask_identity` | kortelėje ADRESAS / TIKSLAS / SAY; užduoti tik SAY klausimą savais žodžiais, nieko kito (gedimas, įranga, vardas, „Ar mane girdite?“), į kliento klausimą — vienas sakinys, kodėl reikia adreso |
| Kortelė identifikacijos metu | visos sekcijos, RAG (`_kb_answer`) | tik ADRESAS / TIKSLAS / SAY; `_kb_answer` iki identifikacijos tuščias |
| Atsakymo patikra | — | `step_check.off_goal`: atsakyme `ident_offgoal_words` → sakomi variklio žodžiai |

**Matavimas:** testai `tests/identification/test_phase_owned.py`, `test_phase_owned_card.py`,
`tests/understanding/test_live_1130.py`; eval su `PHASE_OWNED=identify` — visas (ne blogiau 147/153)
ir `--only I9_ginkunai_narrowing`, `--only I10_address_in_first_sentence` (paleidžia Andrius).
### T08 Whisper prompt'as be agento sakinių (2026-12-01, Andrius pritarė planui)

**Kodėl:** gyvi skambučiai 2026-11-30 (telefono linija) — į Whisper prompt'ą ėjo `Klausimas: ` ir **visas** agento
atsakymas. Tyloje / triukšme Whisper išrašo prompt'ą: 0,3 s triukšmo tapo „Paskutinis mokėjimas gautas birželio 5 d.…“
kaip kliento žodžiai (pateko į tiketą), o žymė „Klausimas:“ — atskiru ėjimu „Klausimas.“.

**Kas pakeista** (LLM promptai nekeisti; tai ASR prompt'as, `adapters/asr/lt_text.py`):

| | Prieš | Po |
|---|---|---|
| Dialogo dalis prompt'e | `Klausimas: <visas agento atsakymas> Vardas: X` | `prompt_words`: vardas + paskutinio klausiamojo sakinio žodžiai (≥ 4 raidės, be skaitmenų) sąrašu, be žymių |
| „Taip / Ne“ | — | sąmoningai nededami: nukopijuotas „Taip“ atsakytų į neatsakytą klausimą |
| Domeno tekstas (`DOMAIN_PROMPT_LT`) | — | nepakeistas |

**Matavimas:** testai `tests/voice/test_voice_input_integrity.py`, `test_asr_biasing.py`; eval `D8d`, `D8e`, `R4`
`--voice --runs 3`; gyvai S2 ir S4.

### T19 Vienas identifikacijos kelias: kortelė be senojo kelio dalių (2026-12-07, Andrius pritarė planui)

**Kodėl:** identifikaciją visada veda fazė (D-23); senasis kelias ir vėliava `PHASE_OWNED` ištrinti.
Kortelės dalys, kurias pildė tik senasis kelias, nebepasiekiamos; tai, kas buvo tik su vėliava, tampa visada.

**Kas pakeista** (`speak/context_card.py`; promptų failai nekeisti):

| | Prieš | Po |
|---|---|---|
| `_kb_answer` iki identifikacijos | tuščias tik su `PHASE_OWNED=identify` | tuščias visada |
| `_identification_notes` | `address_confirm_note` (senojo kelio „adresas nepatvirtintas / atsakymas neaiškus“) | nėra (lauko nebėra) |
| `_goal_identification` | `address_offer` ir adreso klausimo direktyvos, „klientas jau pasakė, kada dingo“ pastaba | tik problemos vartų direktyva; fazės žingsniai turi savo direktyvas |

**Matavimas:** testai (pilnas suite); eval `I*` ir `S*` `--runs 3` šakos kodu (paleidžia Andrius), lyginama su M3 identify.

### T20 Supratimo sluoksnio skaitytuvas (2026-12-07, Andrius pritarė juodraščiui)

**Kodėl:** bilieto kontaktų atsakymą skaitė trys keliai su skirtinga išvesties forma (fast_read
`_ticket_read`, merged `understand` `ticket` sekcija, atsarginis `understand_ticket`), o `decide/`
dar kartą skaitė tekstą (T01, T04, T11, ROADMAP E6). D-29: klausimas deklaruoja `Expectation`,
sluoksnis grąžina `Reading`; LLM yra vienas, su uždaru rūšių sąrašu, o validatorius jo skaitymą
tikrina pagal kliento žodžius. Veikia tik su `UNDERSTANDING=layer`; senas kelias ir
`ticket_reader*.md` nekeisti (trinami N4).

**Kas pakeista:**

| | Prieš | Po |
|---|---|---|
| `prompts/sensors/reader.md` (naujas, rolė `reader`, `PERCEPTION_MODEL`, t=0, ≤ `reader_max_tokens` 200) | — | JSON: `kind` (8 `AnswerKind`), `value`, `quote` (kliento žodžiai), `confidence`, `side_facts` (tik iš fakto katalogo, su citata). Klausimo tekstas, laukiamo atsakymo aprašas (`prompts/sensors/reader/<question_id>.md`), atsisakymų rūšys ir leidžiami faktai įstatomi iš `Expectation` |
| Užklausos formatas | json_object | numatyta json_object + Pydantic; `READER_RESPONSE_FORMAT=json_schema` siunčia schemą iš `Expectation` (`scripts/reader_probe.py` parodo, ar tiekėjas ją priima) |
| Kviečiama | kontaktų ėjime merged perception (+ kartais `understand_ticket`) | vienas `reader` kvietimas, tik kai taisyklės atsakymo neperskaitė tvirtai; jis pakeičia merged perception kvietimą (faktai ne savo eilėje – `side_facts`) |
| Validatorius | — | citata tekste (taip / ne / reikšmė / atsisakymas / atsisveikinimas); telefonas ir laikas – iš kliento žodžių; `choices`; LLM rūšis iš `irreversible` → patikslinimas; `confidence` < `reader_min_confidence` (0,5) → patikslinimas |

**Matavimas:** testai `tests/understanding_layer/` (matrica, E6, auksinio rinkinio taisyklių dalis);
auksinis rinkinys `run.py --reading` (legacy prieš layer pagal `AnswerKind`); eval bilieto
scenarijai `--understanding legacy` ir `layer`, `--runs 3`, ir `latency_report.py` (paleidžia
Andrius iš pagrindinio checkout'o).

### T21 Identifikacija per supratimo sluoksnį (2026-12-08, Andrius pritarė juodraščiams)

**Kodėl:** identifikacijos atsakymą skaitė `understand_identity` (`ident_reader.md`) su savo
išvesties forma, o `decide/` dar kartą skaitė tekstą. Skambutis 20261207-144218 parodė, kad modelio
„ne“ buvo priimamas kaip skambintojo („Ai taip, … nes skambina“), o pabaiga sakė netiesą („Nei
adreso, nei abonento kodo rasti negaliu“, nors kodas buvo rastas). D-29: identifikacijos klausimai
skaitomi tuo pačiu `reader`, D-23: taip / ne patvirtinimui – tik skambintojo žodis. Promptai veikia
tik su `UNDERSTANDING=layer`; `ident_reader.md` – tik legacy (trinamas N4).

**Kas pakeista:**

| | Prieš | Po |
|---|---|---|
| `prompts/sensors/reader/ident_confirm.md`, `ident_choice.md`, `ident_part.md`, `ident_code.md`, `ident_again.md`, `ident_city_unserved.md`, `name_confirm.md` (nauji) | — | laukiamo atsakymo aprašas kiekvienai identifikacijos klausimų šeimai; `parts` (city, street, house, apartment, account_code, name) – kiekviena su kliento citata |
| `reader` schema | be `parts` | `parts` masyvas, tik kai klausimas jų laukia (`Expectation.parts`); bilieto klausimų promptas ir schema nekeisti |
| Kviečiama identifikacijoje | `ident_reader`, kai taisyklės nieko neperskaitė | vienas `reader`, kai taisyklės neužtikrintos; patvirtinimo klausimui ilgesniam nei `fast_read_max_words` atsakymui modelis paklausiamas ir prieštaraujantis „taip“ / „ne“ → perklausiama |
| Frazės (`phrases.yaml`, abu keliai) | „Išgirdau kodą {code}. Radau adresą — ar skambinate dėl {address}?“; „Nei adreso, nei abonento kodo rasti negaliu…“ | `account_code_echo_offer` „… Pagal jį radau adresą {address} — ar paslauga neveikia šiuo adresu?“, `code_offer_2`, `ask_service_address`, `more_info`, `found_neither` / `found_no_address` / `found_code_declined`, `give_up_nothing_found(_no_number)` su `{found}` ir „Pagalbą teikiame tik mūsų abonentams“, `confirm_missing` „{said} — o {missing}, ar teisingai?“ |

**Matavimas:** testai `tests/understanding_layer/` (identifikacijos matrica, simetrija, pakartotas
adresas, auksinio rinkinio taisyklių dalis); auksinis rinkinys `run.py --reading`; eval `I*`/`S*`
`--understanding legacy` ir `layer`, `--runs 3`, ir `latency_report.py` (paleidžia Andrius iš
pagrindinio checkout'o).

### T24 Bilieto atšaukimo patvirtinimas: sutikimas registruoti – reikšmė (2026-12-09, Andrius pritarė planui)

**Kodėl:** golden R40 / R41 („Ne, registruokite“, „Registruokite“ į „Registruoti, ar tikrai
nereikia?“) modelis grąžina `yes` su `register`, o laukiama `value register`. Handleris tas pats
(`_resume`), bet „Ne, registruokite“ gali būti perskaitytas kaip `no` → nereikalingas perklausimas.
Kvietimų skaičius nesikeičia.

**Kas pakeista:**

| | Prieš | Po |
|---|---|---|
| `prompts/sensors/reader/ticket_cancel_confirm.md` | value "register" / "cancel" be pavyzdžių | + „Agreeing to register („Registruokite“, „Ne, registruokite“ – the „ne“ answers „ar tikrai nereikia?“) is value "register", not yes or no.“ |

**Matavimas:** golden `run.py --reading` (R40, R41) ir eval `--runs 3` (paleidžia Andrius).

### T33 Legacy skaitytuvų promptai pašalinti (2026-12-14, Andrius pritarė planui)

**Kodėl:** N4a ištrynė legacy skaitymo kelią ir `UNDERSTANDING` jungiklį. `sensors/ticket_reader.md`
(`understand_ticket`) ir `sensors/ident_reader.md` (`understand_identity`) kvietė tik tas kelias;
po N4a jų niekas neįkelia. Turinys nekeistas, failai pašalinti; jokio veikiančio prompto tai neliečia.

| | Prieš | Po |
|---|---|---|
| `prompts/sensors/ticket_reader.md` | legacy kontaktų skaitytuvo sistema | pašalinta |
| `prompts/sensors/ident_reader.md` | legacy identifikacijos skaitytuvas | pašalinta |
| `prompts/sensors/ticket_reader_phone.md`, `ticket_reader_hours.md` | sujungtas suvokimas | lieka nepakeisti |

**Matavimas:** kvietimų skaičius layer kelyje nesikeičia (jie ten nebuvo kviečiami); eval – T33 patikra.

### T32 Pasakojimas iš Case: atmesta kryptis prieš naują išvadą (2026-12-16, Andrius pritarė planui)

**Kodėl:** sutarties §2.5 – kai kortelė atmetama ir imama kita, klientas turi išgirsti, ką atmetėme
(„Tai nepadėjo, vadinasi, bėda ne pakibusiame routeryje.“). Sakinį sudeda variklis iš atmestos
kortelės (`verdict.<gedimas>.not`); kortelė modeliui jį perduoda kaip citatą. Kvietimų skaičius
nesikeičia, promptų failai nekeisti.

**Kas pakeista** (`speak/context_card.py` `_goal_recap_and_findings`):

| | Prieš | Po |
|---|---|---|
| išvados eilutė | „together we established — {faktai}. Conclusion: {isvada}.“ visada | tuščios dalys praleidžiamos (linijos išvada be kortelės neturi `isvada`) |
| atmesta kryptis | – | „SAY FIRST, in one short sentence: „{anksciau}“ — what we ruled out; then the new direction and why.“ |
| atidėta išvada (kito ėjimo atsakyme) | „{faktai} — {isvada}“ | prieš ją „{anksciau}“ citata |

**Matavimas:** eval `--runs 3` (paleidžia Andrius).

### T41 Skolos faktai kortelėje tik juos pasakius (2026-12-21, Andrius pritarė planui)

**Kodėl:** sutarties K11 – sumą ir paskutinį mokėjimą klientas išgirsta tik paklausęs. Kortelė juos
modeliui davė visada, tad jis galėjo juos pasakyti ar supainioti pats. Skaičius sako variklis
(`inform.billing_suspended.amount`, `last_payment`), o kortelėje jie atsiranda tik po to
(`closing.debt_told`). Kvietimų skaičius nedidėja: „Kiek skolingas?“ ir „Kada paskutinį kartą
mokėjau?“ po žinios atsako variklis, ne modelis.

**Kas pakeista:**

| | Prieš | Po |
|---|---|---|
| `speak/context_card.py` `_debt_facts` | skola, mėnesiai, paskutinis mokėjimas visada; „Send them to customer service ONLY for invoice disputes or a breakdown“ | „the service is limited because the bills for {mėnesiai} are unpaid… The caller was told: {tik pasakyti skaičiai}. The sum and the last payment date are not on this card until the caller has been told them: never guess them. Never offer to connect them to any department.“ |
| `examples/skill_inform_news.md` | skolos pavyzdys su suma | „Patikrinau: paslauga apribota, nes neapmokėtos dviejų mėnesių sąskaitos. Apmokėjus ryšys atsistato automatiškai. Ar dar kuo padėti?“ |

**Matavimas:** eval skolos scenarijai `S8_billing*`, `R4*` (paleidžia Andrius).

### T39 Nauji žingsnio atsakymų aprašai supratimo modeliui (2026-12-22, Andrius pritarė)

**Kodėl:** T39 tilto pasiūlymą padalijo į du klausimus (#144), o kitą rozetę padarė atskiru žingsniu
(#155). Supratimo kvietimas (`perceive/understand`) gauna žingsnio atsakymų etiketes su aprašais
iš `knowledge/detectors.yaml` → `detector.*`. Naujiems skaitytuvams aprašų nebuvo, ir modelis būtų
matęs tik plikas etiketes („yes“, „refused“). Kvietimų skaičius nesikeičia, promptų failai nekeisti.

**Kas pakeista** (`locales/lt/phrases.yaml` `detector.*`, `knowledge/detectors.yaml`):

| Skaitytuvas | Etiketė | Aprašas |
|---|---|---|
| `bridge_have` („Ar turite kompiuterį?“) | yes | „turi kompiuterį ar nešiojamą, kurį galima pajungti laidu (tai atsakymas apie turėjimą, ne sutikimas)“ |
| | no | „neturi kompiuterio ('neturiu', 'tik telefonas')“ |
| | refused | „atsisako laikino interneto ('nenoriu') arba prašo iš karto registruoti gedimą / meistrą“ |
| `other_socket` („Pabandykite kitą rozetę. Ar tada užsidega bent viena lemputė?“) | yes | „įkišus laidą į kitą rozetę užsidegė bent viena lemputė“ |
| | no | „ir kitoje rozetėje lemputės nedega“ |

`bridge_consent` aprašai nepakeisti; dabar juos mato tik sutikimo klausimas.

**Matavimas:** eval „miręs routeris“ (tiltas) – paleidžia Andrius šakos kodui.

### T40 Išvadą sako variklis; „nesupratau“ tik be progreso (2026-12-23, Andrius pritarė planui)

**Kodėl:** Aldonos skambutyje (#148, #138) išvada „ką patikrinau + ką manau“ buvo palikta modeliui toje pačioje
kortelėje su „PLAN GOAL — … Nothing else in this reply“ ir „DID NOT UNDERSTAND“; modelis išvadą praleido, o
po rezultato paklausė „Ar teisingai supratau jūsų atsakymą?“. Sprendimas S1: išvadą sako variklio frazė.

**Kas pakeista** (`speak/context_card.py`, `dialogue.py`, `execute/say.py`):

| | Prieš | Po |
|---|---|---|
| Išvada (kortelė su `explain.told`, linijos išvada) | „PLAN GOAL — FINDINGS MOMENT: … together we established — … Conclusion: …“ arba „OPEN THE REPLY WITH THIS …“ | variklis ištaria `verdict.<gedimas>.told` / `case.line_told` pirmas; kortelėje išvados direktyvos nebėra, modelis mato „YOU HAVE JUST SAID …“ |
| „YOU HAVE JUST SAID“ eilutė | „(the caller missed it earlier, the engine said it again)“ | „(the engine's own words, heard by the caller already)“ – ji dabar ir išvadai, ir veiksmo žodžiams |
| „DID NOT UNDERSTAND“ / „STUCK“ / „SILENCE“ (stuck skaitiklis) | pagal praeito ėjimo skaitiklį, net jei šis ėjimas jau pajudėjo | nededama, kai šis ėjimas pajudino pokalbį (`progress_key` pasikeitė) |

Išvada be variklio žodžių (prielaida, kurią reikia pasakyti garsiai; kortelė be `told`) – kaip anksčiau, per modelį.

**Matavimas:** eval Wi-Fi (`S9*`), miręs routeris (`S4*`), K10 (`S9d`) – paleidžia Andrius šakos kodui.

### T45 Suvokimas skaito sakinio dalis (D-32)

**Kodėl:** T44 išmatavo, kad vieno būsenos žodžio formatas pameta dalį sakinio (40 % ėjimų perskaityta viskas, dalių
formatu 64 %). Andrius pritarė T45 planui.

**Kas pakeista:**

| | Prieš | Po |
|---|---|---|
| Suvokimo promptas | tekstas `perceive/understand.py` (tipas, faktai, žingsnio būsena) | `prompts/sensors/turn_parts.md` – sakinio dalys; tekstas perkeltas iš T44 matavimo **be pakeitimų** |
| Atsakymo riba | `perception_max_tokens: 200` | `parts_max_tokens: 400` (tiek matuota T44: penkios dalys netelpa į 200) |
| Senas skaitymas | – | lieka su `TURN_READING=status`, nepakeistas; ištrina T48 |

**Matavimas:** abu skaitymai toje pačioje sesijoje (70 T43 ėjimų × 3) ir eval ×2 – paleidžia Andrius šakos kodui.

**Neaiškus rezultatas** (`neaiskus_rezultatas`; Andrius patvirtino tekstus). Kodėl: klientas sakė „lyg ir veikia“, o
modeliui buvo liepiama pasakyti „it does not work for them“.

| Kur | Prieš | Po |
|---|---|---|
| išvada prieš registraciją (`speak/context_card.py`) | „that the line shows it working but it does not work for them, so you are registering it for a colleague …“ | „that it stayed unclear whether the internet now works normally for them, so you are registering it for a colleague who will review it and call back — do NOT say it does not work, do NOT promise a technician“ |
| kontaktų įvadas, `case.escalate` tikslas | tas pats „does not work for them“ | ta pati nauja mintis |

Kitoms priežastims tekstai nepakeisti. Suvokimo promptas nepakeistas.

### T49 Kolegos peržiūra vietoj meistro (2026-12-30)

**Kodėl:** kai lieka neaišku, ką daryti vietoje, registruojama kolegai peržiūrėti, o promptas ir kortelė kalbėjo tik
apie meistrą. Andrius patvirtino tekstus.

| Kur | Prieš | Po |
|---|---|---|
| `prompts/skills/sum_up.md`, įvadas | „a technician is being registered“ | „the engine is registering it: for a technician or for a colleague's review — the card says which“ |
| ten pat, trys sakiniai | „that you are registering a technician“ | „who it is registered for: a technician, or a colleague who will call back“ |
| kortelė, peržiūros priežastys (`ticket_types.review_goal`) | atskiri angliški tekstai `neaiskus_rezultatas` ir „line shows it working“ | viena forma: patvirtinta priežasties frazė + „a colleague reviews it and calls back; do NOT promise a technician, a visit or a time“ (`neaiskus_rezultatas` dar „do NOT say it does not work“) |
| kortelė, „WHY A TECHNICIAN“ | nededama tik perskambinimo kortelei | nededama jokiai peržiūros priežasčiai |

Ko kolegai paklausti ir ko trūko, į kortelę nepatenka.

Trečio sakinio tarpinis variantas „what is being registered, exactly as the card says“ pakeistas (Andrius patvirtino): eval ant
`9bdc1b1` `X_dhcp_silent` išvadoje pakartojo kortelės „neprašo adreso“. Spėjimas, kad modelis tai suprato kaip raginimą
kartoti visą kortelę, nepasitvirtino: po pataisos praeina 3/5, o `develop` su senu tekstu – 1/5. Frazė ateina iš kortelės.

**Matavimas:** pilnas eval ant `1cf332f` – 53/56, kaip `develop`.

### T48 Neaiškaus atsakymo sakinį sako variklis (2026-12-30)

**Kodėl:** modelis tą patį klausimą formuluodavo iš naujo ir kartodavosi. Andrius patvirtino planą (S6) ir tekstus.

| Kur | Prieš | Po |
|---|---|---|
| kortelė, „ANSWER WAS NOT CLEAR…“ (`_unclear_case_answer`) | modelis pats perklausia dviem pasirinkimais | blokas ištrintas; sakomas rašytas `case.clarify.*` tekstas |
| kortelė, paskutinis bandymas (`_one_more_chance`) | ir neaiškiems atsakymams, ir tylai | tik tylai |

Suvokimo promptas nepakeistas. **Matavimas:** žr. T48 „Rezultatas“.

### T48, antras PR: senas skaitymas ištrintas, laikino interneto sutikimas (2026-12-30)

**Kodėl:** nuo T45 agentas sakinį skaito dalimis, senas skaitymas liko tik palyginimui. Luko skambutyje „Turiu.“ (yra
kompiuteris) užskaitytas kaip sutikimas laikinam internetui. Andrius patvirtino planą ir klausimo tekstą.

| Kur | Prieš | Po |
|---|---|---|
| `prompts/sensors/`: `perception.md`, `perception_step.md`, `problem_in_perception.md`, `ticket_reader_hours.md`, `ticket_reader_phone.md` | seno skaitymo promptai (`TURN_READING=status`) | ištrinti kartu su jungikliu; `turn_parts.md` ir `knowledge_route.md` nepakeisti |
| `knowledge/limits.yaml` | `perception_max_tokens`, `understand_facts_min_confidence` | ištrintos: jas naudojo tik senas skaitymas |
| skaitytuvui rodomas `bridge_consent` „taip“ aprašymas (`phrases.yaml`) | „sutinka pabandyti laikiną internetą IR turi kompiuterį, kurį galima pajungti laidu“ | „sutinka pabandyti laikiną internetą (vien „turiu kompiuterį“ dar nėra sutikimas)“ |

**Matavimas:** žr. T48 „Rezultatas“.

### T46 Nepavykusi registracija kortelėje (2026-12-31)

**Kodėl:** nepavykus sukurti tiketo, modelis matė „CASE CLOSED (reason: declined)“, lyg klientas būtų atsisakęs, todėl į
„Kas man paskambins?“ galėjo atsakyti netiesą. Radinys iš `/code-review`: Andrius pritarė pataisai, tekstas jam parodytas po jos.

| Kur | Prieš | Po |
|---|---|---|
| kortelė, pokalbio pabaiga (`_case_closing`) | „CASE CLOSED (reason: declined)“ | „CASE CLOSED (reason: registration failed)“ ir „NOT REGISTERED: …“: sistema neatsakė, klientui tai pasakyta, kolega paskambins nurodytu numeriu (be numerio – klientas skambina vėliau); nesakyti, kad užregistruota, nesiūlyti registruoti, nežadėti laiko |

**Matavimas:** žr. T46 „Rezultatas“.
