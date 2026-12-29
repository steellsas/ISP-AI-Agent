# T44 – Kaip agentas supranta sakinį: matavimas ir skaitymo formatas
Būsena: vykdoma · Šaka: claude/turn-reading-t44-5146de · ROADMAP: E8 · Agento elgsena nekeičiama · Sutarties eilutės: 2.1, 2.4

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
- [ ] ėjimai pažymėti ir Andriaus patvirtinti;
- [ ] visi variantai išmatuoti, rezultatų lentelė šiame faile;
- [ ] klaidos suskirstytos pagal priežastį;
- [ ] D-32 projektas aptartas ir Andriaus patvirtintas arba atmestas;
- [ ] testai ir ruff žali, `/code-review high` padarytas.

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

## Rezultatas
**Ribos pasiektos ne visos (2026-12-29); kryptis – S14.** Galutinis matavimas: T43, 70 ėjimų, gemma, po 3 kartus,
promptas ir vertinimas iš `4c55d27`, 0,41 USD.

| Matas | Dabartinis | Naujas | Riba | |
|---|---|---|---|---|
| Visos dalys suprastos | 40 % | 67 % | ≥ 85 % | nepasiekta |
| Skirtumas | | +28 punktai | ≥ +15 | pasiekta |
| Apversta prasmė per kartą (ėjimai) | 10, 9, 9 | 4, 5, 5 | 0 | nepasiekta |
| Išgalvotos dalys per kartą | 15, 16, 16 | 2, 4, 5 | ne daugiau nei dabar | pasiekta |
| Perteklinės dalys per kartą (žodžiai tikri, žymėse tokios prasmės nėra) | 22, 20, 21 | 37, 36, 38 | ribos nėra | daugiau |
| Delsos mediana (p90) | 890 ms (1504) | 943 ms (1847) | ≤ +200 ms | pasiekta |
| Kaina už ėjimą | 0,00086 USD | 0,00108 USD | sprendžia Andrius | +25 % |

Pagal 3 kartų daugumą naujas geresnis 22 ėjimuose, blogesnis 2 (t43-3-11, t43-5-14). Vien rūšis teisinga: 66 % ir 90 %.
T37, pagal kurį promptas derintas, buvo 87 %, tad dalis to balo yra prisitaikymas prie T37 sakinių.

**Kodėl T43 skambučiuose agentas reagavo blogai (41 ėjimas; dabartinio formato skaitymas):**

| Priežastis | Ėjimų | Naujas formatas perskaito teisingai |
|---|---|---|
| variklis: perskaityta gerai, reakcija bloga | 14 | 13 (reakcijos tai nepakeičia) |
| modelis: buvo kur užrašyti, bet neužrašė ar suklydo | 14 | 6 |
| formatas: nėra kur užrašyti | 11 | 5 |
| atpažinimas | 2 | 2 (teisingai pasako „neaišku“) |

**Teiginys „12 iš 15“** (skambučiai 3, 4, 5, 7, 8): kryptis teisinga, skaičiai kiti. Klaidingų ėjimų ten 31, `understood` įrašytas 26.
Vertinant ranka, jis teisingas 18, iš dalies teisingas 3, klaidingas 5. Iš tų 18 kaltas variklis 10, modelis 6, formatas tik 2.

**Naujo formato klaidos T43 (23 ėjimai pagal daugumą; grupuota ranka):**
- 9 – laisvam faktui parinktas netinkamas katalogo raktas („Mhm, matau“ → `device_ready=yes`, „laidinis telefonas“ → `device_os=generic`);
- 14 – praleista ar sulieta dalis, ne ta rūšis, neteisingai suprastas iškraipytas žodis.

**Apverstos prasmės (visuose 3 kartuose):** t43-4-10 „dega… ai ne, čia televizorius“ ir t43-6-07 „Taip, palauk.“ – greta yra pataisymo
ar laukimo dalis, pagal kurią variklis galėtų reikšmę atmesti; t43-2-14 „Dauko klausimu“ → sutikimas registruoti ir t43-7-05 „lietas
internetas“ → neveikia – tokio ženklo nėra. Po 1 kartą iš 3: t43-5-16, t43-7-14.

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
| Kitos žymėse nesančios reikšmės sulaikytos | 18, 17, 20 | 1 | 1 | 13, 12, 14 | 2 | 14, 13, 15 | 4 |
| Teisingos reikšmės sulaikytos be reikalo | 41, 42, 40 | 0 | 4 | 9, 10, 10 | 0 | **13, 14, 14** | **4** |
| iš jų teisingi veiksmai perklausti | 6 | 0 | 3 | 0 | 0 | 3 | 3 |

T37 (1 kartas): klaidingų veiksmų nebuvo; iš 39 teisingų reikšmių sulaikyta 8 (1+2+3) arba 6 (1+2+3a), iš 10 teisingų veiksmų perklausta 4.

- **Sulaikyti klaidingi veiksmai:** t43-2-14 „Dauko klausimu“ (2), t43-6-07 „Taip, palauk.“ (1), t43-5-26 „Veikia televizorius“ ir t43-7-33
  „Veikia pas mane“ (3), t43-7-14 (3, 1 kartas iš 3).
- **Praslysta:** t43-7-05 „lietas internetas“ → neveikia ir televizija; t43-7-15 „laidinis telefonas“ → `device_os=generic`; su 3a dar ir
  t43-5-14 „Mhm, matau“ → `device_ready=yes` bei panašūs faktai, kurie veiksmo nesukelia, bet gali pastumti žingsnį.
