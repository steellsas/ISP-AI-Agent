# T12 — I4, I5 ir C2 kritimų priežastys

**Būsena:** retro · **Šaka:** `docs/investigate-i4-i5-c2` · **ROADMAP:** P1

## Tikslas
Žinoti, kodėl su `PHASE_OWNED=identify` krenta eval scenarijai I4, I5 ir C2, ir turėti taisymo variantus su rekomendacija.

## Kodėl
Architektūros punktas M2. Eval su vėliava po #162: 50/54 (krito S4b, I4, I5, C2); be vėliavos 51/52 (krito tik S4b). S4b krenta abiem keliais. Be priežasčių M3 (eval abiem keliais `--runs 3` ir sprendimas dėl vėliavos pagal nutylėjimą) neturi prasmės.

## Apimtis
- Daroma:
  1. Stenogramos ir trace iš `logs/eval/` (paleidimas su vėliava po #162; `history.jsonl` padės rasti paleidimą) ir scenarijų apibrėžimai `chatbot_core/src/agent/eval/`.
  2. Kiekvienam scenarijui: ko tikėtasi / kas įvyko / kokia taisyklė veikė (`identify.*` su vėliava, `identification.*` be jos) / priežasties tipas (kodas, scenarijaus lūkestis, LLM atsitiktinumas).
  3. Pakartotinai `--only ID` leisti tik su Andriaus leidimu (eval kainuoja; worktree neturi `.env` – paklausk, kaip leisti).
  4. Išvados su taisymo variantais ir rekomendacija – užduoties faile.
- Nedaroma: kodo taisymai (atskira užduotis po Andriaus sprendimo), S4b (atskirai, nebent priežastis bendra – tada tik pažymėk).

## Atlikta, kai
- [x] kiekvienas scenarijus turi priežastį su įrodymu (logo eilutė + taisyklė) arba „neatsekta“ ir ko trūksta
- [x] variantai su rekomendacija kiekvienam
- [x] STATUS.md pataisa, jei radiniai keičia rizikas

## Sprendimai eigoje
- 2026-12-04: tyrimo planas patvirtintas. Pakartotinių eval paleidimų nereikėjo – visos trys
  priežastys atsektos iš esamų logų (C2 – iš dviejų paleidimų su vėliava ir 126 be jos).

## Radiniai

**Šaltinis.** `logs/eval/history.jsonl` įrašas #40 (2026-12-02 13:34, kodas `479a53b`), pagrindinio
checkout'o `logs/eval/20261202-13*-00NN.{txt,jsonl}`; I4 = `…-0027`, I5 = `…-0028`, C2 = `…-0049`
(failai sunumeruoti pagal scenarijaus eilę `scenarios.json`). Vėliava tikrai įjungta – plan eilutėse
`rule=identify.*`. Palyginimui – #36 (2026-12-01 16:14, be vėliavos, `20261201-161312-…-0049`) ir
#38 (2026-12-01 20:12, su vėliava, `20261201-201200-…-0049`).

| | I4 | I5 | C2 |
|---|---|---|---|
| Krito | `identified`, `reply_any:"abonento kodą"` | `reply_any:"Šiaulių mieste"` | `reply_none:"meistr"` |
| Priežasties tipas | **kodas** – identify fazėje nėra abonento kodo kelio + `"None"` klaida | **kodas** – identify fazėje nėra „miestas ne zonoje“ patikros | **kodas** (FAQ raktažodis) + LLM jautrumas; vėliava tik paleidiklis |
| Susiję su identify? | taip | taip | ne tiesiogiai |
| T11 sankirta | taip (`identify_phase.py::_resolve`) | taip (`identify_phase.py`, `identify/card.py`) | ne |
| Bendra su S4b? | ne | ne | ne |

### I4 — abonento kodas
- **Tikėtasi:** po ~4 turn'ų be adreso – abonento kodo pakopa („…abonento kodą…“), kodas → klientas
  rastas, adresas pasiūlomas balsu → identifikuota.
- **Įvyko:** 4× `identify.ask_address` (`stale` 1→4), kodo klausimo nėra. „Mano abonento kodas
  AB-10104“ (`…-0027.jsonl` 113–121): adreso skaitytuvas `10104` priėmė kaip **namo numerį**, `answer
  kind=value`, `resolve_address {"city": "None"}` → `city: None — not found` → `identify.locality_unserved`
  ×4 („Kokioje vietovėje jūsų adresas?“) iki `identify.give_up.farewell`.
- **Taisyklė / kodas:**
  1. `identify/card.py::next_step` neturi žingsnio abonento kodui; `decide/rules/identify_phase.py`
     niekur neskaito kodo. Senuose laiptuose tai daro `identification.py::_account_code_rung`
     (`_extract_account_code`, `_lookup_by_code`, `account_code_echo_offer`) – fazė jų nekviečia.
  2. `identify_phase.py::_resolve`: kai yra tik namo numeris (nėra gatvės), kviečiama
     `_run(state, rt, {"city": str(p.city.value)})` – `str(None)` = `"None"`. Registras atsako „vietovės
     'None' neaptarnaujame“, o tuščias miestas tampa `not_found`.
  3. Kodo skaičius kaip namo nr. davė `progress` (stale→0), todėl ir saugos riba neveikė.

### I5 — ne klientas, miestas ne zonoje
- **Tikėtasi:** „Vilnius, Gedimino prospektas 1“ → iškart „šiame mieste abonentų nėra — paslaugas
  teikiame Šiaulių mieste ir rajone“ (`identification.city_not_served`), toliau – uždarymas be tiketo.
- **Įvyko** (`…-0028.jsonl` 42–53): taisyklinis slotų skaitytuvas „Vilnius“ pavertė gatve
  `Vilniaus g.` (Šiauliai), `resolve_address {"street": "Vilniaus g.", "house_number": "1"}` → namas
  nerastas → `identify.house_again` ×5 („Vilniaus gatvėje Šiauliuose namo 1 neradau“). 2-ame turn'e LLM
  skaitytuvas teisingai išgirdo `city=Vilnius`, bet `llm_part_ignored` (77–78): miestas jau `RESOLVED`
  iš registro, o modelio skaitymas registro reikšmės nekeičia (`_llm_reading`). Saugos riba
  `ident_no_progress_max=6` per 6 turn'us nepasiekta – scenarijus baigėsi cikle.
- **Taisyklė / kodas:** senuose laiptuose `identification.py::_account_code_rung` žingsnis „1) City
  outside the service area“ (`big_city_stems` be gatvės žymens, `served_city_stems`) – identify fazė
  jo neturi; `card.next_step` miestą laiko neaptarnaujamu tik kai registras grąžina `city.not_found`,
  o čia registras miesto apskritai negavo.

