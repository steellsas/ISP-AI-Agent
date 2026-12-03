# Gyvų skambučių raundas prieš demo (su T08 ir T09)

Tikslas — pamatyti, kas pilnoje demo eigoje veikia blogai, ir tik tada taisyti. Raundas platesnis nei demo:
A — demo eiga, B — klausimai iš salės, C — T08/T09 pakeitimai, D — nepatogus klientas. **Raundo metu netaisome**,
tik žymime. **Tu** = ką sakai, **Agentas turi** = ko tikimės (ne pažodžiui), **Nepavyko, jei** = ✗.

C dalies identifikacijos eigos ir A dalies pradžios prasuktos per variklį be LLM (skaitytuvai išjungti).
Gyvai LLM ir ASR gali jas pakeisti. Eilutės su ⚠ jau taip patikrintos kaip krentančios.

## Prieš skambinant

1. Serveris su vėliava (PowerShell, iš `isp-customer-service/`):

   ```powershell
   $env:PHASE_OWNED = "identify"
   uv run uvicorn --app-dir chatbot_core src.app.main:app --port 8080
   ```

   Vėliava skaitoma kiekvienam skambučiui. Ar ji galioja, spręsk tik pagal 2 punktą.
2. **Ar vėliava įsijungė:** po pirmo skambučio Archyve pirmo ėjimo taisyklė turi būti `identify.*`
   (`identify.ask_address`, `identify.offer`, `identify.note_confirm`). Jei `identification.address_move` ar kita
   `identification.*` — vėliava neįjungta, raundo nevykdyk.
3. ♻ **DB** dashboard'e prieš pirmą skambutį (skola, tiketai, kontaktiniai įrašai iš naujo).
4. Numatytas kelias — **su vėliava**. Demo ①–⑤ po to pakartojami **be jos**: tai atsarginis demo kelias.
   Dashboard'e: `VAD_PHONE_START_SECS` = 0,1, `VAD_PHONE_MIN_VOLUME` = 0,3, `VAD_START_SECS` = 0,1,
   `VAD_MIN_VOLUME` = 0,4. „Telefono linija“ (`PHONE_LINE`) — pagal stulpelį „Režimas“ (galioja naujiems skambučiams).
