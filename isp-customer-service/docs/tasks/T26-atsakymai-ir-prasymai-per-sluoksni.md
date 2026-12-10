# T26 – Atsakymai ir prašymai per supratimo sluoksnį (N2 pabaiga)

**Būsena:** peržiūra · **Šaka:** `claude/understanding-reply-requests-8dc6a7` · **ROADMAP:** Stage 2 (E7, N2)
**Priklauso nuo:** T23 (#192), T25 (#195)

## Tikslas
`reply.py`, `requests.py` ir smulkūs likučiai (`stage.py`, `open_ticket.py`, `intake.py`, `identification.py`) skaito `Reading`, ne kliento tekstą (D-29).

## Kodėl
Tai paskutinė N2 dalis: po jos kliento tekstą `decide/` skaito tik `case_rule.py` (N3) ir `*_legacy.py` (N4). Skolos dialogas turi kelias atviras būsenas – T25 pamoka rodo, kad joms dažniausiai trūksta uždarymo.

Inventorius develop'e (`scripts/understanding_inventory.py --lines`): `requests.py` 19 (~14 tikrų; 97–99 – citatos valymas), `reply.py` 15, `stage.py` 3 (1 tikra – :184; :42, :57 – taisyklių vardai), `identification.py` 4 (2 tikros – :132–133; :154–155 – gatvių mechanika), `open_ticket.py` 2, `intake.py` 1.

## Apimtis
**Daroma:**
1. `reply.py`: klausimas apie adresą (`address_topic_words` + `which_words`, :101–103), plikas „ne“ atviram faktui (:239), klausimas / pagalbos prašymas (:254–267, `help_request`), „noriu daugiau“ po informavimo (:337–340, `inform_wants_more`), skambinančiojo ryšys (`detect_caller_relation`, :674), „taip“ į „ar dar kuo padėti?“ (`_yes_to_more`, :768–772 – skaito ir `last_question` tekstą; klausimas turi žinoti, ką jis paklausė, be teksto atitikimo).
2. `requests.py` skolos dialogas: ginčas (`disputes_debt`), perdavimo prašymas (`wants_handover`), mokėjimo teiginys (`_claims_payment`), sutikimas (`_debt_consent`), klausimas (`_asks_a_question`), suma taip/ne (`_amount_to_check`, :244). Kiekviena atvira būsena – su klausėju, uždarymu (ir kai ėjimą paima kita taisyklė – atsisveikinimas, pasisveikinimas) ir riba (`limits.yaml`).
3. Likučiai: `stage.py:184` (bilieto reikalavimas), `open_ticket.py:38` („niekas neatėjo“), `intake.py:59` (paties vardas), `identification.py:132` (adresas pavadintas).
4. Golden eilutės naujiems klausimams `chatbot_core/src/agent/eval/perception/cases_reading.json` – tik failo gale; patikrink, kad JSON validus.
5. T23 radinys 5 pagal D1.

**Nedaroma:** `case_rule.py` (N3); legacy trynimas ir lemos (N4); citatų valymas (`requests._clean`) ir gatvių / vardų mechanika – pažymėti kaip D-29 išimtį „quote moved without matching“; promptų keitimai (jei prireiktų – sustoti ir klausti).

## Sprendimai (Andrius patvirtino)
- **D1 (T23 radinys 5):** „Nebenoriu“ į `end_ticket_offer` – uždaryti, bet vieną kartą perklausti, jei `case_owes_ticket` (Case rado gedimą, kurį reikia registruoti). Legacy kelyje – kaip buvo.
- **D2:** naujo LLM kvietimo nepridėti: klausimai taisyklėmis (`use_llm=False`), kur reikia – esamas perceive rodmuo (kaip T23 `from_perception`, T25).

## Atlikta, kai
- [x] inventorius: 0 kliento teksto vietų šiuose 6 failuose (išimtys pagrįstos šiame faile)
- [x] kiekvienas naujas klausimas išvardija atsakymų rūšis pagal CLAUDE.md (taip, ne, nauja reikšmė, klausimas, atsisakymas, atsisveikinimas, padėtas ragelis, atsakymas į kitą klausimą, mišrus ėjimas); testai per `stage.plan`, ir ėjimas po atsakymo
- [x] testas „ėjimas nuėjo kitur, tada atsakymas“ kiekvienai atvirai būsenai
- [x] T07, T13 testai žali be lūkesčių keitimo
- [x] suite žalias abiem režimais (`UNDERSTANDING=layer` ir `legacy`), ruff check + format švarus, `dispatch.check() == []`
- [x] eval (leidžia Andrius iš pagrindinio checkout'o, `git switch --detach`, bazė ir šaka tame pačiame paleidime, p95 A/B iš trace): pass ≥ bazės, golden ≥ 150/165 be naujų NO / REFUSAL / FAREWELL klaidų, p95 (`user_turn` → `agent_reply`) ≤ bazė +10 %, LLM kvietimų ≤ bazės
- [x] būsena `peržiūra` tik su eval rezultatu šiame faile (kitaip „Liko“ ir STATUS sako „neįrodyta“)
- [x] STATUS.md, ROADMAP (E7) ir ARCHITECTURE §5.3 atnaujinti tame pačiame PR

## Sprendimai eigoje
- 2026-12-10 · Andrius: „Visus 1–7“ – taisyti visus peržiūros radinius (žr. Rezultatas).
- 2026-12-10 · Andrius: bazės (`develop`) eval sąmoningai neleidžiamas – šaka lyginama su
  išsaugotu T23+T24 šakos matavimu (`69d9466`, `logs/t23_t24.json`, `logs/t23_t24_reading.json`).
  Golden 149/165 priimtas („Taip, peržiūra“): R27 – modelio triukšmas, ne T26 kodas.
- 2026-12-10 · Andrius po taisymų: **A** – „Nebenoriu kalbėti“ po žinios uždaro skambutį – palikti;
  **B** – „taip“ klausimo viduje skaitomas kaip sutikimas / YES – dabar netaisyti, atidėta po gyvų
  (balso) skambučių rato („dabar netaisome, įsirašome į galimus keitimus po balso testų“).
- 2026-12-09 · Andrius patvirtino planą ir tris sprendimus:
  - **A:** skolos pasiūlymo neaiškių atsakymų riba `debt_offer_clarify_max: 2` (`limits.yaml`);
    3-ias neaiškus atsakymas – pasiūlymas paleidžiamas kaip „neatsakytas“ (`debt_offer="unanswered"`),
    nieko neregistruojama, toliau wrap-up. Neaiškus atsakymas netampa „ne“.
  - **B:** `reply.py` klausimo passthrough – tik taisyklių QUESTION (perceive QUESTION jo neįjungia),
    kaip legacy.
  - **C:** „Ar dar kuo galiu padėti?“ – struktūrinis žymuo: variklis registruoja klausimą
    `wrap/anything_else` (po peržiūros; pradžioje `inform/…`), kai pats sako frazę ir kai `wrap_react` direktyva liepia vėl pasiūlyti;
    Expectation `context.asked_more` skaito žymenį. T23 `closing_turn` (agento žodžiai `anchor`)
    nekeičiamas.
- Įgyvendinant (sesija):
  - **Keturi klausimai** (`dispatch.questions()` gale, visi `lazy`, `use_llm=False`,
    `replaces_perception=False`, skaitomi per `dispatch.read_free`): `debt_news`, `debt_facts`,
    `debt_offer` (`understanding/rules/debt.py`, handleriai `requests.py`) ir `inform_wrap`
    (`understanding/rules/inform.py`, handleriai `reply.py`). Visi 8 `AnswerKind` turi handlerį.
  - **Atviros būsenos:** `facts` – klausėjas `_facts`, uždarymas `_offer`, riba `debt_claim_asks_max`;
    sumos patikra – atsakoma tik kitame kliento ėjime (`closing.debt_check_asked_turn`, T25
    šablonas su `len(heard_utterances)`), kitaip paleidžiama; riba `AMOUNT_CHECKS_MAX` (+1
    pataisai); pasiūlymas – atsakymas skaitomas tik kitame ėjime (`debt_offer_asked_turn`), po
    kitos taisyklės ėjimo pasiūlymas paklausiamas iš naujo (po peržiūros – ne į ribą), riba
    `debt_offer_clarify_max` → `unanswered` (sprendimas A; nauja frazė `debt_unanswered`).
    Atsisveikinimas po žinios skambutį uždaro iš karto (abu režimai, `closing.closed_this_turn`) –
    tai realus visų skolos būsenų uždarymas; „ėjimas nuėjo kitur“ realiai – adreso klausimas
    („Dėl kokio adreso?“), kurį reply atsako prieš skolą. Legacy kelyje vėlesnis „Taip“ po jo
    registruodavo – layer perklausia (testas abiem režimais).
  - **Elgsenos pokyčiai (layer):** (1) sprendimas A; (2) vėlyvas atsakymas į pasiūlymą / sumos
    patikrą po kitos taisyklės ėjimo nebeskaitomas; (3) „Nebenoriu“ į skolos pasiūlymą – `declined`
    (legacy – perklausdavo, jei sutikimo detektorius „ne“ nerasdavo); (4) D1.
  - **C įgyvendinimas:** `reply.asked_anything_else` registruoja `wrap/anything_else`, kai variklis
    sako „Ar dar kuo galiu padėti?“ (šablonas, glosa, remind/finish, ask_more, declined,
    unanswered) ir kai direktyva liepia narratoriui vėl pasiūlyti (`wrap_react`, `wants_more`).
    Registruojama tik layer režime (po peržiūros radinio 3).
  - **Reply signalai** `free_turn` rodmenyje (ne naujos rūšys): `asks_address`, `bare_negation`,
    `question` (taisyklių klausimas, nepriklausomai nuo rūšies – B), `spelled`, `help_request`,
    `asks_news` (Expectation `context.news_out`; `read_free` raktas apima ir žinios būseną).
    T23 signalų testas filtruoja naujus reply signalus.
  - **Vardas be klausimo:** `caller_name` skaitytuvas grąžina part `introduced` ir visada
    `relation`; ankstesni sakiniai skaitomi `dispatch.read_quiet` (be trace, be podėlio).
    `intake._apply_caller_relation` – tas pats rodmuo (`names_self`, part `name`).
  - **„Niekas neatėjo“:** perceive (`slots.remember_utterance`) užrašo sakinio vietą
    `intake.nobody_came_at`; `open_ticket.note_kind` – ar ji tarp paskutinių trijų (kaip legacy).
    Testas rašo per `remember_utterance`, ne įšvirkščia `heard_utterances`.
  - **`identification._looks_like_address`** išimta; `head_legacy` naudoja
    `understanding/rules/free.looks_like_address`.
  - **D1:** `head._offer_refused` – `case_owes_ticket` ir dar neperklausta → perklausti kartą
    (`end_ticket_offer_repeated`), kitaip `declined`. Pastaba: `case_owes_ticket` reikalauja
    `case.summarised`, o tada atsisveikinimas eina `ticket_first`, ne į end-confirm – šis kelias
    pasiekiamas retai (testuota būsena tiesiogiai).
  - **„Nebenoriu kalbėti“:** `inform_wants_more` stiebas „noriu“ jį pagaudavo; po peržiūros
    (radinys 7) layer skaitytuvas stiebą ima tik žodžio pradžioje, legacy – kaip buvo iki N4.
  - **Inventorius:** `decide/` 216 → 214; `reply.py` 0, `requests.py` 0, `open_ticket.py` 0,
    `intake.py` 0; `stage.py` 2 (taisyklių vardai, ne tekstas), `identification.py` 2 (gatvės
    prefikso mechanika – D-29 išimtis). Legacy failuose 147 (`requests_legacy.py` 19,
    `reply_legacy.py` 18). Neskaičiuojama inventoriaus, bet skaito tekstą: `stage.carries_a_fix_answer`
    (N3).
  - **Golden:** +40 (DN01–DN09, DF01–DF11, DO01–DO10, IW01–IW09, tik failo gale), JSON validus.
  - Pakeisti esami testai: `test_requests.py` (3-ias neaiškus atsakymas – sprendimas A, naujas
    testas abiem režimams), `test_registry.py` (nauji klausimai), `test_free_turns.py` (signalų
    filtras), `test_open_ticket.py` (tikras rašytojas). T07, T13 testai nekeisti.

## Rezultatas
- Commit'ai: `ac9d3de` (užduoties failas), `3535f6d` (įgyvendinimas), `cabdb11` (rezultatas),
  peržiūros taisymai `ee1daf5`, `94a006a`, `7c73f25`, `c1b39ba`, `fd13e64`, `1eb5039`, `643688d`,
  šis docs commit.
- Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...claude/understanding-reply-requests-8dc6a7
- Suite: `layer` 4048 passed, `legacy` 4059 passed. Ruff švarus, `dispatch.check() == []`.
  Du mechaniniai testų pataisymai (`_demands_a_ticket(state, rt)`, `_yes_to_more` importas iš
  `reply_legacy`), lūkesčiai nekeisti.
- Inventorius: `reply.py`, `requests.py`, `open_ticket.py`, `intake.py` – 0; `stage.py` 2 ir
  `identification.py` 2 – išimtys (taisyklių vardai, gatvės prefikso mechanika). `decide/` 216 → 214.

### Peržiūra (`/code-review high`) – visi radiniai pataisyti (Andrius: „Visus 1–7“)
1. `ee1daf5` – pasiūlymas po kitos taisyklės ėjimo perklausiamas neskaičiuojant į
   `debt_offer_clarify_max`: ties riba aiškus „taip“ nebepaverčia pasiūlymo „neatsakytu“.
2. `94a006a` – `caller_name` rodmuo su atsisveikinimu išlaiko kliento paties vardą („Ne, mano
   vardas Giedrius, ačiū, viso gero“) – holder pataisa veikia.
3. `7c73f25` – žymuo `wrap/anything_else` (ne `inform`, kuris yra `_CONFLICT_YIELDS_TO`), tik layer:
   po žinios prieštaravimai nebenumetami, legacy nepakeistas.
4. `c1b39ba` – `debt_offer_explain_max: 3`: klausimai / detalės po pasiūlymo atsakomi iki ribos, po
   jos skaitomi kaip neaiškūs → `unanswered` (ciklas uždarytas).
5. `fd13e64` – sakinys į `heard_utterances` įrašomas vieną kartą (perceive), reopen keliuose
   nebedubliuojamas.
6. `1eb5039` – pašalintos datos ir „(Andrius, T26)“ prierašai naujuose komentaruose.
7. `643688d` – layer `inform_wrap`: „noriu“ tik žodžio pradžioje („Nebenoriu kalbėti“ nebe
   „noriu daugiau“); noras baigti nėra turinys – wrap-up uždaromas. Legacy – iki N4.

Pastebėta, nekeista (B, atidėta – žr. Liko): „O kodėl taip yra?“ skolos pasiūlymui skaitoma kaip
„taip“ (`detect_ticket_consent` – ir legacy); „O niekada nebuvo taip“ po žinios – YES (`detect_yes_no`).

### Eval (2026-12-10, Andrius, pagrindinis checkout, šaka `c6ff008`)
Bazė (`develop`) sąmoningai nepaleista (Andriaus sprendimas): lyginama su išsaugotu T23+T24 šakos
matavimu `69d9466`. p95 matuotas kitą dieną – palyginimas apytikslis (tiekėjas šiandien greitesnis).

| Matas | T23+T24 `69d9466` | T26 `c6ff008` |
|---|---|---|
| Pass | 162/162 | **162/162** (54 × 3, visi stabilūs) |
| Golden, senasis rinkinys (165 bendri) | 150/165 | **149/165** |
| Golden, visas rinkinys | – | 205/222 (nauji 57: 56 ok, PG03 – T25) |
| Nauji NO / REFUSAL / FAREWELL kritimai | – | 0 |
| p50 / p95 `user_turn` → `agent_reply` | 949 / 3076 ms | 512 / **1331 ms** (1461 ėjimas) |
| LLM kvietimai | 1737 | 1742 (+0,3 %, triukšmo ribose) |

- Golden 149/165: vienintelis naujas kritimas R27 `ticket_hours` „Taip“ (laukta `yes`, gauta
  `unclear`), `source=llm` abiejuose matavimuose; `ticket_hours` skaitytuvo T26 nekeitė – LLM
  triukšmas, ne T26 kodas (Andrius priėmė).
- Visi 40 T26 golden atvejų (DN, DF, DO, IW) praeina.
- T25 eval laikomas padengtu šiuo paleidimu: T26 šaka turi T25 kodą.

### Liko
- **B – galimas keitimas po balso testų:** „taip“ klausimo ar neiginio viduje skaitomas kaip
  sutikimas. Pavyzdžiai: „O kodėl taip yra?“ į „Ar užregistruoti?“ → `start` (registruojama);
  „O niekada nebuvo taip“ po žinios → YES (`inform.wants_more`, jei žymuo atviras). Pasiūlymas:
  layer skaitytuvuose (`debt.read_debt_offer`, `inform.read_inform_wrap`) klausimą
  (`asks_a_question` / `is_real_question`) ir neiginį tikrinti prieš taip/ne; legacy – iki N4.
