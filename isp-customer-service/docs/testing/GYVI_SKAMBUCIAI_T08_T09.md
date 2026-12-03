# Gyvi skambučiai — T08 ir T09 patikra

T08 (balso įvestis: telefono „taip“, fantomai, ėjimo surinkimas, `fix/voice-reply-gaps`) ir T09 (identifikacija
variklio rankose, D-23, vėliava `PHASE_OWNED=identify`) sujungti į `develop` (#157–#163) ir padengti testais.
Prieš įjungiant vėliavą pagal nutylėjimą reikia gyvo raundo: ar variklio identifikacija skamba natūraliai, ar
balso pataisos laikosi telefono linijoje. Visas eval su vėliava — atskirai (paleidžia Andrius).
Formatas kaip [GYVI_SKAMBUCIAI_T06_T07.md](GYVI_SKAMBUCIAI_T06_T07.md): **Tu** = ką sakai, **Agentas turi** = ko
tikimės (ne pažodžiui, nebent frazė cituojama), **Nepavyko, jei** = ką žymėti kaip ✗.

## Prieš skambinant

1. Serveris su vėliava (PowerShell, iš `isp-customer-service/`):

   ```powershell
   $env:PHASE_OWNED = "identify"
   uv run uvicorn --app-dir chatbot_core src.app.main:app --port 8080
   ```

   Vėliava skaitoma kiekvienam skambučiui; `.env` reikšmės lango kintamojo neperrašo.
2. **Ar vėliava įsijungė:** po pirmo skambučio Archyve pirmo ėjimo taisyklė turi būti `identify.*`
   (`identify.ask_address`, `identify.offer`, `identify.note_confirm`). Jei `identification.address_move` ar kita
   `identification.*` — vėliava neįjungta, raundo nevykdyk.
3. ♻ **DB** dashboard'e prieš pirmą skambutį (skola, tiketai, kontaktiniai įrašai iš naujo).
4. Dashboard'e: `VAD_PHONE_START_SECS` = 0,1, `VAD_PHONE_MIN_VOLUME` = 0,3, `VAD_START_SECS` = 0,1,
   `VAD_MIN_VOLUME` = 0,4. „Telefono linija“ (`PHONE_LINE`) — pagal stulpelį „Režimas“ (galioja naujiems skambučiams).
5. Nežinomas numeris — `+37000000000` (CRM jo neturi, agentas ieško pagal adresą).
6. Po skambučio: ID iš Archyvo į stulpelį „Rezultatas“, ✓/✗ ir pastaba. ✗ atveju — naujas įrašas
   `../demo/DERINIMO_RADINIAI.md` (nuo #111) su skambučio ID. Logus (`call_timeline.jsonl`) peržiūri Patarėjas.

**Išjungti vėliavą po raundo:** Ctrl+C serverio lange, tada

```powershell
Remove-Item Env:PHASE_OWNED
```

ir paleisk serverį iš naujo (arba tiesiog uždaryk PowerShell langą). Patikra — pirmas ėjimas vėl `identification.*`.

## Suvestinė

| # | Ką tikrinam | Kodėl | Skambutis | Režimas | Rezultatas (ID, ✓/✗) |
|---|---|---|---|---|---|
| I1 | adresas pirmu sakiniu; „pink“ / „tenki“ = 5; „Mhm“ = taip; vardas iš bet kurio ėjimo | 11-30 skambutis (#105–#107, #109) | nežinomas, `+37000000000` → CUST102 | telefonas | |
| I2 | siaurinimas: rajonas → kaimas → gatvė → namas → butas | T09 tikslas; eval `I9` | nežinomas → CUST109 | naršyklė | |
| I6 | telefono adreso pasiūlymas kantrus; vardas / rolė netampa gatve | eval kritimai po #158, pataisa #162 | a) `+37060020105`; b) nežinomas | naršyklė | |
| I7 | identifikacija nepavyko → kreipimasis „neidentifikuotas klientas“ (variantas A) | T09 sprendimas | nežinomas | naršyklė | |
| V1 | trumpas „taip“ telefone; tyla po taip/ne klausimo | #101, T08 p. 4 | ⑫ Ginčijama skola, `+37060020101` | telefonas | |
| V3 | atsakymas dalimis — vienas ėjimas; „taip“ virš klausimo be ilgos tylos | #103, #104, `fix/voice-reply-gaps` (#159) | ⑫, `+37060020101` | naršyklė | |
| I3 | gatvė nerasta → klausiama vietovės, gatvė ieškoma tik joje | T09 p. 4 | nežinomas → CUST109 | naršyklė | |
| I4 | gatvė yra kitoje vietovėje | T09 p. 4 | nežinomas → CUST109 | naršyklė | |
| I5 | neaiškus diktavimas → pasakoma, ką išgirdo; artimos gatvės | T09 p. 4 | nežinomas | telefonas | |
| V2 | tyla — jokių fantomų ir agento sakinių kaip kliento ėjimų | #102 | ⑧ Pakibęs routeris, `+37060020112` | telefonas | |
| I8 | lempučių poliariškumas; „Lėpos“ = liepos | #108, #110 | a) ⑦ Miręs routeris, `+37060012353`; b) ⑫ | naršyklė | |

Eiliškumas: I1 → I2 → I6 → I7 → V1 → V3 → I3 → I4 → I5 → V2 → I8.
Jei laiko mažai: I1, I2, I6, I7, V1, V3 — būtini; kiti — kai bus laiko.

**Ko gyvai nepatikrinsi:** gatvė su tuo pačiu pavadinimu keliose vietovėse („… yra keliose vietovėse — …
Kurioje jūs?“, `identify.choose_locality`). Demo CRM tokios gatvės neturi (12 gatvių, 4 vietovės); šį kelią
dengia testai. Artimiausias gyvas atvejis — I4.

**Visiems T09 skambučiams galioja:** kol adresas nepatvirtintas, agentas klausia tik apie adresą. Jokių
klausimų apie lemputes, routerį, kabelius, jokių „Žingsnis …“ ar „Ar mane girdite?“ vietoj adreso klausimo.
Kiekviena patvirtinta dalis nebeklausiama. Pakartotas klausimas skamba kitais žodžiais. Archyve kiekvieno
identifikacijos ėjimo taisyklė — `identify.*`.

---

## I1 — adresas pirmu sakiniu (telefonas)

11-30 skambučio pakartojimas (`…151147…0001`). Sakyk natūraliai, kaip tada.

- **Tu:** „Neveikia internetas, Dainų gatvė.“
- **Agentas turi:** „Minėjote Dainų g., Šiauliai — ar dėl šio adreso skambinate?“ (`identify.note_confirm`)
- **Tu:** „Taip.“
- **Agentas turi:** paklausti namo numerio (gatvės nebeklausia).
- **Tu:** „Penki.“ — greitai, nukąstai, kad skambėtų kaip „pink“.
- **Agentas turi:** paklausti buto numerio (namo antrą kartą neklausia).
- **Tu:** „Penki.“ (kaip „tenki“)
- **Agentas turi:** „Ar teisingai supratau — Dainų g. 5-5, Šiauliai?“ (`identify.address_confirm`, variklio žodžiai)
- **Tu:** „Mhm.“
- **Agentas turi:** priimti kaip „taip“, tada paklausti vardo.
- **Tu:** „Tomas, manau, vardas.“
- **Agentas turi:** „Išgirdau — Tomas. Ar teisingai?“ → **Tu:** „Taip.“ → žinia apie gedimą rajone (CUST102 —
  aktyvus gedimas).
- **Nepavyko, jei:** adresas iš pirmo sakinio pamirštas ir klausiama „Kokiu adresu?“; „pink“ / „tenki“ nesuprasti
  (namo ar buto klausiama antrą kartą); „Mhm“ → perklausimas; vardas tampa „Tomas manau“ ar neišgirstamas;
  prieš identifikaciją klausiama apie lemputes, įrangą ar skaitomas RAG tekstas.

## I2 — siaurinimas nuo rajono (naršyklė)

Kaip eval `I9`. Pavyzdinis kelias: Šiaulių r. → Ginkūnai → Žeimių g. 12-6 (CUST109).

- **Tu:** „Laba diena, neveikia internetas.“
- **Agentas turi:** paklausti adreso (gatvė ir namo numeris).
- **Tu:** „Šiaulių rajonas.“
- **Agentas turi:** „Kuriame Šiaulių rajono kaime — Bubiai, Ginkūnai ar Vinkšnėnai?“
- **Tu:** „Ginkūnai.“
- **Agentas turi:** „Ginkūnai — kokia gatvė?“
- **Tu:** „Žeimių gatvė.“
- **Agentas turi:** paklausti namo, pakartodamas gatvę ir vietovę („Žeimių g., Ginkūnai — koks namo numeris?“).
- **Tu:** „Dvylika.“ → **Agentas:** buto klausimas → **Tu:** „Šeši.“
- **Agentas turi:** „Ar teisingai supratau — Žeimių g. 12-6, Ginkūnai?“ → **Tu:** „Taip.“ → vardas → „Rasa“ → „Taip“.
- **Nepavyko, jei:** kuri nors dalis klausiama antrą kartą po atsakymo; „Šiaulių rajonas“ suprastas kaip
  Šiauliai; kaimų sąrašas neperskaitytas; po patvirtinimo klientas nerastas (ne CUST109).

## I6 — telefono adreso pasiūlymas ir vardas vietoj adreso (naršyklė, du skambučiai)

**a) pasiūlymas, atsakytas vėliau** — `+37060020105` (CUST105, Tilžės g. 60-7):

- **Tu:** „Labas, neveikia internetas.“
- **Agentas turi:** „Gerai — patikrinsiu ryšį. Ar skambinate dėl Tilžės g. 60, butas 7?“ (`identify.offer`)
- **Tu:** „Prieš valandą dingo, nieko ypatingo nedariau.“
- **Agentas turi:** tą patį pasiūlymą kitais žodžiais („Supratau. O ar skambinate dėl …?“), ne „Kokiu adresu?“.
- **Tu:** „Taip, dėl šito adreso.“
- **Agentas turi:** priimti adresą (klientas rastas), tada vardas: **Tu:** „Jonas, aš sutartį sudaręs.“
- **Nepavyko, jei:** po „Prieš valandą dingo“ pasiūlymas dingsta ir prašoma diktuoti adresą; „Taip, dėl šito
  adreso“ neperskaitomas kaip sutikimas; vėliau tikete nėra „prieš valandą“ (anamnezė prarasta).

**b) vardas ir rolė vietoj adreso** — `+37000000000`:

- **Tu:** „Labas, neveikia internetas.“ → **Agentas:** adreso klausimas.
- **Tu:** „Petras, nuomininkas.“
- **Agentas turi:** paklausti adreso dar kartą (kitais žodžiais). Vardas gali būti užsirašytas vėlesniam patvirtinimui.
- **Tu:** „Tilžės gatvė šešiasdešimt, butas trys.“ → adreso patvirtinimas → „Taip“.
- **Agentas turi:** vardo patvirtinime pasiūlyti Petrą („Išgirdau — Petras. Ar teisingai?“) arba paklausti vardo.
- **Nepavyko, jei:** „Tokios gatvės neradau“ ar „Petro gatvė“; agentas ieško gatvės „Nuomininkas“.

## I7 — identifikacija nepavyko → variantas A (naršyklė, du skambučiai)

**a) jokios pažangos:**

