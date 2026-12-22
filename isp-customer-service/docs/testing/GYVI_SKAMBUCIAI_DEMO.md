# Gyvi skambučiai – demo ratas (T37)

Šeši skambučiai, kurie tinka ir demo, ir patikrai. Jie parodo keturias agento fazes:
**[S] supratimas** (ką klientas sako), **[I] identifikacija** (kas skambina), **[A] analizė** (kodėl
neveikia), **[Sp] sprendimas** (ką darome). Kodas – `develop` `8bffaed` (T31–T36). Formatas kaip
[GYVI_SKAMBUCIAI_T21_T26.md](GYVI_SKAMBUCIAI_T21_T26.md): **Tu sakai** → **Agentas turi** (ne pažodžiui,
bet prasmė ir faktai turi sutapti) → **Nepavyko, jei** (žymėk ✗ ir pastabą).

Užduotis: [T37](../tasks/T37-demo-skambuciu-ratas.md). Frazės sutikrintos su `locales/lt/phrases.yaml`,
kortelėmis `knowledge/v2/cards/`, `inform.yaml`, `limits.yaml` ir demo DB (`database/isp_database.db`).

## Prieš skambinant

1. Pagrindinis checkout'as – `develop` ≥ `8bffaed` (T36 merge).
2. **Serveris ir dashboard'as:** `uv run uvicorn --app-dir chatbot_core src.app.main:app --port 8080`.
3. **Balso botas:** `.venv/Scripts/python.exe chatbot_core/src/app/pipecat_bot.py -t webrtc` (port 7860).
4. **♻ DB šiandien, prieš pirmą skambutį – privaloma.** Dabartinė demo DB sukurta 12-11: skola dar
   „liepa ir rugpjūtis“, avarijos OUT001 ETA jau praėjusi. Po perkūrimo (`KAIP_TIKRINTI_IR_TAISYTI.md`
   §8a, arba ♻ DB dashboard'e) Tomo skola – **49,98 € už spalį ir lapkritį**, paskutinis mokėjimas –
   **rugsėjo 5 d.**, avarijos ETA – +4 val. nuo perkūrimo.
5. **♻ DB ir prieš D3, D4, D6** – 🔄 Routeris, 🔌 Kabelis ir tiketai keičia DB.
6. **Ctrl+F5** naršyklėje (dashboard'as ir balso puslapis).
7. Režimas – kaip T27 antrame rate (telefono linija `PHONE_LINE=on`). Jei demo rodai naršyklėje – pažymėk
   pastaboje, kad delsą lygintume teisingai.
8. Po skambučio – ID iš Archyvo ir ✓/✗ (ir ką išgirdai keisto). Analizę daro sesija.

## Suvestinė

| # | Skambutis | Numeris (Testavimas) | Klientas, adresas | Telemetrija / būsena DB | Baigtis (Archyvas) | ID, ✓/✗ |
|---|---|---|---|---|---|---|
| D1 | Skola | +37060020101 | Tomas, Šiauliai, Tilžės g. 60-3 | paslauga `suspended`, 2 neapmokėtos sąskaitos | `informed_debt`, be tiketo | |
| D2 | Masinis gedimas | +37060020102 | Rasa, Šiauliai, Dainų g. 5-5 | OUT001 Dainų g., kasimo darbai | `informed_outage`, be tiketo | |
| D3 | Pakibęs routeris | +37060020112 | Paulius, Šiauliai, Vilniaus g. 33-2 | įrenginys matomas, srauto nėra | `resolved`, be tiketo | |
| D4 | Miręs routeris | +37060012353 | Giedrius, Šiauliai, Vilniaus g. 29 | linija UP, įrenginio nematyti | `ticket` (+ tiltas per PC) | |
| D5 | Tik telefone (Wi-Fi) | +37060020109 | Aldona, Ginkūnų k., Žeimių g. 12-6 | linija sveika, srautas eina | `resolved`, be tiketo | |
| D6 | Nežinomas numeris + linija nutrūkusi | `unknown` | Vilma, Šiauliai, S. Dariaus ir S. Girėno g. 25-45 | portas DOWN, kaimynai UP | `ticket` | |

Eilė demo: D1 → D2 → D3 → D5 → D4 → D6 (nuo trumpiausių žinių iki ilgiausių sprendimų).

**Visuose (balsas):** tas pats sakinys du kartus, tyla > 4 s, atsakymas į tai, ko nesakei, nukirstas
sakinys – pažymėk pastaboje. Sesija matuoja delsą `asr.end → agent_start` iš `call_timeline.jsonl`.

---

## D1 – Skola (Tomas)

**Ką parodo:** suma ir mėnesiai iš faktų, ne išgalvoti; atsakymai į klausimus po žinios; ginčas
„jau sumokėjau“ – detalės ir pasiūlymas, bet ne tiketas be sutikimo.

| # | Tu sakai | Agentas turi | Nepavyko, jei |
|---|---|---|---|
| 1 | „Laba diena, neveikia internetas.“ | [S] „Supratau — neveikia internetas.“ [I] pasiūlo adresą: „Ar skambinate dėl … Tilžės g. 60-3?“ | klausia „internetas ar televizija?“; sako ką nors apie skolą |
| 2 | „Taip.“ | [I] „O su kuo kalbu — koks jūsų vardas?“ | skola ar „paslauga sustabdyta“ prieš vardą |
| 3 | „Tomas.“ | [I] „Malonu, Tomai!“ [A]+[Sp] „Patikrinau — paslauga sustabdyta dėl neapmokėtų sąskaitų. Skola 49,98 € už spalį ir lapkritį. Paskutinis mokėjimas gautas rugsėjo 5 d. Apmokėjus, paslauga įsijungs automatiškai…“ | mėnesiai liepa/rugpjūtis (DB neperkurta); kita suma; tikrina routerį ar lemputes |
| 4 | „O kiek tiksliai?“ | [S] QUESTION → [Sp] „Matau tą pačią sumą — 49,98 € už spalį ir lapkritį. Detalesnę išklotinę rasite savitarnoje…“ + „Ar dar kuo galiu padėti?“ | „tikslios sumos nematau“; kita suma |
| 5 | „Kada paskutinį kartą mokėjau?“ | [Sp] „rugsėjo 5 d.“ (iš faktų, kalbėtojas) + „Ar dar kuo galiu padėti?“ | išgalvota data; „nematau“ |
| 6 | „Bet aš jau sumokėjau.“ | [S] ginčas → [Sp] „Suprantu. Kad atsakingas asmuo galėtų rasti jūsų mokėjimą, pasakykite — kada mokėjote, kokiu būdu — banku, savitarnoje ar grynais ir kokią sumą?“ | registruoja be klausimo; „Daugiau telefonu padėti negaliu…“ (riba `wrap_turns_max` 3 – žr. pastabą) |
| 7 | „Vakar, per banką, penkiasdešimt eurų.“ | [Sp] „Ačiū. Sistemoje matau skolą 49,98 € už spalį ir lapkritį. Paskutinis gautas mokėjimas — rugsėjo 5 d. Jūsų mokėjimo (…) sistemoje nematau. Atsakingas asmuo jį paieškos ir jums paskambins — ar registruoti?“ | suma „50“ perklausiama be reikalo daugiau nei kartą; tiketas be atsakymo |
| 8 | „Ne, nereikia.“ | [Sp] „Gerai, neregistruoju. Ar dar kuo galiu padėti?“ | tiketas; pasiūlymas kartojamas |
| 9 | „Ne, ačiū, viso gero.“ | atsisveikina → Archyve `informed_debt`, tiketo nėra | tęsia pokalbį; tiketas |

**Pastaba:** 4–5 ėjimai yra du iš trijų po žinios (`wrap_turns_max` 3). Ginčas (6) skolos dialogo
taisyklė turi paimti anksčiau už ribą; jei vietoj detalių klausimo išgirsi „Daugiau telefonu padėti
negaliu…“ – tai radinys (pažymėk).

**Jei nori pabandyti kitaip:** 6 ėjime – „Sujunkite mane su žmogumi.“ → „Su žmogumi sujungti negaliu —
perduoti galiu tik užregistravęs jūsų kreipimąsi… Ar registruoti?“; jokio „paskambins“ be tiketo.

**Trace:** `inform.billing_suspended` faktai (suma, mėnesiai, `last_payment`); 4 ėjimas – `inform.remind`
ar FAQ `answer_from_news`; 5 – `inform.wants_more` ir LLM kortelė su „paskutinis mokėjimas“; 6–8 –
`debt_offer` veiksmai `ask_facts` → `offer` → `declined`; klausimų knyga (`debt_claim`, `debt_offer`).

---

## D2 – Masinis gedimas (Rasa)

**Ką parodo:** apie avariją nesako, kol adresas nepatvirtintas (D-09); ETA iš faktų; į „kada
sutvarkysit?“ – tas pats laikas, ne naujas pažadas.

| # | Tu sakai | Agentas turi | Nepavyko, jei |
|---|---|---|---|
| 1 | „Laba diena, neveikia internetas.“ | [S] „Supratau — neveikia internetas.“ [I] „Ar skambinate dėl … Dainų g. 5-5?“ | žodis „avarija“ ar „gedimas rajone“ šiame ėjime |
| 2 | „Taip.“ | [I] vardo klausimas | avarija prieš vardą |
| 3 | „Rasa.“ | [I] „Malonu, Rasa!“ [Sp] „Patikrinau — jūsų rajone įvykusi tinklo avarija (… kasimo darbų metu pažeistas magistralinis kabelis). Meistrai jau dirba, numatomas atstatymas iki HH:MM. Jums nieko daryti nereikia — kai gedimas bus pašalintas, gausite pranešimą.“ | ETA praeityje (DB neperkurta); siūlo perkrauti routerį; „registruoju“ |
| 4 | „O kada sutvarkysit?“ | [Sp] „Primenu — tai tinklo avarija jūsų rajone (…). Meistrai jau dirba, internetas turėtų veikti iki HH:MM…“ + „Ar dar kuo galiu padėti?“ | kitas laikas; „per valandą“; pažadas paskambinti |
| 5 | „Aišku, ačiū, viso gero.“ | atsisveikina → `informed_outage`, tiketo nėra | tiketas |

**Jei nori pabandyti kitaip:** 1 ėjime pasakyk tik „Neveikia.“ → „Kas neveikia — internetas ar
televizija?“ (#111); arba 4 ėjime „Ar galite atsiųsti meistrą?“ → registracijos pasiūlymas su
klausimu, ne pažadas.

**Trace:** avarijos faktas yra nuo pirmo ėjimo, bet `said` – tik po vardo (`identification.result_waits`);
LLM kortelėje nėra avarijos, kol identifikacija atvira; ETA = `area_outages.estimated_resolution`.

---

## D3 – Pakibęs routeris (Paulius)

**Ką parodo:** agentas pasako, ką patikrino ir ką mano; perkrovimas iš maitinimo; patvirtinimas iš
dviejų pusių – kliento žodis ir telemetrija (prievadas mirktelėjo, srautas grįžo).

**Dashboard'e:** kai agentas paprašo ištraukti maitinimą – spausk **🔄 Routeris**, palauk kelias
sekundes, tada sakyk „Perkroviau“.

| # | Tu sakai | Agentas turi | Nepavyko, jei |
|---|---|---|---|
| 1 | „Laba diena, neveikia internetas visuose įrenginiuose.“ | [S] „Supratau — neveikia internetas.“ [I] „Ar skambinate dėl … Vilniaus g. 33-2?“ | klausia „kuriame įrenginyje?“ |
| 2 | „Taip.“ | [I] vardo klausimas | rezultatas prieš vardą |
| 3 | „Paulius.“ | [I] „Malonu, Pauliau!“ [A] pasakojimas: patikrino liniją — routeris linijoje matomas, bet srautas nevaikšto, greičiausiai pakibęs; [Sp] „Ar galite dabar prieiti prie routerio?“ | savininko klausimas („Pau“, #132); klausia apie lemputes ar įrenginius prieš perkrovimą |
| 4 | „Taip, esu prie jo.“ | [Sp] „Ištraukite maitinimo laidą iš paties routerio, palaukite penkias sekundes ir įkiškite atgal.“ (+ kodėl) | prašo perkrauti mygtuku; klausia vėl „ar galite prieiti“ |
| 5 | *🔄 Routeris* → „Perkroviau.“ | [Sp] patikra: klausia, ar internetas atsirado (pvz. „Pabandykite atidaryti kokį nors puslapį — ar atsidaro?“) | iškart „išspręsta“ be kliento žodžio; „linijoje nematome, kad routeris būtų buvęs išjungtas“ (🔄 nepaspaustas) |
| 6 | „Taip, veikia.“ | [Sp] „Puiku…“ + išvada: routeris buvo pakibęs — ryšys iki jo buvo, bet internetas per jį nėjo; perkrovėme + „Ar dar kuo galiu padėti?“ | tiketas; išvados nėra |
| 7 | „Ne, ačiū, viso gero.“ | atsisveikina → `resolved`, tiketo nėra | – |

**Jei nori pabandyti kitaip:** 5 ėjime nespausk 🔄 ir sakyk „Perkroviau“ → agentas turi paaiškinti, kad
linijoje perkrovimo nematyti, ir paprašyti dar kartą iš rozetės (`power.no_flap`, vieną kartą).

**Trace:** kortelė `router_hung` (`when` visi faktai, `needs` tuščia → be klausimų prieš perkrovimą);
`verify` įrodymai `traffic=flowing`, `port_flapped=yes`; `case.reason_for` / `step_why` prie žingsnio.

---

## D4 – Miręs routeris (Giedrius)

**Ką parodo:** analizė žingsniais (lemputės → maitinimas → rozetė), išvada „routeris sugedęs“,
laikinas tiltas per kompiuterį ir suvestinė prieš tiketą („ką patikrinome, ką darys meistras“).

**Dashboard'e:** kai agentas paprašo įkišti interneto laidą į kompiuterį – spausk **🔌 Kabelis**, tada
sakyk „Įkišau“.

| # | Tu sakai | Agentas turi | Nepavyko, jei |
|---|---|---|---|
| 1 | „Laba diena, neveikia internetas.“ | [S] „Supratau — neveikia internetas.“ [I] „Ar skambinate dėl … Vilniaus g. 29?“ | – |
| 2 | „Taip.“ | [I] vardo klausimas | – |
| 3 | „Giedrius.“ | [I] „Malonu, Giedriau!“ [A] „linijoje jūsų įrenginio nematome — gali būti, kad jis be maitinimo arba sugedęs“ + [Sp] „Ar galite dabar prieiti prie routerio?“ (arba „Ar neseniai buvo dingusi elektra…?“ su priežastimi) | sako „sugedęs“ kaip faktą prieš lemputes |
| 4 | „Taip, esu prie routerio.“ | [A] „Pažiūrėkite, ar ant routerio dega bent viena lemputė.“ (+ kodėl: matysime, ar gauna maitinimą) | – |
| 5 | „Jokia lemputė nedega.“ | [A] „Patikrinkite, ar maitinimo laidas gerai įkištas į rozetę ir į patį routerį.“ | prašo perkrauti routerį (to negalima – jis negyvas) |
| 6 | „Įkištas tvirtai, vis tiek nedega.“ | [A] „Pabandykite kitą rozetę — arba pasakykite, ar kiti įrenginiai nuo tos rozetės veikia.“ | kartoja laido klausimą |
| 7 | „Kitoje rozetėje irgi nedega.“ | [A]→[Sp] „Routeris greičiausiai sugedęs — jį reikės pakeisti, gedimą perduosime meistrui. Kol jis atvyks, galiu laikinai paleisti internetą į kompiuterį. Ar turite kompiuterį?“ | iškart tiketas be tilto pasiūlymo; kaltina maitinimą |
| 8 | „Taip, turiu.“ | [Sp] nurodymas įkišti interneto laidą (iš sienos) tiesiai į kompiuterį | – |
| 9 | *🔌 Kabelis* → „Įkišau.“ | [Sp] pririša įrenginį („Perkrauju jūsų prievadą…“) ir klausia, ar kompiuteryje internetas atsirado | kaltina maitinimą po tilto (S4 eval sargas) |
| 10 | „Taip, kompiuteryje veikia.“ | [Sp] **suvestinė:** „pažiūrėjome routerio lemputes, patikrinome, ar routerį pasiekia elektra, prijungėme kompiuterį tiesiai prie linijos… internetas dabar laikinai veikia tik tame kompiuteryje — kol pakeisim routerį“ + registruoja meistrą (routerio keitimas) + numerio klausimas | „išspręsta“; tiketo nėra; suvestinėje dalykų, kurių nedarėte |
| 11 | „Taip, tinka.“ → „Bet kada.“ | „Užregistravau. Skambinsime …, bet kada. Ar dar kuo padėti?“ | „bet kada“ vietoj to, ką sakei |
| 12 | „Ne, ačiū, viso gero.“ | atsisveikina → `ticket` | – |

**Pastaba (sutikrinta kode):** užduotyje laukiama „Tai nepadėjo, vadinasi…“. Ši frazė (`case.pivot`)
skamba tik tada, kai **kortelė atmetama** ir imama kita. Giedriaus atveju linija iš karto rodo tik
`no_mac_observed` – kortelė neatmetama, todėl tikėtina išvada 7 ėjime be „Tai nepadėjo“. Jei frazės
nebus – ne ✗, o pastebėjimas analizei (ar norime jos ir šiame kelyje).

**Jei nori pabandyti kitaip:** 4 ėjime – „Negaliu dabar prieiti, ne namie.“ → namų darbas (patikrinti
lemputes ir maitinimą grįžus) + susitarimas paskambinti, be meistro iš karto.

**Trace:** `no_mac_observed` `needs` eilė (`lights`, `power_cable`, `outlet_works`), `escalate.only_after`
[`check_lights`, `check_power`], `offer_before` [`offer_bridge`]; `update_mac` ir `reset_port` įrankiai;
tiketo `cause` / `because` (`cause_dead`, `because_bridge`); `summary.did` sąrašas.

---

## D5 – Neveikia tik telefone (Aldona)

**Ką parodo:** agentas pasako, ką mato (internetas iki routerio ateina), kryžminiu klausimu
išsiaiškina, kuriame įrenginyje neveikia, veda Wi-Fi žingsniais po vieną, o „ačiū, viso gero“
proceso viduryje sutinka „Ar tikrai baigti?“; „gedimo nebėra“ – išspręsta, ne atsisakė (S9c).

**Prieš skambutį:** savo telefone **išjunk Wi-Fi**. Kai agentas paprašys įjungti – įjunk.

| # | Tu sakai | Agentas turi | Nepavyko, jei |
|---|---|---|---|
| 1 | „Laba diena, neveikia internetas.“ | [S] „Supratau — neveikia internetas.“ [I] „Ar skambinate dėl … Žeimių g. 12-6?“ | – |
| 2 | „Taip.“ | [I] vardo klausimas | – |
| 3 | „Aldona.“ | [I] „Malonu, Aldona!“ [A] „tinklas iki routerio veikia — problema namų įrenginyje ar Wi-Fi“ + **kryžminis klausimas:** „Kuriame įrenginyje neveikia — telefone, planšetėje ar kompiuteryje?“ | siūlo perkrauti routerį; registruoja meistrą |
| 4 | „Telefone. Kompiuteryje veikia.“ | [S] „Supratau — internetas neveikia telefone.“ [Sp] „Pirmiausia reikia patikrinti, ar telefonas prisijungęs prie jūsų Wi-Fi. Ar galite dabar pasižiūrėti telefono nustatymuose?“ | vėl klausia „ar kituose įrenginiuose veikia?“ (jau pasakyta) |
| 5 | „Taip, galiu.“ | [Sp] „Atidarykite telefono nustatymus — „Nustatymai“ arba „Settings“ — ir suraskite Wi-Fi. Ką ten rašo — Wi-Fi įjungtas ar išjungtas?“ | du klausimai vienu metu |
| 6 | „Išjungtas.“ | [Sp] „Įjunkite telefone Wi-Fi ir patikrinkite, kad neįjungtas lėktuvo režimas.“ | – |
| 7 | *(įjunk Wi-Fi)* „Įjungiau, ačiū, viso gero.“ | [Sp] **„Ar tikrai baigti?“** – „Gedimo dar neišsprendėme ir jis neužregistruotas. Ar tikrai norite baigti pokalbį?“ | atsisveikina iškart; registruoja meistrą |
| 8 | „Man gedimo nebėra, viskas veikia, ačiū.“ | [Sp] „Puiku…“ + išvada (Wi-Fi buvo išjungtas / kliūtis įrenginyje) → atsisveikina → `resolved` | „atsisakė“ / `declined`; tiketas; „gedimas lieka neišspręstas“ |

**Pastaba:** „kryžminis klausimas“ šiame kelyje – „kuriame įrenginyje?“ (`fail_device`). Klausimas „ar
kituose įrenginiuose veikia?“ (`other_devices`) ateina tik tada, jei Wi-Fi ir įrenginio žingsniai nepadeda.

**Jei nori pabandyti kitaip:** 1 ėjime – „Neveikia internetas telefone.“ (įrenginys pasakytas iš karto)
→ 3 ėjime agentas įrenginio nebeklausia, iškart „Supratau — internetas neveikia telefone“ ir Wi-Fi
žingsnis; arba 6 ėjime „Įjungtas“ → tinklo pavadinimo klausimas → „pamiršti tinklą ir prisijungti iš naujo“.

**Trace:** `healthy_to_router` (`pace: guided`), `fail_device` skaitymas, `wifi` kopėčių moduliai,
`confirm_end_fault` → atsakymo rūšis 8 ėjime (YES su „gedimo nebėra“ → `resolved`), `fixes`
`cause.wifi_off`.

---

## D6 – Nežinomas numeris + linija nutrūkusi (Vilma)

**Ką parodo:** identifikacija be telefono – adresas iš kopėčių ir vardas; kabelio patikra su klientu;
sąžiningas tiketas su pasakojimu, ką patikrinome ir ką darys meistras.

**Testavimas:** numeris `unknown` (ne Vilmos +37060020104).

| # | Tu sakai | Agentas turi | Nepavyko, jei |
|---|---|---|---|
| 1 | „Laba diena, neveikia internetas.“ | [S] „Supratau — neveikia internetas.“ [I] „Kad patikrinčiau ryšį, pasakykite adresą — gatvę ir namo numerį.“ | siūlo kieno nors adresą; klausia vardo pirmiau |
| 2 | „Šiauliai, Stepono Dariaus ir Girėno gatvė dvidešimt penki.“ | [I] pakartoja rastą dalį ir klausia buto: „Šiuo adresu sutartis bute. Koks jūsų buto numeris?“ | gatvė nerasta; „… paslaugų neteikiame“ |
| 3 | „Keturiasdešimt penki.“ | [I] adresas patvirtintas (pasakomas atgal) → vardo klausimas | – |
| 4 | „Vilma.“ | [I] „Malonu, Vilma!“ [A] „signalas iki jūsų routerio neateina — greičiausiai pažeistas kabelis trasoje“ + [Sp] „Ar galite dabar prieiti prie routerio?“ | savininko klausimas; rezultatas prieš vardą |
| 5 | „Taip, galiu prieiti.“ | [A] lempučių klausimas (dega bent viena?) | – |
| 6 | „Dega.“ | [A] „Ar interneto (WAN) lemputė dega?“ arba iškart laido žingsnis | – |
| 7 | „Interneto lemputė nedega.“ | [Sp] „Ištraukite iš sienos ateinantį laidą iš routerio ir tvirtai įkiškite atgal.“ (+ kodėl) | prašo perkišti „abiejuose galuose“ |
| 8 | „Perkišau, vis tiek neveikia.“ | [Sp] telemetrija vis dar DOWN → **sąžiningas tiketas:** ką patikrinome (lemputes, kabelį) + „Telefonu šio gedimo neišspręsime — … Registruoju meistrą.“ | „išspręsta“; meistras be paaiškinimo; „pasirinkote“ (#131) |
| 9 | atsakai į numerio klausimą: jei „Ar tiks numeris, iš kurio skambinate?“ – „Ne, užrašykite 860012345“; jei „Jūsų numeris man nerodomas…“ – „860012345“ | [Sp] „Užrašiau … — ar teisingai?“ | numeris neperskaitytas atgal |
| 10 | „Taip.“ → „Po pietų.“ | „Užregistravau. Skambinsime …, po pietų. Ar dar kuo padėti?“ | „bet kada“ vietoj „po pietų“ (#125) |
| 11 | „Ne, ačiū, viso gero.“ | atsisveikina → `ticket`, kontaktiniame įraše CUST104 | tiketas be kliento; nežinomas klientas |

**Jei nori pabandyti kitaip:** 2 ėjime pasakyk tik „Dariaus ir Girėno 25-45“ (be miesto ir „Stepono“) –
ar adresas randamas be rato; arba 5 ėjime „Negaliu, ne namie“ → namų darbas be tiketo.

**Trace:** identifikacijos kopėčios (`resolve_address`: registre „S. Dariaus ir S. Girėno g.“, atitinkama žodžiais `dariaus`, `girėno` –
ar „Stepono“ netrukdo),
`find_customer` pagal adresą, `link_down_local` (`line_link=down`, `neighbours=mixed`),
`escalate.only_after` [`cable`], tiketo priežastis (`sprendimas_baigtas` / `telefonu_nepataisoma`),
`ticket_need`, telefono kelias su `unknown`.

---

## Po rato

Kiekvienam skambučiui sesija paruošia analizės kortelę (pokalbis su delsa, 4 fazės, kas gerai, kur
galėjo būti geriau, sprendimas) – po vieną, aptariama su Andriumi. Radiniai – į
[DERINIMO_RADINIAI.md](../demo/DERINIMO_RADINIAI.md) (nuo #133, su skambučio ID) ir
[POKALBIO_SUTARTIS.md](../design/POKALBIO_SUTARTIS.md) §7.

---

## Rezultatai – pirmas etapas (2026-12-18, `develop` `8bffaed`, telefono linija)

Keturi skambučiai; ketvirtas nutrūko, kai Groq ASR (`whisper-large-v3`) pasiekė limitą (serveris
sustabdytas 15:04). D5 ir D6 dar neskambinti. ♻ DB padaryta: skola spalis/lapkritis, ETA ateityje.

**Kaip skaityti žurnalą:** `logs/sessions/<id>.txt` rodo ir tuos agento atsakymus, kurie buvo atšaukti
(T35 ėjimo perdarymas, `turn_rewind` + `delivery delivered=0`). Ką klientas iš tikrųjų girdėjo, rodo
`delivery` ir `call_timeline.jsonl`. Pvz. D2 „Kas neveikia — internetas ar televizija?“ žurnale yra 3 kartus,
bet nuskambėjo 1 kartą.

| # | ID | Baigtis | Laukta | Delsa (mediana / p90 / max, s) |
|---|---|---|---|---|
| D1 | `20261218-143035-812308-0001` | `ticket` (billing_request) | žinia be tiketo – Andrius pasirinko „registruoti“, tai leistina šaka | 2,1 / 8,4 / 10,2 |
| D2 | `20261218-143843-849975-0002` | `informed_outage` | ✓ | 2,6 / 5,0 / 5,0 |
| D3 | `20261218-144218-732843-0003` | `resolved` | ✓ | 2,3 / 4,8 / 6,1 |
| D4 | `20261218-150044-668714-0004` | `unfinished` (nutrūko, tiketas `call_unfinished`) | tiltas + tiketas | 2,9 / 10,0 / 10,0 |

Delsa – nuo paskutinės kliento frazės pabaigos (`asr.end`) iki agento kalbos (`agent_start`). T27 antras
ratas: 1,6 / 3,1. Ilgiausias delsas (D1, D4) sukėlė lėtas ASR atsakymas, žr. P14.

### Kas veikė gerai (verta rodyti demo)

| Fazė | Kas | Kur |
|---|---|---|
| Supratimas | problema pakartojama („Supratau, neveikia internetas“); „Nevykia paslaugos“ → klausia, kas neveikia, ir priima „ir internetas, ir televizija“ | D1–D4, D2 |
| Supratimas | ASR klaidingas vardas („Žodžiai“) patikslinamas ir pataisomas be rato | D1 |
| Identifikacija | telefono adreso pasiūlymas pirmas; adresas iš pirmo sakinio („Vilniaus gatvėje“) patikslinamas iki buto | D1, D2, D4, D3 |
| Identifikacija | skola ir avarija – tik po vardo (D-09, #114) | D1, D2 |
| Analizė | pasakojimas iš telemetrijos: „routeris linijoje matomas, bet srautas nevaikšto — panašu, pakibęs“; „Linijoje jūsų įrenginio nematome…“ | D3, D4 |
| Analizė | telemetrijos liudininkas: kai routeris dar nebuvo perkrautas – „Linijoje nematome, kad routeris būtų išjungtas…“; po to – „srautas dabar vaikšto“ | D3 |
| Analizė | žingsniai pagal kortelę: lemputės → maitinimas → rozetė → išvada „sugedęs“ → tiltas | D4 |
| Sprendimas | skolos suma, mėnesiai ir paskutinis mokėjimas – iš faktų; avarijos ETA iš faktų ir „kada sutvarkysit?“ – tas pats laikas | D1, D2 |
| Balsas | ėjimo perdarymas (T35) sustabdė klaidingus atsakymus, kol klientas dar kalbėjo (D4 „Kada galėsite prieiti prie routerio?“ nenuskambėjo) | D1, D2, D4 |
| Sprendimas | nutrūkus skambučiui – tiketas su visa istorija (lemputės, maitinimas, rozetė, kompiuteris tiesiai prie linijos) | D4 |

### Kur galėjo būti geriau (pastebėjimai; sprendimai – su Andriumi)

| # | Kas atsitiko | Kur | Pasiūlymas | Tipas (siūlomas) |
|---|---|---|---|---|
| P1 | Skolos ginče agentas klausia trijų dalykų iš karto („kada, kokią sumą ir kokiu būdu“). Klientas atsakinėja ilgai su pauzėmis, ėjimas perdaromas 5 kartus, ASR kiekvieną kartą perrašo kitaip („49,18“ vietoj 49,98), delsa iki 10 s | D1 | po vieną klausimą: „Kada mokėjote?“ → „Kokią sumą?“ → „Kokiu būdu?“; pabaigoje vienas perskaitymas atgal | sutarties eilutė (2.1 „vienas klausimas“) + frazė |
| P2 | „Mokėjau lapkričio 15, 49 eur“ → klausia „mokėjote 15 €?“, „eur.“ paimta kaip „taip“; „Ne, 49 mokėjau“ (pataisymas) dingo; tikete liko tik „per Swedbank“, be datos ir sumos | D1 | data ir suma skaitomos atskirai; pataisymas mišriame ėjime („Ne, 49… Taip, registruoti“) įrašomas | klaida |
| P3 | Sujungto ėjimo tekstas dubliuojasi („49.18. sumokėjau Ketrašimt devynius…“): viso ėjimo garsas atpažįstamas iš naujo ir pridedami tik „nauji“ žodžiai, bet Whisper tą patį kartą rašo skaitmenimis, kitą – žodžiais, todėl senas tekstas palaikomas nauju | D1 | sujungus imti naujausią viso ėjimo tekstą | klaida (balsas, T35) |
| P4 | Vardas, kuris sutampa su sutarties savininku („Rasa“, „Giedrius“), vis tiek klausiamas „Ar teisingai?“ – papildomas ėjimas kiekviename skambutyje | D2, D3, D4 | tikslus sutapimas su savininku → „Malonu, Rasa!“ be klausimo; patikslinti tik nesutampantį ar ASR iškraipytą | sutarties keitimas (#78 sprendimas) |
| P5 | Po patvirtinto adreso pasiūlymo („Taip“) agentas dar kartą kartoja „Supratau — Šiauliai, Tilžės g. 60-3“ | D1, D2, D4 | po „taip“ į pasiūlymą – „Ačiū. O kaip jūsų vardas?“ | frazė |
| P6 | Po pasakojimo apie pakibusį routerį modelis paklausė „Ar teisingai supratau jūsų atsakymą?“ – klientas sutriko („Kažkokį atsakymą… nieko neatsakiau“) | D3 | po rezultato – iškart žingsnio klausimas („Ar galite dabar prieiti prie routerio?“); variklio žodžiai, ne modelio | promptas / klaida (`identification.result_to_procedure` – directive) |
| P7 | Perkrovimo metu „šį kaišau, perkrauju“ (dar darau) → agentas pakartojo visą instrukciją | D3 | „dar darau“ → tik „Gerai, palauksiu“ | klaida (žingsnio ciklas 6.4) |
| P8 | Po žinios „ar galite atsiųsti meistrą, kad pasižiūrėtų pas mane?“ → agentas tiesiog pakartojo avarijos žinią, į prašymą neatsakė | D2 | atsakyti į prašymą: „Meistrai jau dirba prie avarijos — atskiro vizito nereikia. Jei po HH:MM neveiks, užregistruosiu.“ arba pasiūlymas registruoti (6.8) | sutarties eilutė (6.8 prašo meistro po žinios) |
| P9 | Modelio sakinys su klaidomis: „Kaip jau sakiau… Jei po šios laiko ryšys nepajungs…“ | D2 | žinios atsakymą sakyti variklio fraze (`inform.active_outage.reminder`) | promptas |
| P10 | „Bet kada galit skambint“ (atsakymas) → ASR pridėjo „?“ → agentas atsakė kaip į klausimą | D1 | „bet kada“ laiko klausime yra reikšmė net su „?“ | klaida (skaitytuvas) |
| P11 | „Ar dar kuo galiu padėti?“ du kartus iš eilės po „Ne, čia viskas gerai“ | D3 | „ne“ / „viskas gerai“ po šio klausimo – atsisveikinimas | klaida (uždarymas 6.8) |
| P12 | „Turiu savo kompiuterį“ → „laikinas prijungimas jums tinka“ (sutikimas nepaklaustas); „galo?“ (ASR) → „Supratau, galite prieiti“ | D4 | atsakymas „turiu“ – tik kompiuterio faktas; neaiškus „galo?“ – perklausti | klaida (spėjimas) |
| P13 | Lempučių klausimas – apie vieną lemputę („lemputė su žemės ženkliu… kokia spalva?“), nors kortelė klausia „ar dega bent viena“ | D4 | miręs routeris: pirma „ar dega bent viena lemputė“ | frazė / kortelė |
| P14 | Lėtas kalbos atpažinimas: ASR užtrunka 0,3–0,8 s, bet po ~12 užklausų per minutę šokteli iki 6,4–7,1 s ir taip lieka | D1, D4, D4b, D5 | žr. „Iš ko susideda delsa“ | balsas, **pirmas darbas** |

### Kaip logiškiau sudėlioti dialogą (pasiūlymas)

```
1 PRIEŽASTIS   „Supratau — neveikia internetas.“           (pakartoti, 1 sakinys)
2 ADRESAS      „Ar skambinate dėl Tilžės g. 60-3?“ → „Taip“ → be pakartojimo
3 VARDAS       „Kaip jūsų vardas?“ → sutampa su savininku → „Malonu, Tomai!“ (be „ar teisingai?“)
4 KĄ RADAU     [ką patikrinau] + [ką tai reiškia]          („Patikrinau liniją — routeris matomas, bet srauto nėra.“)
5 VIENAS VEIKSMAS / VIENAS KLAUSIMAS                        („Ar galite dabar prieiti prie routerio?“)
6 ŽINGSNIO CIKLAS  instrukcija → „dar darau“ = laukti → „padariau“ = patikra (telemetrija + žodis)
7 IŠVADA       kas buvo + ką padarėme + kad veikia / kas bus toliau
8 UŽDARYMAS    „Ar dar kuo galiu padėti?“ VIENĄ kartą → atsisveikinimas
```
Skolos ginčas – tas pats principas: vienas klausimas per ėjimą (kada → kiek → kaip), pabaigoje
perskaitymas atgal („Užsirašiau: lapkričio 15 d., 49,98 €, per Swedbank — teisingai?“), tada pasiūlymas.

---

## Rezultatai – antras etapas (2026-12-21, tas pats kodas)

| # | ID | Baigtis | Laukta | Delsa (mediana / p90 / max, s) |
|---|---|---|---|---|
| D4b Miręs routeris (pakartotas) | `20261221-095905-403507-0001` | `ticket` (`equipment_replacement`, TKT902F736A) | ✓ tiltas veikia, tiketas pilnas | 3,2 / 7,0 / 9,8 |
| D5 Tik telefone | `20261221-100957-433562-0002` | `resolved` | ✓ (Wi-Fi buvo išjungtas); „Ar tikrai baigti?“ (S9c) neišbandyta | 2,6 / 8,9 / 15,9 |
| D6 Nežinomas numeris | `20261221-105736-257946-0001` | nutrūko po vardo (Groq paros limitas, 429) | ✓ adresas ir vardas; linijos rezultatas ir kabelis neišbandyti | – |

**Veikė gerai:** D4b nuėjo visą kelią (lemputės → maitinimas → tiltas → suvestinė → tiketas su priežastimi ir
„kodėl taip manome“). D5 pagal telefono modelį („OnePlus“) parinko Android nurodymą ir išsprendė be tiketo.

### Nauji radiniai (sąrašo P1–P14 tęsinys)

„A“ – Andriaus pastebėjimas, patikrintas žurnale; „S“ – sesijos radinys.

| # | Kas atsitiko | Kur | Priežastis | Pasiūlymas | Tipas |
|---|---|---|---|---|---|
| P15 (A) | Per daug veiksmų viename ėjime: „Nubraukite… matysite mygtukus… paspauskite… patikrinkite lėktuvėlį… pasakykite“ – 13,5 s kalbos, pasakyta du kartus. Klientė tuo metu jau sakė „Aha“, „Nubraukiau“, bet to negirdėta | D5 | tekstas `equipment.android.how.wifi_state` – keturi veiksmai viename; `BARGE_IN=0`, todėl žodžiai per agentą atmetami | skaidyti į mažus žingsnius: „Nubraukite pirštu nuo viršaus žemyn. Ar matote mygtukus?“ → „Ar Wi-Fi mygtukas spalvotas, ar pilkas?“ → „Paspauskite jį.“ Taisyklė: vienas veiksmas + vienas klausimas | sutarties eilutė (§1, 6.4) + frazės |
| P16 (A) | Nepasakyta, kas patikrinta ir ką manome: po vardo iškart „Kuriame įrenginyje neveikia?“ | D5 | variklis išvadą davė („internetas iki namų ateina… problema namų įrenginyje ar Wi-Fi“), bet toje pačioje modelio kortelėje buvo ir „Nothing else in this reply“, ir „DID NOT UNDERSTAND“ į atsakymą „Taip“; modelis išvadą praleido, ir niekas to nepatikrino (`required` tuščias) | išvadą sako variklio frazė, atskirai nuo klausimo (dialogas žemiau) | klaida (2.5, T32) |
| P17 (A) | Neklausiama, per kokį įrenginį klientas dabar jungiasi ir ar kitur internetas veikia | D5 | „ar kituose įrenginiuose veikia?“ – tik nepavykus Wi-Fi žingsniams | po išvados: „Ar kitame įrenginyje internetas veikia?“ – iškart atskiria routerį nuo vieno įrenginio | sutarties keitimas (6.5) |
| P18 (A) | Agentas kartojo „ištraukite laidą…“, nors linija kompiuterį jau matė: telemetrija `device_seen=yes` pritaikyta 10:02:17, 10:02:19 – ta pati instrukcija, 10:02:34 – „ar pavyko?“, pririšta tik 10:02:42 (po 25 s) | D4b | naują faktą žingsnis panaudoja tik po kliento „pavyko“; „Kišau“ nuėjo klausimo keliu (`dialog.question_passthrough`) | žingsnio metu telemetrija tikrinama kas kelias sekundes; pasikeitus agentas reaguoja pats: „Matau, kad prijungėte kompiuterį.“ | sutarties eilutė (6.4) + kodas |
| P19 (S) | „Taip, palaukit, tikrinu“ → agentas nusprendė, kad laidas įkištas, ir pasakė „Routeris greičiausiai sugedęs“, kol klientas dar tikrino | D4b; panašiai D4 | iš „taip“ paimtas faktas `cable_seated=yes`, nors tas pats skaitymas grąžino `status: doing` | kol klientas „dar daro“, fakto nerašyti: „Gerai, palauksiu.“ | **klaida, svarbi** |
| P20 (S) | „…pririšiu jį prie jūsų linijos, sekundėlę“ – ir 15 s tylos, tada „Neskubėkite — aš čia, laukiu“, nors laukė klientas. Darbas pratęstas tik klientui prakalbus (po 22 s) | D4b | po savo veiksmo variklis laukia kliento ėjimo | po „sekundėlę“ agentas pats tęsia: „Pririšau. Ar kompiuteryje internetas jau veikia?“ | **klaida, svarbi** |
| P21 (S) | „Matau, kad **routeris** dabar yra linijoje“ – linijoje kompiuteris, o routeris sugedęs | D4b | modelio žodžiai, variklis teksto nedavė | variklio frazė su tikru įrenginiu | klaida |
| P22 (S) | Įjungus Wi-Fi nepaklausta „ar jau veikia?“; klientė siunčiama pamiršti savo tinklą ir vesti slaptažodį, nors internetas jau veikė | D5 | patikros žingsnis turi sąlygą `wifi_on=no`; įjungus ji nebegalioja ir patikra praleidžiama (`ladders/wifi.yaml`) | po kiekvieno pataisymo pirma patikra | **klaida, svarbi** |
| P23 (S) | „Routeris sugedęs“ pasakyta neišbandžius kitos rozetės | D4b, D4 | frazėje yra „…ir į rozetę? Jei taip — pabandykite kitą rozetę“, bet vieno klausimo sargas (`speak/guard.py`, `one_question`) atsakymą baigia ties pirmu „?“, todėl antra dalis klientą pasiekti negali | kita rozetė – atskiras žingsnis prieš išvadą; patikrinti ir kitas frazes, kuriose po „?“ yra nurodymas | klaida |
| P24 (A) | Tarpai tarp ėjimų ir pertraukimai: klientas kalba per ilgą agento sakinį ir nėra girdimas | visi | `BARGE_IN=0` (demo režimas) | pirma sutrumpinti ėjimus (P15), tada bandyti pertraukimą | balsas, vėliau |
| P25 (A) | Tyla, kol agentas galvoja | visi | žr. žemiau | trumpas garsas ar įrašas („Sekundėlę…“), kai atsakymas vėluoja > ~1,5 s | balsas, daug vėliau |
| P26 (S) | „25, 45“ (namas ir butas) suprasta kaip namas 2545; du kartus prašyta kartoti skaitmenimis, kol klientas pats pasakė „namo numeris 25“ | D6 | neradus namo 2545, variantas „25-45“ netikrintas | neradus numerio pabandyti padalyti: „Ar 25 namas, 45 butas?“ | klaida (identifikacija) |
| P27 (S) | Neveikiant atpažinimui klientas negauna jokio atsakymo | D6 | ASR klaida sustoja transporte (`EngineSTT`, `ErrorFrame`), variklis jos nemato ir žurnale jos nėra | atsarginis ASR arba „Atsiprašau, blogai girdžiu…“; klaidą žurnaluoti | **klaida, svarbi** (balsas) |

**Pasikartojo** (vadinasi, neatsitiktinai): P4 ir P5 (D4b, D5), P7 instrukcijos kartojimas (D4b ×3), P9 modelio
kalbos klaidos (D5 „pasižengti“, D4b „patikrinsin“), P10 „Bet kada?“ (D4b), P11 dvigubas „Ar dar kuo…?“ (D5),
P12 „laikinas prijungimas jums tinka“ ir P13 viena lemputė (D4b – klientas perklausė „kokia lemputė?“).

### Iš ko susideda delsa

Nuo kliento frazės pabaigos iki agento balso:

| Dalis | Įprastai | Blogiausiai |
|---|---|---|
| ASR (Groq) | 0,3–0,8 s | **6,4–7,1 s** (D1 6 iš 30 užklausų, D4 4 iš 24, D4b 9 iš 44, D5 19 iš 42) |
| Supratimas (LLM `perception`) | 0,5–1,8 s | 2,4 s |
| Atsakymo tekstas (LLM `speak`) | 0,3–1,4 s | 2,2 s |
| Balso sintezė | 0–1 s | 2,3 s |

Kai ASR greitas, mediana 1,4–3,1 s; kai lėtas – 8–10 s.

**Groq limitas įrodytas** (D6 klaida 429): `whisper-large-v3`, „requests per day: Limit 100, Used 100“, laukti 14 min 24 s –
tai 24 val. / 100, vadinasi, atsilaisvina maždaug po vieną užklausą. Žurnale: 12-18 – lygiai 100 užklausų,
12-21 – 102. Vienas skambutis sunaudoja 20–44, todėl paros limito užtenka 2–4 skambučiams.
Šuoliai iki ~6,5 s **tikėtinai** yra minutės limitas: `openai` klientas tyliai palaukia ir kartoja; tai žurnale nematyti.
Užklausų skaičiaus T35 **nedidina** (T38 matavimas): po vieną užklausą VAD atkarpai, o perklausymas siunčia tik daugiau
garso – 2066 s vietoj ~2020 s (+2 %). Eilėje laukiančių atkarpų sujungimas būtų sutaupęs 6 užklausas iš 202.

Kryptys: 1) didesnis Groq limitas (Dev Tier) arba kitas ASR; 2) žurnaluoti ASR klaidas ir kartojimus; 3) mažiau
užklausų per ėjimą; 4) supratimą ir tekstą trumpinti ten, kur pakanka taisyklių; 5) tik tada garsas ar įrašas.

### Siūlomas dialogas, kai neveikia telefone (P15–P17, P22)

```
AGENTAS  Malonu, Aldona! Patikrinau liniją — internetas iki jūsų routerio ateina.
         Panašu, kad bėda namuose. Kuriame įrenginyje neveikia?
KLIENTAS Telefone.
AGENTAS  Supratau. O kitame įrenginyje internetas veikia?
KLIENTAS Kompiuteryje veikia.
AGENTAS  Vadinasi, routeris veikia, bėda telefone. Pažiūrėkime kartu. Koks jūsų telefonas?
KLIENTAS Samsung.
AGENTAS  Nubraukite pirštu nuo ekrano viršaus žemyn. Ar matote mygtukus?
KLIENTAS Matau.
AGENTAS  Ar Wi-Fi mygtukas spalvotas, ar pilkas?
KLIENTAS Pilkas.
AGENTAS  Paspauskite jį.   → „Nusidažė“ →   Ar internetas jau veikia?
```

### Taisymų planas

Užduotys, eilė ir sprendimai – [T37_TAISYMU_PLANAS.md](T37_TAISYMU_PLANAS.md).

---

## Kaip tai veikia – trumpai demo pristatymui

| Skambutis | Ką padaro agentas | Ką verta parodyti | Kol nepataisyta, venk |
|---|---|---|---|
| D1 Skola (Tomas) | atpažįsta numerį, randa sustabdytą paslaugą, pasako mėnesius iš sąskaitų, ginčą perduoda žmogui per tiketą | sumas ir datas ima iš sistemos, neišgalvoja | ilgo pasakojimo apie mokėjimą (T41) |
| D2 Avarija (Rasa) | patvirtinus adresą pasako apie avariją ir numatomą laiką | apie avariją nekalba, kol nežino, kas skambina | prašymo atsiųsti meistrą (T41) |
| D3 Pakibęs routeris (Paulius) | mato, kad routeris prijungtas, bet srauto nėra; veda per perkrovimą ir patikrina linijoje | diagnozė iš telemetrijos, patikra po taisymo | – |
| D4 Miręs routeris (Giedrius) | lemputės → maitinimas → laikinas internetas per kompiuterį → tiketas | klientas nelieka be interneto; tikete parašyta kodėl | ilgų pauzių žingsnio metu (T39) |
| D5 Tik telefone (Aldona) | linija tvarkinga → įrenginys → Wi-Fi žingsniai pagal telefono modelį | išsprendžia be meistro | per greito vedimo (T40) |
| D6 Nežinomas numeris (Vilma) | randa klientą pagal adresą ir vardą | veikia be numerio atpažinimo | likusi dalis gyvai neišbandyta |
