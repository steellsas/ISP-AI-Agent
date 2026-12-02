# T09 — Fazė su tikslu: identifikacija variklio rankose

**Būsena:** retro · **Šaka:** `feat/phase-owned-identification` · **ROADMAP:** P1 (architektūra, po gyvų skambučių 2026-11-30) · **Modelis:** Opus

## Tikslas
Agentas kiekvienoje fazėje žino savo tikslą, ką jau turi ir ko trūksta, ir neskuba: renka informaciją,
analizuoja, nusprendžia; kas suprasta netiksliai — patikslina. Šioje užduotyje tai įgyvendinama
identifikacijai: kol klientas nerastas ir nepatvirtintas, agentas nekalba apie nieką kitą ir kantriai
siaurina adresą (vietovė → gatvė → namas → butas).

## Kodėl
Gyvas skambutis 2026-11-30 (`logs/sessions/20261130-151147-034767-0001`, nežinomas numeris; radiniai
#105–#110 `docs/demo/DERINIMO_RADINIAI.md`):
- pirmas sakinys „Ne iki internetos Dainų gatvė“ — adresas pasakytas prieš adreso klausimą, todėl variklio
  patvirtinimas neįsijungė (`head.py` reikalauja `s.intake.anamnesis_asked`), o identifikaciją perėmė
  `identification.free_reply` (`stage.py::_stage_plan`) — LLM be tikslo;
- `resolve_address` rado CUST102, bet patvirtinimo klausė LLM, todėl „Taip.“ niekur nenuėjo; kortelėje liko tik
  „Problem type: internet_down“, ir LLM klausė „Ar mane girdite?“, vardo, lempučių, kabelių;
- RAG troubleshooting tekstas („Žingsnis 3…“) pateko į kortelę prieš identifikaciją;
- vardai „Tomas“, „Rasa, manau vardas“ nepaimti, `caller_name` uždarytas žodžiu „dega.“.

Kodo būklė: didelė dalis ciklo jau yra, bet išbarstyta ir dažnai neįsijungia:
- `crm_mcp/tools/address_resolver.py` grąžina kiekvienos adreso dalies būseną (`ok`, `derived`, `ambiguous`,
  `not_found`, `not_in_city`, `unclear`, `required`), bet ką daryti toliau pasako `hint` tekstas, kurį skaito LLM;
- variklio laiptai `decide/rules/identification.py` (`_place_only`, `_after_place`, `_street_again`,
  `spell_mode`, abonento kodas) gated `anamnesis_asked` ir `problem_type`;
- ribos `address_resolve_failures_max`, `ident_max_empty_turns`, `account_code_miss_max` skaičiuoja bandymus,
  ne pažangą, ir uždaro skambutį;
- gatvė nerasta be miesto → „patikslink gatvę“, paieška nesiaurinama nuo vietovės;
- `prompts/skills/ask_identity.md` remiasi kortelės PLAN GOAL, kurio `free_reply` neduoda.

ARCHITECTURE §14 skola: „Phase is derived and shadowed, not owned — rules still move phases“.

## Apimtis
- Daroma:
  1. **ADR „Fazė su tikslu“** (vėliau D-23 `docs/DECISIONS.md`) visoms fazėms: intake (dėl ko skambina) →
     identifikacija → analizė (hipotezės, gedimas) → sprendimas. Kiekviena fazė turi tikslą, užrašus (ką turime /
     ko trūksta), kelius iki tikslo ir išėjimą, kai keliai išsemti. Principas visoms fazėms: surinkti → analizuoti
     → nuspręsti; netiksliai suprasta — patikslinti. Riba — pažanga, ne bandymų skaičius. Andriaus sprendimai:
     - informacija, pasakyta ne savo fazėje, įrašoma į užrašus ir prieš naudojant patvirtinama
       („Minėjote Dainų gatvę — ar dėl šio adreso skambinate?“);
     - intake: klausinėja, kol aišku, dėl ko skambina; nepavykus — tiketas „neaiškus gedimas“ su tuo, ką girdėjo;
     - analizė / sprendimas: pereina visus kortelės kelius; trūkstamą faktą bando sužinoti kitu klausimu, kita
       formuluote ar telemetrija; pasiduodant — santrauka klientui („patikrinome X, nepavyko sužinoti Y, tikėtina Z“);
       meistras registruojamas **tik klientui sutikus**; kai neaišku, ką meistrui daryti — automatinis tiketas su
       „padaryta / išsiaiškinta / neaišku“, support'as perskambina kitą dieną;
     - identifikacijai nepavykus — **variantas A**: kreipimasis „neidentifikuotas klientas“ su numeriu, adresu, kaip
       jį girdėjome, ir problema; žmogus perskambina.
     ADR skyrius **„Kur LLM padeda varikliui suprasti“** (žr. žemiau). Įgyvendinama tik identifikacija; kitos fazės —
     atskiros užduotys po ADR.
  2. **Užrašai:** viskas, kas pasakyta bet kurioje fazėje (adresas, vardas, simptomai), įrašoma; prieš naudojant —
     patvirtinama.
  3. **Adreso kortelė** (variklis ją pildo kiekvieną ėjimą; ją mato variklis ir LLM):
     ```
     ADRESAS
       vietovė:  Ginkūnai (Šiaulių r.)  — patvirtinta
       gatvė:    Žeimių g.              — patvirtinta
       namas:    15                     — išgirsta, nepatvirtinta
       butas:    —                      — reikia (šiuo adresu sutartis bute)
       TIKSLAS:  patvirtinti namą 15, tada paklausti buto
     ```
  4. **Variklio adreso būsenų mašina** pagal resolver'io `resolution` būsenas (ne pagal `hint` tekstą):
     - gatvė keliose vietovėse → „Kuriame mieste ar kaime?“;
     - gatvė nerasta → vietovės klausimas, tada gatvės paieška **tik toje vietovėje** su laisvesniu slenksčiu ir
       2–3 variantų pasiūlymu (naujas resolver'io kelias). Pvz. Šiaulių r. → kaimas → Ginkūnai → Žeimių g. → namas → butas;
     - neaiški vietovė („Šiauliai“ ar „Šiaulių rajonas“) → patikslinama;
     - neaiški gatvė → „Ar Žeimių, ar Žemaitės?“;
     - neaiškiai padiktuota → pasakoma, ką išgirdo, ir prašoma pakartoti po vieną dalį; toliau — vietovė, paraidžiui
       (`spell_mode`), numeriai po vieną skaitmenį;
     - kiekviena atpažinta dalis patvirtinama vieną kartą ir nebeklausiama.
  5. Variklis renkasi, **ko** klausti; LLM tik suformuluoja pagal `ask_identity` skill'ą ir negali pridėti kito
     klausimo ar fakto. Klausimas ne pagal tikslą → atmetamas, sakoma fiksuota frazė (`phrases.yaml`).
     Jokio `identification.free_reply`, gedimo klausimų ar RAG, kol klientas neidentifikuotas.
  6. **Pažanga, ne skaičius:** nauja ar patvirtinta adreso dalis — pažanga, skaičiukai iš naujo. Dalinis adresas
     niekada neužbaigia pokalbio. Uždaroma tik po daug ėjimų be jokios naujos informacijos (saugiklis) → variantas A.
     Jei `create_ticket` be `customer_id` neveikia — sustoti ir pateikti variantus.
  7. Vardas paimamas iš bet kurio ėjimo („Rasa, manau, vardas“) ir patvirtinamas.
  8. Smulkūs supratimo taisymai iš skambučių: „Nėra lemputės šviečiai“ = `lights=off`; „Pink“ / „Tenki“ = 5;
     „Mhm“ = taip; „liepos“ formos („Lėpos“) mokėjimo mėnesyje.
  9. Vėliava `PHASE_OWNED=identify`; senas kelias lieka, kol eval parodys, kad naujas ne blogesnis.
- Nedaroma: intake, analizės ir sprendimo fazių įgyvendinimas; paieška pagal vardą, pavardę, asmens kodą ar
  telefoną (vėliau); abonento kodo kelias lieka koks yra; balso įvestis (T08).

### Kur LLM padeda varikliui suprasti (ADR skyrius; identifikacijoje — 1, 2, 4, 6)
LLM grąžina **signalą su pasitikėjimu**; variklis jį tikrina (registras, telemetrija, kortelė) ir patvirtina su
klientu. LLM niekada nerenka veiksmo, neišgalvoja fakto ir nesako paskyros duomenų.
1. Adreso dalių ištraukimas iš iškraipyto diktavimo („Ne iki internetos Dainų gatvė“ → gatvė „Dainų“) — kandidatai
   registrui.
2. Laisvo atsakymo priskyrimas atviro klausimo atsakymų rūšiai (taip / ne / nauja reikšmė / klausimas /
   atsisakymas / atsisveikinimas), kai taisyklės neatpažįsta.
3. Skambučio priežastis ir simptomai iš ilgo pasakojimo (intake).
4. Ne savo fazės faktai užrašams (vardas pradžioje, adresas su problema).
5. Prieštaravimų ir nesusipratimų pastebėjimas („nesupratau“, „ką tai reiškia“) → kita formuluotė.
6. Klausimo formulavimas pagal variklio tikslą ir kortelę.
Prompt'ų pakeitimai — tik su Andriaus pritarimu, įrašomi į `docs/review/PROMPTAI.md`.

## Atlikta, kai
- [ ] ADR ir būsenų mašinos schema parodytos Andriui ir patvirtintos **prieš** kodą
- [ ] 1-ojo skambučio scenarijus: patvirtintas adresas → vardas; jokių lempučių / RAG prieš identifikaciją
- [ ] testas kiekvienai `resolution` būsenai ir kiekvienai atsakymo rūšiai (taip, ne, nauja reikšmė, klausimas,
      atsisakymas, atsisveikinimas, padėtas ragelis) + ėjimas po jo
- [ ] testas: miestas, gatvė, namas yra, buto nėra, daug ėjimų → pokalbis nebaigiamas, buto klausiama kitais žodžiais
- [ ] testas: LLM klausia ne pagal tikslą → atmesta, fiksuota frazė
- [ ] testas: identifikacija nepavyko → kreipimasis „neidentifikuotas klientas“ (variantas A)
- [ ] eval scenarijus: Ginkūnų siaurinimas (Šiaulių r. → Ginkūnai → Žeimių g.)
- [ ] testai žali (`uv run pytest`), ruff švarus
- [ ] eval su `PHASE_OWNED=identify` ne blogesnis už 147/153 (paleidžia Andrius)
- [ ] D-23 `docs/DECISIONS.md`, ARCHITECTURE §4.2 ir §14 atnaujinti, radiniai #105–#110 pažymėti, STATUS.md

## Sprendimai eigoje
- 2026-12-01, Andrius pritarė planui (ADR D-23 juodraštis + identify būsenų mašina) prieš kodą.
- **Variantas A = kontaktinis įrašas**, ne tiketas: `unidentified_reason=callback_requested`,
  `needs_review`, summary su numeriu, adresu kaip girdėtas ir problema. Tiketo be `customer_id`
  šiandien neleidžia DB (`NOT NULL`), CRM patikra ir `requires: identified`; D-14 lieka.
- **Patvirtinimas: aidas + galutinis „taip“.** Registre vienareikšmiškai rasta dalis pakartojama
  kitame klausime (nepataisė = patvirtinta); atskiras „ar teisingai?“ — spėtai daliai (fuzzy, iš
  variantų, iš užrašų) ir visam adresui prieš commit.
- **„Mhm“ = taip tik identifikacijos patvirtinimuose** (adresas, vardas); pasiūlymuose lieka
  „ne sutikimas“ (STRUKTURA_V3, 2026-10-14).
- **Naujas LLM skaitytuvas** `sensors/ident_reader.md` — tik kai taisyklės nieko neperskaitė;
  prompto tekstas rodomas Andriui prieš įrašant.
- „Pink“ / „Tenki“ → 5 taisoma agento pusėje (`locales/lt/lang.py`), ne `adapters/asr/` (T08).
  Žemėlapis `misheard_numbers` taikomas kiekvienam `normalize_numbers` (ne tik laukiant numerio):
  šie žodžiai lietuviškai nieko kito nereiškia, o konteksto žymė būtų reikalavusi keisti visus
  kvietėjus.
- Eigoje: `address_yes` turi „jo“, kuris randamas ir „ra**jo**nas“ viduje — naujame kelyje „taip“
  skaitomas tik kaip žodis (`ident_yes_words`); senas kelias nekeistas.
- Paraidžiui: trečias gatvės klausimas (`ask_street_3`) prašo raidžių; raidės skaitomos tik
  sakinyje su „kaip“, o ne per `spell_mode` (kitaip „Taip“ tapdavo „Tilžės g.“, o skaičiai
  nebūdavo perskaitomi).
- Variantas A tik kai **girdėta bent viena adreso dalis** ir numeris matomas; atsisakius ar nieko
  negirdėjus — esama `no_location_goodbye` (`caller_refused`). Paslėptas numeris — frazė
  „paskambinkite dar kartą“ (numerio neklausiama — žr. Rezultatą, likę darbai).
- Formuluotės kartojasi ratu (`ask_*`, `ask_*_2`, `ask_*_3`), kad pakartotas klausimas visada
  skambėtų kitaip.

## Rezultatas
Commit'ai (`develop...feat/phase-owned-identification`):
- `dda2388` būsena ir sutarti sprendimai
- `cc85d28` D-23 „Fazė su tikslu“
- `d419fc7` resolver'is: gatvė siaurinama žinomoje vietovėje (`loose_street`)
- `485e3b7` identify fazė už `PHASE_OWNED=identify`
- `990b274` ARCHITECTURE §4.2/§14, radiniai #105–#110, STATUS
- `2b02f16` `ident_reader` sensor ir `identify_step` skill
- `dc95181` ARCHITECTURE §8
- `fe683f8` `/code-review high` radinių taisymai (8 iš 8)

Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...feat/phase-owned-identification

Patikra: `pytest` 2625 passed, 0 failed; `ruff check` ir `ruff format --check` švarūs.

Sujungta: PR #158 (fazė), #161 (I10 patikra priima „dėl šio adreso“), #162 (pasiūlymo kantrumas).

Eval su `PHASE_OWNED=identify` po #158: 247/307, 23 kritimai. Priežastis: po `identify.offer` bet
koks atsakymas, kuris nebuvo „taip“ ar „ne“ (pvz. „prieš valandą dingo“), pasiūlymą numesdavo visam
skambučiui, o vardas ar rolė („Petras, nuomininkas“) tapdavo gatve → „Tokios gatvės neradau“.
Pataisa #162 (`dd770fb`): pasiūlymas paklausiamas dar kartą (`ident_offer_asks_max`), vėlyvas „taip“
patikrinamas, „dėl šito adreso“ jį priima, anamnezė išsaugoma, gatvė imama tik žinomoje vietovėje.
`pytest` 2694 passed.

Kas liko:
- Andrius paleidžia eval su `PHASE_OWNED=identify` ant `develop` po #162 (tikslas ~ senojo kelio
  293/295); tada sprendžiama, ar vėliavą įjungti pagal nutylėjimą.
- Follow-up: ASR prompte savininko vardas (`_expected_name`); manifesto `house` vs
  `house_number`; #110 išgalvotas greitis; numerio klausimas, kai caller ID paslėptas;
  kitos fazės (intake, analysis, solution) pagal D-23.
