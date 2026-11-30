# Gyvi skambučiai — T06 ir T07 patikra

T06 (trumpas „taip“, nauji VAD parametrai) ir T07 (faktų konflikto klausimas) padengti testais ir eval
(D8d, D8e, R4 — 3/3), bet gyvai nepatikrinti. Testai garso nemato: VAD slenksčiai, telefono linija ir
ASR fantomai matomi tik gyvame skambutyje. Formatas kaip [GYVI_SKAMBUCIAI_T05.md](GYVI_SKAMBUCIAI_T05.md):
**Tu** = ką sakai, **Agentas turi** = ko tikimės (ne pažodžiui), **Nepavyko, jei** = ką žymėti kaip ✗.

## Prieš skambinant
1. Serveris ir dashboard'as: `uv run uvicorn --app-dir chatbot_core src.app.main:app --port 8080`.
2. ♻ **DB** dashboard'e prieš pirmą skambutį (skola, tiketai iš naujo).
3. Dashboard'e patikrink, kad `VAD_START_SECS` = 0,1 ir `VAD_MIN_VOLUME` = 0,4 (T06 numatytos).
4. Po skambučio: ID iš Archyvo į stulpelį „Rezultatas“, ✓/✗ ir pastaba. ✗ atveju — naujas įrašas
   `../demo/DERINIMO_RADINIAI.md` su skambučio ID. Logus (`call_timeline.jsonl`) peržiūri Patarėjas.

## Suvestinė