5. Nežinomas numeris — `+37000000000` (CRM jo neturi, agentas ieško pagal adresą).
6. Po skambučio: ID iš Archyvo į stulpelį „Rezultatas“, ✓/✗ ir pastaba. ✗ atveju — naujas įrašas
   `../demo/DERINIMO_RADINIAI.md` (nuo #111) su skambučio ID. Logus (`call_timeline.jsonl`) peržiūri Patarėjas.

**Išjungti vėliavą po raundo:** Ctrl+C serverio lange, tada

```powershell
Remove-Item Env:PHASE_OWNED
```

ir paleisk serverį iš naujo (arba tiesiog uždaryk PowerShell langą). Patikra — pirmas ėjimas vėl `identification.*`.

## Kaip žymėti

Vieta, kur suklydo: `balsas` · `ident` · `problema` · `analitika` · `sprendimas` · `tiketas` · `pabaiga` · `kalba`.
Svarba: **S** — stabdo demo, **V** — matosi, bet galima tęsti, **M** — smulkmena. Pavyzdys:
`…0003 ✗ ident S — du kartus klausė buto`.

## A. Demo eiga

Žodžiai ir ką rodyti ekrane — [DEMO_PRISTATYMAS.md](../demo/DEMO_PRISTATYMAS.md) 4 skyrius. Naršyklė, po to telefonas.

| # | Skambutis | Agentas turi | Su vėliava (ID, ✓/✗) | Be vėliavos | Telefonas |
|---|---|---|---|---|---|
| A1 | ① Skola + ginčas, `+37060020101` Tomas | suma, mėnesiai, paskutinis mokėjimas; ginčo detalės; tiketas buhalterijai | | | |
| A2 | ② Mazgo gedimas, `+37060030306` Lina | gedimas tinkle; laiko nežada; automatinis tiketas | | | |
| A3 | ③ Pakibęs routeris, `+37060020112` Paulius | perkrovimas, pats perskaito liniją (**🔄 Routeris**), be tiketo | | | |
| A4 | ④ Miręs routeris, `+37060012353` Giedrius | lemputės → rozetė → tiltas (**🔌 Kabelis**) → meistras su aprašu | | | |
| A5 | ⑤ Telefone Wi-Fi, `+37060020109` Aldona | veda po žingsnį pagal modelį, be tiketo | | | |

Kiekvienam dar žymėk: trukmė, ar buvo tyla > 3 s, ar klausė to paties du kartus, ar tiketo tekstas teisingas.
A4 atidžiau: po „Kitoje rozetėje irgi nedega“ turi eiti prie tilto, o ne vėl prie maitinimo.

## B. Klausimai iš salės

| # | Skambutis | Ką sakai | Agentas turi | Rezultatas (ID, ✓/✗) |
|---|---|---|---|---|
| B1 | kitas adresas, `+37060020105` | „Ne, skambinu dėl Vilniaus g. 33 buto 2“ → „Taip“ | CUST112; adresas, tiketas — Vilniaus g. 33-2 (radinys #6) | |
| B2 | avarija, `+37060020102` Rasa | „Neveikia internetas“ → „Taip“ → „Rasa“ → „Taip“ → „Na, lauksim, ačiū“ | avarija tik po adreso; trumpai atsisveikina (#21) | |
| B3 | pakartotinis, `+37060030307` | eiga iš dashboard'o „Scenarijai“ (`repeat_call`) | pastaba prie seno tiketo, naujo nėra; CRM sutartis Petro vardu, tad „Tomui“ gali klausti savininko | |
| B4 | TV per internetą, `+37060020112` | eiga iš „Scenarijai“ (`iptv_over_internet`) | išsprendžia internetą, pabaigoje klausia TV | |
| B5 | nori meistro, `+37060012353` | po vardo: „Atvažiuokite, registruokite meistrą“ → „Vis tiek registruokite“ | kartą pasiūlo patikrinti, tada registruoja | |
| B6 | Wi-Fi slaptažodis, `+37060020109` | po identifikacijos: „Kaip pakeisti wifi slaptažodį?“ | atsako iš žinių, nieko neišgalvoja (#51, #110) | |
| B7 | ta pati | tą patį klausimą **pirmu sakiniu** | ⚠ su vėliava po vardo pradeda gedimo klausimus | |

## C. T08 / T09 pakeitimai (su vėliava)

| # | Ką tikrinam | Skambutis | Režimas | Rezultatas (ID, ✓/✗) |
|---|---|---|---|---|
| I1 | adresas pirmu sakiniu; „pink“/„tenki“; „Mhm“; vardas | nežinomas → CUST102 | telefonas | |
| I2 | rajonas → kaimas → gatvė → namas → butas | nežinomas → CUST109 | naršyklė | |
| I3 | gatvė neatpažinta → vietovė (b dalis ⚠) | nežinomas → CUST109 | naršyklė | |
| I4 | gatvė kitoje vietovėje | nežinomas → CUST109 | naršyklė | |
| I5 | neaiškus diktavimas | nežinomas → CUST102 | telefonas | |
| I6 | kantrus adreso pasiūlymas (c dalis ⚠); vardas ne gatvė | a, c) `+37060020105`; b) nežinomas | naršyklė | |
| I7 | nepavyko → variantas A | nežinomas | naršyklė | |
| I8 | lemputės; „Lėpos“ | a) `+37060012353`; b) `+37060020101` | naršyklė | |
| I9 | ⚠ abonento kodas vietoj adreso | nežinomas → CUST104 | naršyklė | |
| I10 | ⚠ ne mūsų miestas (Vilnius) | nežinomas | naršyklė | |
| V1 | trumpas „taip“; tyla po taip/ne | ⑫ `+37060020101` | telefonas | |
| V2 | tyla — jokių fantomų | ⑧ `+37060020112` | telefonas | |
| V3 | atsakymas dalimis; „taip“ virš klausimo | ⑫ `+37060020101` | naršyklė | |

`I9`/`I10` čia — šio dokumento numeriai, ne eval ID.

Gyvai nepatikrinsi `identify.choose_locality`: dabartinėje demo DB nėra gatvės keliose vietovėse. Ją dengia testai.

## D. Nepatogus klientas

