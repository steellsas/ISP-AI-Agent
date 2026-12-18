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