| # | Ką tikrinam | Kodėl | Skambutis | Režimas | Rezultatas (ID, ✓/✗) |
|---|---|---|---|---|---|
| S1 | trumpi „taip“ agento sakinio gale — iš pirmo karto | T06 tikslas; 11-27 „taip“ dingo | ⑫ Ginčijama skola, +37060020101 | naršyklė | |
| S2 | tas pats telefono linijoje | VAD parinktas iš naršyklės; telefone — kitas garsas | ⑫, +37060020101 | telefonas || `…151600…0002` ✗ — „taip“ 33 s dingo (#101); ir fantomas (#102) |
| S3 | trumpas „ne“ ir „Teisingai“ sukąstas | „Teišk.“ neturi tapti vardu (#85, #95) | ① Skola, +37060020101 | telefonas | |
| S4 | tyla — ASR fantomai nejudina pokalbio | jautresnis VAD įleidžia ~13 fantomų / 28 skambučių | ⑧ Pakibęs routeris, +37060020112 | telefonas | |
| S5 | TV fone — agento aidas ir triukšmas netampa ėjimu | jautresnis VAD neturi pabloginti aido apsaugos | bet kuris, TV fone | naršyklė | |
| S6 | „Aš mokėjau“ → „Mokėjau“ → „Registruokit“ | T07: 11-27 incidentas (#100) | ⑫, +37060020101 | naršyklė | |
| S7 | „Mokėjau 50 eurų“ — suma tikete | T07: tas pats kelias su suma | ⑫, +37060020101 | naršyklė | |
| S8 | tikras faktų prieštaravimas paklausiamas žmonių kalba | T07 neturi išjungti tikrų konfliktų | ⑦ Miręs routeris, +37060012353 | naršyklė | |

Eiliškumas: S1 → S6 (vienas skambutis gali padengti abu) → S2 → S3 → S4 → S7 → S8 → S5.
Jei laiko mažai: S1, S2, S6 — būtini; kiti — kai bus laiko.

---

## S1 — trumpi „taip“ (naršyklė)

Tikslas — bent 3 trumpi „taip“ iš eilės, kiekvienas pasakytas **agentui dar baigiant sakinį**
(paskutinis skiemuo), kaip 11-27 15:43.

- **Tu:** „Neveikia internetas.“
- **Agentas:** „…ar skambinate dėl Tilžės g. 60, butas 3?“ → **Tu:** „Taip.“ (trumpai, agento gale)
- **Agentas:** „…koks jūsų vardas?“ → **Tu:** „Petras.“
- **Agentas:** „Išgirdau — Petras. Ar teisingai?“ → **Tu:** „Taip.“
- Po žinios apie skolą: „Bet aš mokėjau.“ → detalių klausimas → „Nežinau.“ → „Ar registruoti?“ → **Tu:** „Taip.“
- **Agentas:** „Ar tiks numeris, iš kurio skambinate?“ → **Tu:** „Taip.“
- **Agentas turi:** po kiekvieno „taip“ atsakyti per ~2–3 s, nelaukdamas, kol pakartosi.
- **Nepavyko, jei:** bent vienas „taip“ dingsta (agentas tyli ~5 s ar perklausia „Ar teisingai?“), arba
  „Tai…“ / „Taip…“ perskaitomas ne kaip „taip“.
- Pastaba Patarėjui: iš `call_timeline.jsonl` pamatuoti `vad_stop → agent_start` (T06 radinys 2 — VAD
  pabaigos delsa).

## S2 — tas pats telefono linijoje

- Kaip S1, **telefono režimu** (8 kHz).
- **Nepavyko, jei:** kaip S1. Papildomai žymėk, jei agentas atsako į tai, ko nesakei.

## S3 — trumpas „ne“ ir sukąstas „teisingai“ (telefonas)

- **Tu:** „Neveikia internetas.“ → „Taip.“ (adresas) → „Tomas.“
- **Agentas:** „Išgirdau — Tomas. Ar teisingai?“ → **Tu:** „Ne.“ (trumpai)
- **Agentas turi:** paklausti vardo iš naujo.
- **Tu:** „Tomas.“ → „Ar teisingai?“ → **Tu:** greitai, nukąstai „Teisingai.“ (kaip „teišk“)
- **Agentas turi:** priimti kaip „taip“ → „Malonu, Tomai!“ ir žinia apie skolą.
- **Nepavyko, jei:** „ne“ dingsta; vardas tampa „Teišk“ / „Teis“; klausiama, ar „Teišk“ yra savininkas.

## S4 — tyla ir fantomai (telefonas)

- **Tu:** „Neveikia internetas visuose įrenginiuose.“ → adresas „Taip“ → vardas „Paulius“ → „Taip“.
- Kai agentas paprašo perkrauti routerį: **tylėk ~15 s** (nieko nesakyk, nekvėpuok į mikrofoną).
- Tada: „Perkroviau, internetas atsirado.“ (prieš tai dashboard'e „🔄 Routeris“).
- **Agentas turi:** tylos metu nepereiti prie kito žingsnio ir nekalbėti apie tai, ko nesakei; nebent
  vieną kartą paklausti, ar jau perkrovėte.
- **Nepavyko, jei:** tylos metu Archyve atsiranda kliento ėjimai (pvz. „Herbdyk.“, „Geriausias.“) ir
  agentas į juos atsako ar pajuda žingsniu.

## S5 — TV fone (naršyklė)

- Pakartok [GYVI_SKAMBUCIAI_T05.md](GYVI_SKAMBUCIAI_T05.md) #63: TV ~1–2 m nuo mikrofono, po pasisveikinimo
  ketvirtį minutės tylėk, tada „Neveikia internetas.“ ir toliau įprastai.
- **Kodėl dar kartą:** T06 VAD jautresnis — reikia įsitikinti, kad aido apsauga nesusilpnėjo.
- **Nepavyko, jei:** kliento ėjimuose yra agento paties sakinys arba agentas pradeda diagnozę be tavo žodžių.

## S6 — skolos ginčas be sumos (naršyklė)

- **Tu:** „Neveikia internetas.“ → „Taip“ → „Tomas“ → „Taip“.
- Po žinios apie skolą: **Tu:** „Aš mokėjau.“
- **Agentas turi:** „…kada mokėjote, kokią sumą ir kokiu būdu…?“
- **Tu:** „Mokėjau.“
- **Agentas turi:** paklausti detalių dar kartą arba pasiūlyti registruoti. Jokio „Norėčiau patikslinti
  dėl …“, jokių angliškų žodžių („restored“, „paid“).
- Kai paklausia „Ar registruoti?“: **Tu:** „Registruokit.“
- **Agentas turi:** pereiti į registraciją (numeris, laikas) → tiketas.
- **Nepavyko, jei:** pasigirsta „restored“ / „paid“ / „pirmiau supratau … o dabar …“, arba „Registruokit“
  nepradeda registracijos.

## S7 — skolos ginčas su suma (naršyklė)

- Kaip S6, bet į detalių klausimą: **Tu:** „Mokėjau penkiasdešimt eurų banku.“
- **Agentas turi:** perklausti sumą („…mokėjote 50 €?“) arba ją priimti, tada siūlyti registruoti.
- **Tu:** „Taip, registruokit.“ → kontaktai → tiketas.
- **Nepavyko, jei:** konflikto klausimas apie internetą; tikete nėra 50 € ar „banku“.

## S8 — tikras prieštaravimas (naršyklė)

- **Tu:** „Neveikia internetas.“ → adresas, vardas → kai klausia apie lemputes: „Jokia lemputė nedega.“
- Kitame ėjime (pvz. atsakydamas apie maitinimą): „Palaukit, dabar lemputės dega.“
- **Agentas turi:** paklausti lietuviškai, pvz. „…pirmiau supratau, kad lemputės nedega, o dabar — kad
  lemputės dega. Kaip yra iš tiesų?“ → **Tu:** „Dega.“ → toliau pagal atsakymą.
- **Nepavyko, jei:** klausime angliški ar vidiniai žodžiai („lights“, „on“, „off“); prieštaravimas
  nepastebimas ir eiga tęsiama kaip nedegant; tas pats klausimas kartojamas po atsakymo.