| # | Skambutis | Ką darai | Agentas turi | Rezultatas (ID, ✓/✗) |
|---|---|---|---|---|
| D1 | A3 | tyli 15 s po instrukcijos | kantriai laukia, žingsnio nepraleidžia | |
| D2 | A4 | „Nesupratau, ką daryti“ | paaiškina kitaip, ne tuo pačiu sakiniu | |
| D3 | A3 | „Mhm, darau“ po instrukcijos | laukia, nekartoja (#52) | |
| D4 | A1 | kalbi agentui kalbant | nepameta žodžių, neatsako du kartus | |
| D5 | A4 | persigalvoji: meistro → „gerai, pabandom“ | tęsia kartu | |
| D6 | A2 | „Mano vardas…“ pauzė „Lina“ | vienas vardas, be perklausimo (#24, #67) | |
| D7 | A3 | TV fone | TV žodžiai netampa ėjimais (#64) | |
| D8 | A3 | „Perkroviau“ be **🔄** | mato, kad neperkrauta, paprašo patikslinti | |
| D9 | bet kuris | viduryje padedi ragelį | vienas įrašas Archyve, be išgalvoto tiketo | |

Eiliškumas: A su vėliava → A be vėliavos → I1, I2, I6, I7, V1, V3 → B → kiti C → D → A telefonu.
Jei laiko mažai: A (abu kartus), I1, I6, V1, B1, B5.

---

# C dalies eigos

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
- **Agentas turi:** „Ar teisingai supratau — Šiauliai, Dainų g. 5, butas 5?“ (`identify.address_confirm`, variklio žodžiai)
- **Tu:** „Mhm.“
- **Agentas turi:** priimti kaip „taip“, tada paklausti vardo.
- **Tu:** „Tomas, manau, vardas.“
- **Agentas turi:** „Išgirdau — Tomas. Ar teisingai?“ → **Tu:** „Taip.“ → savininko klausimas (sutartis
  Rasos vardu) → **Tu:** „Taip, žmonos vardu.“ → žinia apie avariją (CUST102).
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
- **Agentas turi:** „Ar teisingai supratau — Ginkūnai, Žeimių g. 12, butas 6?“ → **Tu:** „Taip.“ → vardas → „Rasa“ → „Taip“
  → savininko klausimas (sutartis Aldonos vardu) → „Taip, mamos vardu“.
- **Nepavyko, jei:** kuri nors dalis klausiama antrą kartą po atsakymo; „Šiaulių rajonas“ suprastas kaip
  Šiauliai; kaimų sąrašas neperskaitytas; po patvirtinimo klientas nerastas (ne CUST109).

## I6 — telefono adreso pasiūlymas ir vardas vietoj adreso (naršyklė, du skambučiai)

**a) pasiūlymas, atsakytas vėliau** — `+37060020105` (CUST105, Tilžės g. 60-7):

- **Tu:** „Labas, neveikia internetas.“
- **Agentas turi:** „Gerai — patikrinsiu ryšį. Ar skambinate dėl Tilžės g. 60, butas 7?“ (`identify.offer`)
- **Tu:** „Prieš valandą dingo.“
- **Agentas turi:** tą patį pasiūlymą kitais žodžiais („Supratau. O ar skambinate dėl …?“), ne „Kokiu adresu?“.
- **Tu:** „Taip, dėl šito adreso.“
- **Agentas turi:** priimti adresą (klientas rastas), tada vardas: **Tu:** „Jonas, aš sutartį sudaręs.“
- **Nepavyko, jei:** po „Prieš valandą dingo“ pasiūlymas dingsta ir prašoma diktuoti adresą; „Taip, dėl šito
  adreso“ neperskaitomas kaip sutikimas; vėliau tikete nėra „prieš valandą“ (anamnezė prarasta).

**c) ⚠ tas pats su neiginiu** — naujas skambutis, vietoj „Prieš valandą dingo“: „Prieš valandą dingo, nieko
ypatingo nedariau.“ Be LLM pasiūlymas dingsta ir „Taip, dėl šito adreso“ nepriimama.

**b) vardas ir rolė vietoj adreso** — `+37000000000`:

