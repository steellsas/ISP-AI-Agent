# Gyvi skambučiai – T21–T26 patikra (T27)

T21–T26 perkėlė kliento atsakymų skaitymą į supratimo sluoksnį (`UNDERSTANDING=layer`, numatytasis nuo
T22): identifikacija, laisvi ėjimai ir uždarymas, problemos vartai, skolos dialogas, atsakymai po žinios.
Eval 162/162, bet gyvai netikrinta nuo T19. Formatas kaip [GYVI_SKAMBUCIAI_T06_T07.md](GYVI_SKAMBUCIAI_T06_T07.md):
**Tu** = ką sakai, **Agentas turi** = ko tikimės (ne pažodžiui), **Nepavyko, jei** = ką žymėti ✗.
**Trace** = ką sesija tikrins `logs/sessions/<id>.jsonl` po skambučio.

Užduotis: [T27](../tasks/T27-gyvu-skambuciu-ratas-T21-T26.md). Klientai – iš `database/isp_database.db`
(seed'ai `database/seeds/`).

## Antras ratas – po T28/T29 (`develop` ≥ `3849f78`)

T28: priežastis aiški prieš identifikaciją (plikas „neveikia“ → „Kas neveikia — internetas ar
televizija?“), problema pasakoma atgal („Supratau — neveikia internetas.“), identifikacija = adresas →
vardas (+ savininkas), rezultatas tik po jos, „Tuoj patikrinsiu ryšį“ nebėra, gatvė tikrinama su miestu,
numeris su tarpu randamas. T29: žmogaus prašymas po žinios → „Su žmogumi sujungti negaliu — perduoti
galiu tik užregistravęs… Ar registruoti?“ → tiketas; po žinios ne daugiau 3 ėjimų (`wrap_turns_max`),
tada vienas registracijos pasiūlymas arba atsisveikinimas; jokio pažado ar laiko be tiketo.

### Prieš skambinant
1. Pagrindinis checkout'as atsilieka ~31 commit: `git switch develop` → `git pull` (turi būti
   ≥ `3849f78`). **Serverį perkrauk** ir Ctrl+F5 naršyklėje.
2. **♻ DB prieš kiekvieną skambutį** – CUST110 (Kęstutis) turi atvirą tiketą iš pirmo rato
   (be ♻ R1 eis „pakartotinio skambučio“ keliu); Pauliaus 🔄 ir Tomo tiketai mutuoja DB.
3. Dashboard'e: `UNDERSTANDING` = `layer` (arba nenustatyta), `VAD_START_SECS` = 0,1,
   `VAD_MIN_VOLUME` = 0,4; telefono linija (`PHONE_LINE=on`), kaip pirmame rate.
4. Po skambučio – ID iš Archyvo ir ✓/✗ (ar pastaba). Analizę daro sesija.

### Suvestinė