- **Be reikalo perklausiama (2):** iškraipytas atsisveikinimas („Sagaru“, „nieko“) ir „puslapis atsidaro“, kurio skaitytuvas nežino.
- **Be reikalo sulaikoma (3):** „Galėčiau“ (`reachable=yes`), „Prie routerę“, „tvirtai, ikištas“ (`cable_seated` vietoj `power_cable`), tikras
  problemos pakeitimas į lėtą internetą. Dalį lemia tai, kad žurnale nėra, kokio rakto klausimas laukė; T45 tai turėtų pasakyti pats klausimas.

## D-32 projektas (laukia Andriaus patvirtinimo; į `docs/DECISIONS.md` keliamas tik patvirtinus)

### D-32 · A turn is read as a list of parts, and the engine guards every one-way step

- **Context.** The T43 calls (#160–#181): the reader returns one `status` and a closed set of facts, so a turn that says two
  things loses one. T44 labelled 123 turns (T37 for tuning, T43 for the final test) and measured gemma, 3 runs. On T43 the parts
  format reads every part of 67 % of the turns against 40 % (+28 points), with 4–5 turns of reversed meaning against 9–10 and 2–5
  invented parts against 15–16; the median latency is +53 ms, a turn costs +25 % (0.00108 USD).
- **The limits were not all met.** Agreed were ≥ 85 % and 0 reversed. Andrius goes on as a deliberate exception: the gain is
  large, no prompt round removed the last reversals, and the harm is in the action, not in the reading. Of the 41 wrong reactions
  in T43, 14 were the engine's on a turn read right: the format alone does not repair them.
- **Decision.**
  1. **Format.** The turn reader returns `parts`: `kind`, `about`, `value`, `quote`, optional `hedged`. A value is `key=value`
     when the catalogue has it, else a few words. A part whose quote the caller did not say is dropped. An exact fact under an
     unknown kind is an answer. Of two values of one fact the later stands.
  2. **Kinds (10).** answer, done, waiting, question, request, correction, problem, refusal, goodbye, unclear.
  3. **Guards before a one-way step** (register, close, count as solved), in the engine, not in the prompt:
     a. a later correction or waiting part of the same turn cancels the value said before it;
     b. an unclear answer is asked again: it is hedged, or the engine's word readers do not hear the same meaning in the quote;
     c. the value must fit the question's key and the part's `about` („Veikia televizorius“ is not `restored=yes`).
     A stopped value is a heard note (contract 2.4.4), never lost. Outside a one-way step (c) is not applied.
  4. **Reactions** follow the table below; every part is handled or noted, none is dropped silently.
- **Estimate of the guards** (recorded answers, no model; chosen after the T43 errors were seen, so not a test). T43, per run: all
  4–5 wrong one-way steps are stopped; 4 of 40–42 right values are held, among them 3 of the 6 right steps asked again, mostly a
  garbled goodbye. T37: no wrong step; 4 of 10 right steps asked again. Not stopped: „lietas internetas“ (slow) read as down;
  `device_ready=yes` from „Mhm, matau“, which takes no one-way step but can move a guide step too early.
- **Reactions (sketch for T45).**

| Kind | Reaction | Contract 2.1 |
|---|---|---|
| answer | accept, next step; a fact for another question is noted and that question is not asked from zero | YES, NO, VALUE, OTHER_ANSWER |
| done | the step is done: ask for its result, do not repeat the instruction | VALUE |
| waiting | say „palauksiu“ once and hold the same question; no result is assumed; the cap is `step_doing_max` (3), then help with the step | **no row: new** |
| question | answer first, then the same question | QUESTION |
| request | say what will be done; a ticket only through its own rule (`registracija.yaml`) | **no row: new** |
| correction | drop the old value, say the new one back | NO + VALUE |
| problem | the same problem: nothing new; another one: say it back and confirm before changing course | OTHER_ANSWER |
| refusal | respect it, offer another way; the second one exits | REFUSAL |
| goodbye | close, or „Ar tikrai baigti?“ when something is still open | FAREWELL |
| unclear | ask in other words, up to the cap; never a no | UNCLEAR |

  Mixed turn, the order: correction → refusal → question or request → problem → answer or done → waiting → goodbye. The first
  leads the reply, the rest are applied or noted; a goodbye never hides what was said before it.
- **Limit for T45:** 0 wrong one-way steps (registered, closed, „solved“) because of a misread turn, in the labelled turns and in
  the new call round. It replaces „0 reversed meanings“ of the model. The share of right steps asked again is reported beside it.
- **D-29, D-30, D-31.** D-32 complements D-29: the engine still reads a Reading and rules still go first; the turn reader's output
  becomes parts, and the kinds D-29 left out (waiting, done, request, correction, problem) are added because T43 lost them.
  Contract 2.1 (D-30) gets the rows waiting and request in the T45 change itself. D-31 stays: one question, one owner.
- **Rejected.** Keep the current format and repair only the engine (40 % and 9–10 reversals stay); more tuning now (T43 has been
  seen, a fair test needs new calls); guard (c) on every fact (it also held 9–10 of 40–42 right values).
- **Open.** The prompt is tuned for gemma only; a new model is measured with `run.py --parts` first. Turns with several facts
  exceed today's `perception_max_tokens: 200` in 3 of 210 calls, so T45 raises it.