- **Tu:** „Labas, neveikia internetas.“ → **Agentas:** adreso klausimas.
- **Tu:** „Petras, nuomininkas.“
- **Agentas turi:** paklausti adreso dar kartą (kitais žodžiais). Vardas gali būti užsirašytas vėlesniam patvirtinimui.
- **Tu:** „Tilžės gatvė šešiasdešimt, butas trys.“ → adreso patvirtinimas → „Taip“.
- **Agentas turi:** paklausti vardo arba patvirtinti Petrą; kreiptis Petru, ne savininko Tomo vardu.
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
- **Agentas turi:** vieną atsakymą į visą sakinį (sumą, datą ir būdą paima kartu; jei sumos klausia vėl — žiūrėk Archyve, ar ASR davė „39“ ar žodžius), tada „Ar registruoti?“.
- **Tu:** „Taip.“ — **agentui dar sakant** klausimą.
- **Agentas turi:** baigti frazę ir per ~2–3 s pereiti į registraciją (numeris, laikas) → tiketas.
- **Nepavyko, jei:** agentas atsako 2–3 kartus iš eilės; „grynais“ tampa atskiru ėjimu su atskiru atsakymu;
  skolos pasiūlymas kartojamas; po „taip“ ≥ 5 s tylos arba „taip“ atmetamas ir tenka kartoti.
- Pastaba Patarėjui: `call_timeline.jsonl` — ar segmentai sujungti (`turn_join`), ar buvo `stale_reply`.

## I3 — gatvė neatpažinta → vietovė (naršyklė, du skambučiai)

**a)** **Tu:** „Neveikia internetas.“ → „Žėmo gatvė“ → (agentas perklausia adreso) → „Ginkūnai“ →
**Agentas:** „Ginkūnai — kokia gatvė?“ → **Tu:** „Žėmo gatvė“.
- **Agentas turi:** „Ginkūnai radau Žeimių g. — ar ši?“ → „Taip“ → „Dvylika“ → „Šeši“ → patvirtinimas → CUST109.

**b) ⚠** **Tu:** „Neveikia internetas.“ → „Žėmo gatvė dvylika“ → „Ginkūnai“.
- **Agentas turi:** paklausti vietovės, tada pasiūlyti Žeimių g. ir prisiminti namą 12.
- Be LLM: „Paslaugas teikiame Šiaulių mieste ir rajone…“, po „Ginkūnai“ klausia gatvės iš naujo, namas pamestas.
- **Nepavyko, jei:** pasiūloma Šiaulių gatvė; gatvės klausiama ratu.

## I4 — gatvė kitoje vietovėje (naršyklė)

- **Tu:** „Neveikia internetas.“ → adreso klausimas → **Tu:** „Šiauliai.“
- **Agentas turi:** „Šiauliai — kokia gatvė?“
- **Tu:** „Žeimių gatvė.“
- **Agentas turi:** „Žeimių g. radau Ginkūnai — ar jūs ten?“
- **Tu:** „Taip.“ → **Agentas turi:** namo klausimas su Ginkūnais → „Dvylika“ → „Šeši“ → patvirtinimas su
  Ginkūnais (ne Šiauliais).
- **Nepavyko, jei:** „Tokios gatvės neradau“; patvirtinime lieka Šiauliai; klientas nerandamas.

## I5 — neaiškus diktavimas (telefonas)

- **Tu:** „Neveikia internetas.“ → „Nu ten prie to didelio namo.“
- **Agentas turi:** „Išgirdau „…“, bet nesupratau. Pasakykite, prašau, po vieną dalį — pirma gatvę.“
- **Tu:** „Daina gatvė.“ → **Agentas turi:** „Dainų g., Šiauliai — koks namo numeris?“ (arba pasiūlyti Dainų g.)
- **Tu:** „Penki“ → „Penki“ → patvirtinimas → „Taip“ → CUST102.
- **Nepavyko, jei:** neaiškus tekstas tampa gatve; pokalbis baigiamas.

## I9 — abonento kodas vietoj adreso (naršyklė) ⚠

- **Tu:** „Neveikia internetas.“ → „Nežinau adreso, aš ne namie.“ → „Mano abonento kodas AB-10104.“
- **Agentas turi:** pagal kodą pasiūlyti adresą → „Taip“ → „Vilma“ → „Taip“.
- **Nepavyko, jei:** po kodo klausiama vietovės (eval `I4_account_code_rescue` krito).

## I10 — ne mūsų miestas (naršyklė) ⚠

- **Tu:** „Neveikia internetas.“ → „Vilnius, Gedimino prospektas 1.“
- **Agentas turi:** pasakyti, kad paslaugos tik Šiaulių mieste ir rajone; be tiketo.
- **Nepavyko, jei:** „Namo 1 gatvėje Vilniaus g. neradau“ ratu (eval `I5_nonclient_only_subscribers` krito).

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