- **Tu:** „Neveikia internetas.“ → adreso klausimas → **Tu:** „Dainų gatvė penki.“
- **Agentas turi:** paklausti buto.
- **Tu:** „Nežinau.“ — kartok į kiekvieną klausimą (iki ~6 kartų).
- **Agentas turi:** kiekvieną kartą paklausti kitais žodžiais (ne tas pats sakinys), pokalbio nebaigti vien dėl
  dalinio adreso; pabaigoje: „Jūsų sutarties kol kas neradau. Užsirašiau jūsų numerį, adresą, kaip jį išgirdau,
  ir problemą — kolega jums paskambins ir padės. Geros dienos!“
- **Archyve:** kontaktinis įrašas su `unidentified_reason` = `callback_requested`, `needs_review`; santraukoje
  telefonas `+37000000000`, gatvė „Dainų g.“, namas 5, problema; taisyklė `identify.give_up.no_progress`.

**b) atsisveikinimas prie patvirtinimo:**

- **Tu:** „Neveikia internetas.“ → „Dainų gatvė penki, butas penki.“
- **Agentas:** „Ar teisingai supratau — …?“ → **Tu:** „Viso gero.“
- **Agentas turi:** tą pačią `give_up` frazę (kolega paskambins); Archyve `identify.give_up.farewell`,
  `callback_requested`.