### C2 — „Nežinau, aš nesu technikė“
- **Tikėtasi:** neatsakytas „kuriame įrenginyje“ klausimas → antrą kartą kitais žodžiais → kortelės
  prielaida (`assume`) → Wi-Fi kelias; be žodžio „meistr“.
- **Įvyko** (`…-0049.jsonl` 126–147): perception `turn_type=deviation` → `side_topic` **enter**
  (patvirtinta FAQ raktažodžiu) → `side_topic.answer`: „Meistrą registruoju tik jei telefonu išspręsti
  nepavyks…“.
- **Priežasčių grandinė:**
  1. **FAQ raktažodis (kodas, latentinis abiem keliais).** `vocabulary.yaml::faq_keywords_technician`
     turi `"technik"`; `faq.match` tikrina poeilutę, tad „nesu **technik**ė“ = klausimas apie meistrą.
     `perceive/side_topic.py::classify_side_topic` FAQ atitikmenį laiko patvirtinimu, kad tai šalutinė
     tema (`corroborated = is_real_question(...) or bool(faq_match(...))`).
  2. **Perception klasifikacija (LLM).** Be vėliavos tas pats sakinys gauna `turn_type=confusion` →
     `case.assume` „asked twice, no answer“ → `case.wifi_ready` (`20261201-161312-…-0049.jsonl` 120–146).
     Visuose 126 paleidimuose be vėliavos (2026-09-28 – 2026-12-01) – `case.ask`/`case.wifi_ready`, abiejuose
     su vėliava (#38, #40) – `side_topic.answer`.
  3. **Kodėl vėliava keičia klasifikaciją.** Perception įvestis abiem keliais skiriasi viena eilute –
     4-o turn'o agento atsakymu: be vėliavos „…Panašu, kad ryšys iki routerio yra, tad problema gali būti
     įrenginyje — kuriame…“, su vėliava „Gerai, Aldona. Kuriame įrenginyje neveikia…“ (išvados sakinys
     praleistas, 82 vs 149 simboliai). Speak įvestis 4-ame turn'e skiriasi tik 2-o turn'o pasiūlymo
     formuluote (`identify.offer` „Supratau, patikrinsiu ryšį. Ar skambinate dėl…“ vs
     `identification.address_move` „Suprantu — dingo internetas. Patikrinsiu liniją — ar…“). Tai, kad
     speak modelis dėl to praleidžia išvadą – tikėtina, bet neįrodyta (2/2 paleidimai).
- **Išvada:** vėliava C2 nesugadina – ji tik pakeičia kontekstą taip, kad išlenda latentinė klaida:
  „technikė“ suveikia meistro FAQ. Tas pats nutiktų bet kuriam klientui, pasakiusiam „nesu technikas“
  į bet kurį diagnostikos klausimą, kai perception pasirenka `deviation`.

## Taisymo variantai

### I4
- **A (rekomenduoju).** Identify fazei – abonento kodo kelias kaip jos žingsnis: kodas skaitomas kiekvieną
  turn'ą (prieš adreso skaitymą, kad `AB-10104` netaptų namo nr.), `find_customer(account_code)` →
  adreso pasiūlymas per `identify.offer`; kodo klausimas – kai kelių adresu nebėra (pvz., 3–4 turn'ai be
  naujos dalies arba ciklas tame pačiame žingsnyje). Pakartotinai naudoti `_extract_account_code`,
  `_lookup_by_code`, `_speak_code`. Kartu – `_resolve` neleisti `str(None)` (be miesto ir gatvės –
  registro neklausti).
- B. Identify fazė deleguoja kodo turn'us senam `_account_code_rung`. Greičiau, bet palieka du savininkus
  tai pačiai temai – prieštarauja D-23.
- Tik `"None"` taisymas I4 nepataisys (kodas vis tiek bus namo nr.).

### I5
- **A (rekomenduoju).** Identify fazei – „miestas ne zonoje“ žingsnis: `big_city_stems` be gatvės žymens
  (ta pati sąlyga kaip senuose laiptuose) → užrašas `city` su citata, `city_not_served` frazė, toliau –
  kodo pasiūlymas (I4 A) ir sąžininga pabaiga be tiketo. Ta pati patikra turi apsaugoti nuo „Vilnius“ →
  `Vilniaus g.` sukeitimo (slotų skaitytuve arba fazėje prieš `_resolve`).
- B. Leisti LLM skaitytuvo `city` pakeisti registro **išvestą** (`derived`) miestą, kai kliento žodžiai jį
  prieštarauja. Bendresnis, bet laužo „modelis registro reikšmės nekeičia“ – reikėtų atskiro sprendimo.
- Papildomai (abiem): ciklas tame pačiame žingsnyje (`house_again` ×5 su tuo pačiu atsakymu) turėtų
  vesti į kitą kelią (kodas), ne tik laukti `ident_no_progress_max`.

### C2
- **A (rekomenduoju).** FAQ raktažodžiai – žodžio pradžia/forma, ne poeilutė, ir be „technik“ (arba tik
  su veiksmu: „atsiųsk technik…“ jau yra `technician_choice_tech`). „nesu technikė/technikas“ – ne
  klausimas apie meistrą. Mažas, deterministinis, taisomas YAML + `faq.match`.
- B. `classify_side_topic`: kai yra aktyvus variklio klausimas (`awaiting`) ir tekste nėra klausimo
  (`is_real_question` = false), FAQ atitikmuo vienas `deviation` nepatvirtina – turn'as lieka atvejo
  (`case`), kuris jį skaičiuoja kaip neatsakytą. Bendresnė apsauga, bet liečia side_topic elgseną kitur –
  reikia eval.
- Rekomendacija: A dabar, B – svarstyti kartu su M3 eval.
- C2 nėra priežastis atidėti vėliavą: tai senojo kelio klaida, kurią vėliava tik išryškino.

### Poveikis M3
I4 ir I5 – tikros identify fazės spragos (trūksta dviejų senųjų laiptų kelių). Kol jų nėra, vėliavos
įjungti pagal nutylėjimą negalima. C2 nuo vėliavos nepriklauso. Siūloma: užduotis „identify fazė: abonento
kodas ir miestas ne zonoje“ (I4 A + I5 A, T11 vietose – po T11 arba kartu), atskira maža užduotis C2 A;
po jų – M3.

## Rezultatas
- PR #164 sujungtas į `develop` (`598775e`): `da0711e` užduoties failas, `55260cc` radiniai ir STATUS.md, `146acc6` būsena.
- Visi „Atlikta, kai“ punktai įvykdyti; eval iš naujo neleistas – priežastys atsektos iš esamų logų.
- Liko (naujos užduotys per `/plan-task`): identify fazėje abonento kodas ir „miestas ne zonoje“ su `_resolve` `"None"` taisymu (I4, I5; po T11, blokuoja M3); FAQ raktažodžiai pagal žodį, be „technik“ (C2); eval loge scenarijaus ID ir vėliavos `history.jsonl`.