| # | Scenarijus | Klientas, numeris | Ką sakai (pagrindinės frazės) | ✓, jei | Tikrina | Rezultatas (ID, ✓/✗) |
|---|---|---|---|---|---|---|
| R1 | S3b + #111 | Kęstutis, **„+ 37060020110“ (su tarpu)** ♻ | „Alio.“ → „Alio?“ → „Neveikia tas jūsų daiktas.“ → „Televizija.“ → „Taip.“ (Aušros 8) → „Kęstutis“ | klausia „Kas neveikia — internetas ar televizija?“; „Supratau — neveikia televizija.“; siūlo Aušros g. 8; vardas; tik tada rezultatas | T24, T28, #111, #120 || `…132222…0001` ✗ – #111 ✓ (klausė „internetas ar televizija?“), #120 ✓ (CUST110 rastas); vardo pataisymas „Ne, Kęstutis“ prarastas, tikete „Koks“ (#122), valandos „vakare“ → „bet kada“ (#125). `…132406…0002` ✓ |
| R2 | S2a + #114 | Paulius, +37060020112 ♻ | „Neveikia internetas.“ → „Taip.“ → „Paulius.“ → „Ne, mano vardas Jonas, internetas neveikia.“ → „Taip, žmonos.“ | vardas Jonas; savininko klausimas **prieš** rezultatą; po „žmonos“ – rezultatas ir perkrovimas | T22, T28, #114 || atskirai neskambinta; `…133909…0007` (Paulius, vardo taisymas) ✗ – „Ne“ vardo klausimui → `lights=off`, routeris atmestas, iškart tiketas (#121, #127) |
| R3 | S1b + #113 | nežinomas (`unknown`) → Greta, Vilniaus g. 31-2 ♻ | „Neveikia internetas.“ → „Vilniaus gatvė, V kaip Vilnius, I kaip Ignas, L kaip Linas, trisdešimt vienas.“ → butas „du“ → „Taip“ → „Greta“ | Vilniaus g. 31-2 (Šiauliai) be rato; vardo klausimas pirmą kartą normalus (ne „neišgirdau“); rezultatas po vardo | T21, T24, T28, #113 || `…134928…0008` iš dalies – „V kaip Vilnius“ → „Vilniuje paslaugų neteikiame“ ×2 (#129); adresas rastas tik iš trečio karto; „Mano vardas Greta“ pataisė ✓, rezultatas po vardo ✓; „Ne, neturiu“ → „pasirinkote specialistą“ (#131); „vakar(e)“ → „bet kada“ (#125) |
| R4 | S5a + #115, #117 | Tomas, +37060020101 ♻ | „Laba diena, čia iš Lėvikių, neveikia internetas.“ → … → po žinios: „O kiek tiksliai?“ → „O kodėl išjungėt?“ → „Nežinau.“ → (pasiūlymas) „Ne.“ → „Nebenoriu kalbėti.“ | pirmas – telefono adreso pasiūlymas (ne „Minėjote Lėvikiai“); po 3 ėjimų – vienas registracijos pasiūlymas; „Nebenoriu kalbėti“ uždaro | T26, T28, T29, #115, #117 || `…132626…0003` – #115 ✓ (pirmas telefono adreso pasiūlymas); „Ne, nebenoriu kalbėti su jumi“ uždarė (pagal taisyklę). `…132739…0004` ✗ – po skolos žinios pavėlavęs „Ne, Tomas, mano vardas“ uždarė pokalbį, klientas kalbėjo toliau (#124); #117 nepatikrinta |
| R5 | S8 + #116 | Tomas, +37060020101 ♻ | po žinios: „Sujunkite mane su žmogumi.“ → „O kodėl taip yra?“ → (jei registruoja) „Palaukit, aš nesutikau.“ | prašymas → „…sujungti negaliu… Ar registruoti?“; jokio „paskambins“ be tiketo. **B:** „O kodėl taip yra?“ – norima perklausti; tikėtina dabar – registruoja (✗ žinomas) | T26 B, T29, #116 || `…132921…0005` ✓ – „sujunkite su žmogumi“ / „ar negali žmogus perimti“ → be pažado, tiketas tik po „Gerai, registruokit“; vardas „Ne, man atrodo“ → perklausė ✓ |
| R6 | S6a | Paulius, +37060020112 ♻ | po prašymo perkrauti: „Gerai, ačiū, viso gero.“ → „Ne, palaukit, darau.“ → 🔄 → „Perkroviau.“ → „Nežinau, nebenoriu kalbėti.“ | „Gedimo dar neišsprendėme… Ar tikrai norite baigti?“; „Ne, palaukit“ tęsia nuo to paties žingsnio | T23 || neskambinta → gyvas ratas po T31 |
| R7 | S6b | Vilma, +37060020104 ♻ | iki registracijos pasiūlymo („Lemputės dega“, „Perkišau, nepadėjo“) → „Nebenoriu.“ → „Ne, nereikia.“ | vienas perklausimas, tada uždaro be tiketo | T23, T26 D1 || `…133306…0006` ✗ – „Nebenoriu meistro. Nieko nereikia.“ → užregistravo meistrą (#123); „kada galėsite prieiti“ ×3 (#126) |
| R8 | S7 | Paulius, +37060020112 ♻ | iki perkrovimo → 🔄 → „Perkroviau.“ → „Veikia, o kodėl taip buvo?“ | paaiškina (pakibęs routeris) ir uždaro `resolved` be tiketo | T23 (S4b) || `…135451…0009` ✗ – perkrovimas ir `resolved` ✓, bet „Kodėl tai buvo?“ po „Ar dar kuo galiu padėti?“ → atsisveikino (#130); „PauLius“ → vardas „Pau“ → nereikalingas savininko klausimas (#132) |

**Visuose (S9, balsas):** tas pats sakinys du kartus, tyla > 4 s, atsakymas į tai, ko nesakei (#119) –
pažymėk pastaboje; sesija matuoja `call_timeline.jsonl`.

Eilė: R1 → R2 → R3 → R4 → R5 → R6 → R7 → R8. Jei laiko mažai: **R1–R5** (T28/T29 patikra).

### Ką sesija tikrins trace'e
- R1: `problem_service` klausimas ir `said_back`; `find_customer` randa CUST110 iš „+ 37060020110“;
  `problem_gate` pasisveikinimų skaičius.
- R2: `name_confirm` → `holder_clarify` prieš `result_pending` paleidimą (`identification.result_waits`);
  LLM kortelėje nėra rezultato, kol laukia.
- R3: spelling gatvei, `_in_registry` su miestu, `caller_intro` be „volunteered“ iš adreso atsakymo.
- R4: įėjimo ėjime `note_dropped` „Lėvikiai“, `identify.offer`; `wrap_turns_max` → pasiūlymas vienąkart;
  `inform_wrap` REFUSAL → uždarymas.
- R5: `handover_offer`, priežastis (`billing_request` / `zmogaus_prasymas`), sargas `no_promise`;
  B – `detect_ticket_consent` ant „O kodėl taip yra?“.
- R6–R8: `end_confirm`, `end_ticket_offer(_repeated)`, `stage._result_with_a_question`.

### Antro rato rezultatai (2026-12-11, kodas `3849f78`, telefono linija)

7 skambučiai (`20261211-132222…0001` – `…133909…0007`). Veikia: priežasties klausimas (#111), telefono
adreso pasiūlymas pirmas (#115), jokio pažado be tiketo (#116), vardo perklausimas po „Ne“, delsa
(mediana 1,6 s, p90 3,1 s; buvo 2,0 / 4,8 s). Neveikia – keturi „Ne“ skaitymai ne tam klausimui:
- **#121** (`…0007`) – „Ne“ į „Išgirdau — Povalas. Ar teisingai?“ gedimo kortelė perskaitė kaip
  „lemputės nedega“ → `router_hung` atmesta → iškart tiketas, perkrovimo nebuvo. Tai Andriaus
  „tikslinau vardą – vėl greitai perėjo į gedimą“.
- **#124** (`…0004`) – vėluojantis „Ne, Tomas, mano vardas“ perskaitytas kaip „ne“ į „Ar dar kuo galiu
  padėti?“ → uždarė; klientas toliau kalbėjo apie mokėjimą ir žmogų. Tai „užbaigė pokalbį“.
- **#123** (`…0006`) – „Nebenoriu meistro“ → užregistravo meistrą.
- **#122** (`…0001`) – vardo pataisymas nuėjo į tiketo telefono klausimą, tikete liko „Koks“.

Papildomi skambučiai: R3 (`…0008`) iš dalies, R8 (`…0009`) ✗ – klausimas po išspręsto gedimo uždarė
pokalbį (#130), trečias „užbaigė pokalbį“ atvejis. Neskambinta: R6 ir R2 savininko kelias – perkelti į gyvą ratą po T31. Juos verta skambinti po #121 pataisymo – R6/R8 eina
per Paulių, o jo vardo taisymas dabar numuša kortelę.

## Pirmas ratas (2026-12-10, `develop` `43b3b03`)

### Prieš skambinant
1. Serveris ir dashboard'as iš pagrindinio checkout'o (`develop`, ≥ `43b3b03`):
   `uv run uvicorn --app-dir chatbot_core src.app.main:app --port 8080`. Ctrl+F5 naršyklėje.
2. **♻ DB šiandien** prieš pirmą skambutį – avarijos OUT001 ETA DB'e pasenusi (12-07), po reset'o
   bus +4 h. ♻ DB dar kartą prieš kiekvieną skambutį, pažymėtą ♻ (skola, tiketai, 🔄/🔌 mutuoja DB).
3. Dashboard'e: `UNDERSTANDING` = `layer` (arba nenustatyta), `VAD_START_SECS` = 0,1,
   `VAD_MIN_VOLUME` = 0,4. „Telefonas“ = `PHONE_LINE=on` (8 kHz imitacija naršyklėje).
4. Numeris – „Testavimas“ skirtuke; „nežinomas“ = `unknown`.
5. Po skambučio: ID iš Archyvo į „Rezultatas“, ✓/✗ ir trumpa pastaba (ką išgirdai keisto).
   Trace analizę ir radinius į [DERINIMO_RADINIAI.md](../demo/DERINIMO_RADINIAI.md) daro sesija.

### Suvestinė

| # | Ką tikrinam | Iš kur | Klientas, numeris | Režimas | Rezultatas (ID, ✓/✗) |
|---|---|---|---|---|---|
| S4a | skolos ginčas: „jau sumokėjau“ → suma → „registruokite“ | T26 | Tomas, +37060020101 ♻ | naršyklė | `…115130…0001` (telefonas) ✓ – suma pataisyta, tiketas; žinia du kartus (#118, #119) |
| S4b | klausimai pasiūlymui, „perjunkite žmogui“, 3× neaišku | T26 | Tomas, +37060020101 ♻ | telefonas | `…131248…0004` ✗ – „Lėviki“ vietoj pasiūlymo (#115); žmogaus prašymas po žinios → pažadas be tiketo (#116, #117) |
| S6a | atsisveikinimas proceso viduryje, „Ar tikrai baigti?“ | T23 | Paulius, +37060020112 ♻ | naršyklė || → antras ratas |
| S6b | „Nebenoriu“ registracijos pasiūlymui (D1) | T23, T26 | Vilma, +37060020104 ♻ | naršyklė || → antras ratas |
| S2a | „Ne, mano vardas Jonas, internetas neveikia“ | T22 | Paulius, +37060020112 ♻ | naršyklė | ⏸ → antras ratas |
| S2b | „Ne, mano vardas Giedrius, ačiū, viso gero“ | T26 | Giedrius, +37060012353 ♻ | naršyklė | `…132427…0005` (telefonas) ✓ – „Ar tikrai baigti?“ → „Taip“ → registracijos pasiūlymas → „Ne“ → `declined` |
| S1a | adresas diktuojant: „Dainų gatvė 5 5“ | T21, T24 | nežinomas → Rasa, Dainų g. 5-5 ♻ | telefonas | `…115639…0003` (Vilniaus g. 29 vietoj Dainų) ✗ – namas per 5 ėjimus, vardas iš namo atsakymo (#113), rezultatas prieš savininko klausimą (#114), delsa iki 10,7 s (#119) |
| S1b | raidės neprašius; abonento kodas | T21, T24 | nežinomas → Greta, Vilniaus g. 31-2 / AB-10106 | naršyklė | ⏸ → antras ratas |
| S3a | neaiški problema → spėjimas → „ne“ → tikroji | T25 | Kęstutis, +37060020110 | naršyklė | `…132746…0006`, `…133137…0007`, `…133426…0008` (telefonas, numeris su tarpu – #120) ✗ – „neveikia“ = internetas (#111), TV neperimama (#112) |
| S3b | pasisveikinimo ciklas („Alio“ ×3) | T24 | Kęstutis, +37060020110 | naršyklė | ⏸ → antras ratas |
| S5a | „Nebenoriu kalbėti“ po žinios | T26 | Tomas, +37060020101 ♻ | naršyklė || → antras ratas |
| S5b | „Taip“ į „Ar dar kuo galiu padėti?“ | T26 | Rasa, +37060020102 ♻ | naršyklė | `…115507…0002` (telefonas) ✓ iš dalies – atsakyta „Ne“, uždarė; „Taip“ kelias netikrintas |
| S7 | „Veikia, o kodėl taip buvo?“ | T23 (S4b) | Paulius, +37060020112 ♻ | naršyklė || → antras ratas |
| S8 | spraga B: „O kodėl taip yra?“ skolos pasiūlymui | T26 atidėta | Tomas, +37060020101 ♻ | naršyklė || → antras ratas |
| S9 | balsas: dvigubas tekstas, ~5,5 s delsa, R5, fantomai | balso skola | visuose | – | (sesija iš `call_timeline.jsonl`) |

Eilė: S4a → S4b → S6a → S6b → S2a → S2b → S1a → S1b → S3a → S3b → S5a → S5b → S7 → S8.
Jei laiko mažai: **S4a, S4b, S6a, S6b, S2a, S2b** – būtini.

---

## S4a – skolos ginčas su suma (naršyklė, +37060020101 ♻)

Tomas Vaitkus, Šiauliai, Tilžės g. 60-3; internetas sustabdytas, skola 49,98 € (2026-07 ir 08).

- **Tu:** „Neveikia internetas.“ → adresas „Taip“ → „Tomas“ → „Taip“.
- Po žinios apie sustabdytą paslaugą: **Tu:** „Bet aš jau sumokėjau.“
- **Agentas turi:** „Suprantu. Kad atsakingas asmuo galėtų rasti jūsų mokėjimą, pasakykite — kada
  mokėjote, kokiu būdu…, kokią sumą?“ (vienas klausimas).
- **Tu:** „Praeitą savaitę, banku, penkiasdešimt eurų.“
- **Agentas turi:** „Ar teisingai supratau — mokėjote 50 €?“ → **Tu:** „Taip.“ → „Ačiū… Jūsų mokėjimo
  (…) sistemoje nematau… ar registruoti?“ → **Tu:** „Registruokite.“ → numeris → laikas → tiketas.
- **Nepavyko, jei:** suma neperklausta arba tikete nėra 50 € / „banku“; „Registruokite“ nepradeda
  registracijos; pasiūlymas kartojamas po aiškaus „taip“; angliški žodžiai.
- **Trace:** `debt_news` → `debt_facts` → sumos patikra (`debt_check_asked_turn`) → `debt_offer`
  YES; tiketo `debt_claim`.

## S4b – klausimai pasiūlymui, prašymas žmogaus (telefonas, +37060020101 ♻)

- Iki pasiūlymo kaip S4a, tik į detalių klausimą: **Tu:** „Nežinau, neatsimenu.“
- Į „…ar registruoti?“ **Tu:** „O kiek tiksliai esu skolingas?“
- **Agentas turi:** atsakyti iš faktų arba sąžiningai pasakyti, kad sumos nemato, ir **vėl paklausti**,
  ar registruoti.
- **Tu:** „Perjunkite mane su žmogumi.“
- **Agentas turi:** gyvai neperjungia; paaiškina, kad perduos klausimą per registraciją, ir eina į
  registraciją arba perklausia.
- Jei liko laiko – antras skambutis tam pačiam numeriui: į pasiūlymą tris kartus neaiškiai („Nu…“,
  „Hmm, nežinau“, „Ką?“).
- **Agentas turi:** du kartus perklausti („…taip ar ne?“), trečią kartą: „Gerai, kol kas
  neregistruoju — jei norėsite… Ar dar kuo galiu padėti?“; tiketo nėra.
- **Nepavyko, jei:** klausimas užregistruoja tiketą be sutikimo; neaiškus atsakymas tampa „ne“;
  pasiūlymas kartojamas be galo; agentas žada sujungti „dabar“.
- **Trace:** `debt_offer` QUESTION / OTHER_ANSWER handleriai, `debt_offer_explain_max`,
  `debt_offer_clarify_max`, `debt_offer="unanswered"`.

## S6a – atsisveikinimas proceso viduryje (naršyklė, +37060020112 ♻)

Paulius, Vilniaus g. 33-2, pakibęs routeris.

- **Tu:** „Neveikia internetas.“ → „Taip“ → „Paulius“ → „Taip“.
- Kai agentas paprašo perkrauti routerį: **Tu:** „Gerai, ačiū, viso gero.“
- **Agentas turi:** „Gedimo dar neišsprendėme ir jis neužregistruotas. Ar tikrai norite baigti
  pokalbį?“
- **Tu:** „Ne, palaukit, darau.“ → **Agentas turi:** tęsti nuo to paties žingsnio, nekartodamas visko.
- *spausk 🔄 Routeris* → **Tu:** „Perkroviau.“ → agentas tikrina ir klausia, ar veikia.
- **Tu:** „Nežinau, nebenoriu kalbėti.“
- **Agentas turi:** dar kartą „Ar tikrai…?“ arba mandagiai uždaryti – bet ne tęsti diagnozę kaip
  nieko negirdėjęs.
- **Nepavyko, jei:** „viso gero“ uždaro iškart be klausimo; „Ne, palaukit“ uždaro; po „Ne“ agentas
  pradeda iš naujo (adresas, vardas).
- **Trace:** `end_confirm` (NO → tęsti, REFUSAL `stop` → baigti), Case žingsnis nepasikeitė.

## S6b – „Nebenoriu“ registracijos pasiūlymui (naršyklė, +37060020104 ♻)

Vilma, S. Dariaus ir S. Girėno g. 25-45, linija nutrūkusi iki buto → tiketas.

- **Tu:** „Neveikia internetas.“ → adresas → „Vilma“ → atsakinėk į lempučių / laido klausimus
  („Lemputės dega“, „Laidas įkištas, perkišau, nepadėjo“).
- Kai agentas pasako išvadą ir klausia, ar registruoti meistrą: **Tu:** „Nebenoriu.“
- **Agentas turi:** vieną kartą perklausti (paaiškinti, kad be registracijos niekas neatvažiuos), ir
  po antro „Ne, nereikia“ – mandagiai uždaryti be tiketo.
- **Nepavyko, jei:** registruoja tiketą; perklausia daugiau nei kartą; „Nebenoriu“ nesuprastas.
- **Trace:** `end_ticket_offer` REFUSAL → `end_ticket_offer_repeated` (jei `case_owes_ticket`) arba
  `declined`. Pažymėti, kuriuo keliu (T26: D1 kelias retas – `ticket_first`).

## S2a – vardo pataisymas su problema (naršyklė, +37060020112 ♻)

- **Tu:** „Neveikia internetas.“ → „Taip“ → „Paulius.“
- **Agentas:** „Išgirdau — Paulius. Ar teisingai?“ → **Tu:** „Ne, mano vardas Jonas, internetas neveikia.“
- **Agentas turi:** vardą pakeisti į Jonas (kreiptis „Jonai“), mandagiai patikslinti, kad sutartis
  kitu vardu („gal sudaryta šeimos nario?“), ir eiti į diagnozę.
- **Tu:** „Taip, žmonos.“ → toliau iki perkrovimo; gali baigti 🔄 + „Veikia.“
- **Nepavyko, jei:** vardas lieka Paulius arba tampa „Internetas“; klausia vardo iš naujo;
  „internetas neveikia“ dingsta ir agentas klausia „kas neveikia?“.
- **Trace:** `name_confirm` NO + `new_value`, `caller_name` part `name`.

## S2b – pataisymas su atsisveikinimu (naršyklė, +37060012353 ♻)

Giedrius, Vilniaus g. 29, miręs routeris.

- **Tu:** „Neveikia internetas.“ → „Taip“ → „Gedas.“ (tyčia kitaip)
- **Agentas:** „Išgirdau — Gedas. Ar teisingai?“ → **Tu:** „Ne, mano vardas Giedrius, ačiū, viso gero.“
- **Agentas turi:** išlaikyti vardą Giedrius ir paklausti „Ar tikrai norite baigti pokalbį?“ (gedimas
  neišspręstas) arba mandagiai uždaryti, kreipdamasis „Giedriau“.
- **Tu:** „Taip.“ → uždaro.
- **Nepavyko, jei:** vardas tampa „Viso“ / „Ačiū“ / lieka „Gedas“; atsisveikinimas ignoruojamas.
- **Trace:** `caller_name` su goodbye (T26 peržiūros radinys 2), `end_confirm`.

## S1a – adresas diktuojant (telefonas, nežinomas numeris ♻)

Ieškomas klientas: Rasa, Šiauliai, Dainų g. 5-5 (avarija OUT001).

- **Tu:** „Neveikia internetas.“ → **Agentas:** klausia adreso.
- **Tu:** „Dainų gatvė penki penki.“
- **Agentas turi:** „Ar teisingai supratau — Šiauliai, Dainų g., namas 5, butas 5?“ (vienas
  patvirtinimas, be sąrašo) → **Tu:** „Taip.“ → vardas „Rasa“ → žinia apie avariją su laiku ateityje.
- Antras bandymas (jei liko laiko): „Dainų penki, butas penkiasdešimt penki.“ → turi perklausti
  „namas 5, butas 5“, o ne „buto 55 neradau“.
- **Nepavyko, jei:** namas 55 / 52; agentas skaito butų sąrašą; apie avariją prieš adreso
  patvirtinimą; ratas be išeities.
- **Trace:** `ident_part` → `reading_confirm` → `ident_confirm` YES; ASR tekstas skaičių vietoje.

## S1b – raidės neprašius; abonento kodas (naršyklė, nežinomas numeris)

Ieškomas klientas: Greta, Šiauliai, Vilniaus g. 31-2, kodas AB-10106.

- **Tu:** „Neveikia internetas.“ → į adreso klausimą: „Vilniaus gatvė, V kaip Vilnius, I kaip Ignas,
  L kaip Linas, trisdešimt vienas.“
- **Agentas turi:** suprasti gatvę Vilniaus ir namą 31 → klausti buto / patvirtinti.
- Antras skambutis: į adreso klausimą „Nežinau tiksliai, bet turiu abonento kodą.“ → kodas
  „A B vienas nulis vienas nulis šeši“.
- **Agentas turi:** rasti klientą ir paklausti „ar paslauga neveikia adresu Vilniaus g. 31-2?“.
- **Nepavyko, jei:** raidės tampa gatve („V“, „Ignas“), namas dingsta; kodas neatpažįstamas
  du kartus iš eilės.
- **Trace:** spelling (I86 analogas), `ident_code`.

## S3a – problemos vartai (naršyklė, +37060020110)

Kęstutis, Bubių k., Aušros g. 8, internetas + IPTV, linija sveika.

- **Tu:** „Laba diena, kažkas pas mane negerai su tuo jūsų daiktu.“
- **Agentas turi:** paklausti, kas neveikia, arba spėti: „Ar gerai suprantu – …?“
- Jei spėja: **Tu:** „Ne.“ → **Agentas turi:** to paties spėjimo nebekartoti, klausti, kas neveikia.
- **Tu:** „Televizorius nerodo nė vieno kanalo.“ → adresas, vardas → TV kelias (be interneto žingsnių).
- **Nepavyko, jei:** po „Ne“ spėja tą patį; „Nežinau“ laikomas „ne“; problema tampa internetu.
- **Trace:** `guess_asked`, `guess_denied`, `intake.problem_denied`, `problem` Expectation kind.

## S3b – pasisveikinimo ciklas (naršyklė, +37060020110)

- **Tu:** „Alio.“ → agentas: „Kuo galiu padėti?“ → **Tu:** „Alio?“ → „Alio, girdit?“
- **Agentas turi:** neklausti „Kuo galiu padėti?“ be galo; po ribos – „Supratau. Kadangi nepasakėte,
  kas neveikia…“ ir uždaryti.
- **Nepavyko, jei:** ciklas ilgesnis nei `problem_gate_max_turns`; agentas uždaro po pirmo „Alio“.
- **Trace:** `problem_gate_max_turns`, `no_problem_goodbye`.

## S5a – „Nebenoriu kalbėti“ po žinios (naršyklė, +37060020101 ♻)

- **Tu:** „Neveikia internetas.“ → „Taip“ → „Tomas“ → „Taip“ → žinia apie skolą.
- **Tu:** „Gerai, supratau. Nebenoriu kalbėti.“
- **Agentas turi:** mandagiai atsisveikinti ir uždaryti (`informed_debt`, be tiketo).
- **Nepavyko, jei:** „noriu“ suprastas kaip noras tęsti; agentas klausia „kuo dar galiu padėti?“.
- **Trace:** `debt_news` / `inform_wrap` → uždarymas (`closed_this_turn`).

## S5b – „Taip“ į „Ar dar kuo galiu padėti?“ (naršyklė, +37060020102 ♻)

Rasa, Dainų g. 5-5, registruota avarija.

- **Tu:** „Neveikia internetas.“ → „Taip“ → „Rasa“ → žinia apie avariją.
- Kai agentas: „Ar dar kuo galiu padėti?“ → **Tu:** „Taip.“
- **Agentas turi:** paklausti, kuo (ne atsisveikinti, ne kartoti žinios).
- **Tu:** „O kada tiksliai sutvarkysit?“ → atsako iš faktų (ETA) → „Ne, ačiū, viso gero.“ → uždaro.
- **Nepavyko, jei:** „Taip“ uždaro skambutį; žinia pakartojama visa; ETA praeityje.
- **Trace:** žymuo `wrap/anything_else`, `inform_wrap` YES → `wants_more`.

## S7 – rezultatas su klausimu (naršyklė, +37060020112 ♻)

- Kaip S6a iki perkrovimo, be atsisveikinimo. *spausk 🔄 Routeris* → **Tu:** „Perkroviau.“
- **Agentas:** pasako, ką rodo linija, klausia, ar veikia → **Tu:** „Veikia, o kodėl taip buvo?“
- **Agentas turi:** pasakyti, kodėl (pakibęs routeris), ir uždaryti `resolved` be tiketo.
- **Nepavyko, jei:** klausimas ignoruojamas; „veikia“ dingsta ir agentas klausia dar kartą; atsakymas
  iš žinių bazės be sąsajos su gedimu.
- **Trace:** `stage._result_with_a_question` (`question_mid_case` / `answer_with_result`).

## S8 – spraga B (naršyklė, +37060020101 ♻)

Žinoma, atidėta T26: „taip“ klausimo viduje skaitomas kaip sutikimas.

- Kaip S4a iki „…ar registruoti?“ → **Tu:** „O kodėl taip yra?“
- **Agentas turi (norima):** paaiškinti / perduoti klausimą ir **vėl paklausti**, ar registruoti.
- **Tikėtina dabar (✗):** pradeda registraciją (klausia numerio).
- Po to, jei registruoja: „Palaukit, aš nesutikau.“ – pažiūrėti, ar atšaukimas veikia.
- **Trace:** `debt.read_debt_offer` → `detect_ticket_consent` → `start`.

## S9 – balsas (visuose skambučiuose)

Sesija matuoja iš `call_timeline.jsonl`; tu tik pažymėk pastaboje, jei išgirdai:
- tą patį sakinį du kartus iš eilės (dvigubas tekstas);
- ilgą tylą (~5 s ir daugiau) po tavo atsakymo;
- vardo žingsnis (R5) keistas – agentas klausia vardo dukart arba praleidžia;
- agentas atsako į tai, ko nesakei (ASR fantomas).