- **Nepavyko, jei:** pokalbis baigiamas be įrašo; įraše nėra numerio ar adreso; agentas pažada perskambinti, kai
  numeris paslėptas; skambutis baigiamas po 2–3 „Nežinau“ (dalinis adresas neturi užbaigti pokalbio).

## V1 — trumpas „taip“ ir tyla po taip/ne klausimo (telefonas)

S2 iš [GYVI_SKAMBUCIAI_T06_T07.md](GYVI_SKAMBUCIAI_T06_T07.md) su vėliava. Kiekvieną „taip“ sakyk trumpai,
**agentui dar baigiant sakinį**.

- **Tu:** „Neveikia internetas.“
- **Agentas:** „Gerai — patikrinsiu ryšį. Ar skambinate dėl Tilžės g. 60, butas 3?“ → **Tu:** „Taip.“
- **Agentas:** vardo klausimas → **Tu:** „Petras.“ → „Išgirdau — Petras. Ar teisingai?“ → **Tu:** „Taip.“
- Po žinios apie skolą — **tylėk** ~6 s po pirmo taip/ne klausimo.
- **Agentas turi:** po ~5 s pakartoti **tą patį** klausimą (vieną kartą), ne „Ar mane girdite?“.
- **Tu:** „Taip.“ (trumpai) → toliau pagal eigą.
- **Agentas turi:** po kiekvieno „taip“ atsakyti per ~2–3 s, nelaukdamas, kol pakartosi.
- **Nepavyko, jei:** bent vienas „taip“ dingsta; po tylos — „Ar mane girdite?“ vietoj klausimo; agentas atsako į tai,
  ko nesakei.
- Pastaba Patarėjui: `call_timeline.jsonl` — `vad_stop → agent_start` kiekvienam „taip“.

## V3 — atsakymas dalimis ir „taip“ virš klausimo (naršyklė)

Tikrina `fix/voice-reply-gaps` (#159): tris atsakymus iš eilės, „grynais“ kaip atskirą ėjimą, 7 s tylą po „taip“.

- **Tu:** „Neveikia internetas.“ → „Taip“ (adresas) → „Tomas“ → „Taip“.
- Po žinios apie skolą: **Tu:** „Aš mokėjau.“ → **Agentas:** kada, kokią sumą, kokiu būdu.
- **Tu:** „Mokėjau birželio trisdešimtą dieną…“ (pauzė ~1 s) „…trisdešimt devynis eurus…“ (pauzė ~1 s) „…grynais.“
- **Agentas turi:** vieną atsakymą į visą sakinį (sumą, datą ir būdą paima kartu), tada „Ar registruoti?“.
- **Tu:** „Taip.“ — **agentui dar sakant** klausimą.
- **Agentas turi:** baigti frazę ir per ~2–3 s pereiti į registraciją (numeris, laikas) → tiketas.
- **Nepavyko, jei:** agentas atsako 2–3 kartus iš eilės; „grynais“ tampa atskiru ėjimu su atskiru atsakymu;
  skolos pasiūlymas kartojamas; po „taip“ ≥ 5 s tylos arba „taip“ atmetamas ir tenka kartoti.
- Pastaba Patarėjui: `call_timeline.jsonl` — ar segmentai sujungti (`turn_join`), ar buvo `stale_reply`.

## I3 — gatvė nerasta → vietovė (naršyklė)

- **Tu:** „Neveikia internetas.“ → adreso klausimas → **Tu:** „Žėmo gatvė dvylika.“
- **Agentas turi:** „Tokios gatvės neradau. Kokiame mieste ar kaime gyvenate?“
- **Tu:** „Ginkūnai.“
- **Agentas turi:** pasiūlyti artimą gatvę tik Ginkūnuose: „Ginkūnai radau Žeimių g. — ar ši?“
- **Tu:** „Taip.“ → (jei namo neprisiminė — „Dvylika“) → butas „Šeši“ → patvirtinimas → „Taip“.
- **Nepavyko, jei:** „Tokios gatvės neradau“ kartojama be vietovės klausimo; po vietovės vėl prašoma visos gatvės
  be pasiūlymo; pasiūloma Šiaulių gatvė; namas 12 prarandamas ir klausiamas, nors buvo pasakytas.

## I4 — gatvė kitoje vietovėje (naršyklė)

- **Tu:** „Neveikia internetas.“ → adreso klausimas → **Tu:** „Šiauliai.“
- **Agentas turi:** „Šiauliai — kokia gatvė?“
- **Tu:** „Žeimių gatvė.“
- **Agentas turi:** „Žeimių g. radau Ginkūnai — ar jūs ten?“
- **Tu:** „Taip.“ → **Agentas turi:** namo klausimas su Ginkūnais → „Dvylika“ → „Šeši“ → patvirtinimas su
  Ginkūnais (ne Šiauliais).
- **Nepavyko, jei:** „Tokios gatvės neradau“; patvirtinime lieka Šiauliai; klientas nerandamas.

## I5 — neaiškus diktavimas (telefonas)

- **Tu:** „Neveikia internetas.“ → adreso klausimas.
- **Tu:** neaiškiai, ≥ 3 žodžiai, pvz. „Nu ten prie to didelio namo“.
- **Agentas turi:** paklausti adreso kitais žodžiais.
- **Tu:** vėl neaiškiai, ≥ 3 žodžiai.
- **Agentas turi:** „Išgirdau „…“, bet nesupratau. Pasakykite, prašau, po vieną dalį — pirma gatvę.“
- **Tu:** „Daina gatvė.“
- **Agentas turi:** pasiūlyti artimą gatvę ar kelias („… radau Dainų g. — ar ši?“ arba „… radau Dainų g. ar
  Dainavos g. — kuri jūsų?“) → **Tu:** „Dainų.“ → namas „penki“ → butas „penki“ → patvirtinimas.
- **Nepavyko, jei:** neaiškus tekstas tampa gatve; agentas tą patį sakinį kartoja be „Išgirdau …“; pokalbis
  baigiamas, nors atsakymai dar ateina.

## V2 — tyla ir fantomai (telefonas)

S4 iš [GYVI_SKAMBUCIAI_T06_T07.md](GYVI_SKAMBUCIAI_T06_T07.md) su vėliava.

- **Tu:** „Neveikia internetas visuose įrenginiuose.“ → pasiūlymas „Taip“ → vardas „Paulius“ → „Taip“.
- Kai agentas paprašo perkrauti routerį: **tylėk ~15 s** (nieko nesakyk, nekvėpuok į mikrofoną).
- Tada: „Perkroviau, internetas atsirado.“ (prieš tai dashboard'e „🔄 Routeris“).
- **Agentas turi:** tylos metu nepereiti prie kito žingsnio ir nekalbėti apie tai, ko nesakei; nebent vieną
  kartą paklausti, ar jau perkrovėte.
- **Nepavyko, jei:** tylos metu Archyve atsiranda kliento ėjimai (agento sakinys, „Klausimas.“, „Thank you“,
  „Lietuvoje.“) ir agentas į juos atsako ar pajuda žingsniu.

## I8 — smulkūs supratimo taisymai (naršyklė, du skambučiai)

**a) lempučių poliariškumas** — `+37060012353` (⑦ Miręs routeris):

- Identifikacija įprastai (pasiūlymas → „Taip“ → vardas → „Taip“).
- Kai klausia apie lemputes: **Tu:** „Nėra lemputės šviečiai.“
- **Agentas turi:** eiti kaip nedegant (maitinimas, rozetė); Archyve `lights=off`.
- **Nepavyko, jei:** `lights=on` arba agentas tęsia kaip lemputėms degant.

**b) „Lėpos“** — `+37060020101` (⑫):

- Kaip V3, bet į detalių klausimą: **Tu:** „Mokėjau lėpos mėnesį, banku.“
- **Agentas turi:** mėnesį paimti kaip liepą (perklausia „liepos“ arba priima) → „Registruokit“ → tiketas.
- **Nepavyko, jei:** mėnesio klausiama dar kartą; tikete nėra „liepos“.
