# T26 – Atsakymai ir prašymai per supratimo sluoksnį (N2 pabaiga)

**Būsena:** vykdoma · **Šaka:** `claude/understanding-reply-requests-8dc6a7` · **ROADMAP:** Stage 2 (E7, N2)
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
- [ ] inventorius: 0 kliento teksto vietų šiuose 6 failuose (išimtys pagrįstos šiame faile)
- [ ] kiekvienas naujas klausimas išvardija atsakymų rūšis pagal CLAUDE.md (taip, ne, nauja reikšmė, klausimas, atsisakymas, atsisveikinimas, padėtas ragelis, atsakymas į kitą klausimą, mišrus ėjimas); testai per `stage.plan`, ir ėjimas po atsakymo
- [ ] testas „ėjimas nuėjo kitur, tada atsakymas“ kiekvienai atvirai būsenai
- [ ] T07, T13 testai žali be lūkesčių keitimo
- [ ] suite žalias abiem režimais (`UNDERSTANDING=layer` ir `legacy`), ruff check + format švarus, `dispatch.check() == []`
- [ ] eval (leidžia Andrius iš pagrindinio checkout'o, `git switch --detach`, bazė ir šaka tame pačiame paleidime, p95 A/B iš trace): pass ≥ bazės, golden ≥ 150/165 be naujų NO / REFUSAL / FAREWELL klaidų, p95 (`user_turn` → `agent_reply`) ≤ bazė +10 %, LLM kvietimų ≤ bazės
- [ ] būsena `peržiūra` tik su eval rezultatu šiame faile (kitaip „Liko“ ir STATUS sako „neįrodyta“)
- [ ] STATUS.md, ROADMAP (E7) ir ARCHITECTURE §5.3 atnaujinti tame pačiame PR

## Sprendimai eigoje
- 2026-12-09 · Andrius patvirtino planą ir tris sprendimus:
  - **A:** skolos pasiūlymo neaiškių atsakymų riba `debt_offer_clarify_max: 2` (`limits.yaml`);
    3-ias neaiškus atsakymas – pasiūlymas paleidžiamas kaip „neatsakytas“ (`debt_offer="unanswered"`),
    nieko neregistruojama, toliau wrap-up. Neaiškus atsakymas netampa „ne“.
  - **B:** `reply.py` klausimo passthrough – tik taisyklių QUESTION (perceive QUESTION jo neįjungia),
    kaip legacy.
  - **C:** „Ar dar kuo galiu padėti?“ – struktūrinis žymuo: variklis registruoja klausimą
    `inform/anything_else`, kai pats sako frazę ir kai `wrap_react` direktyva liepia vėl pasiūlyti;
    Expectation `context.asked_more` skaito žymenį. T23 `closing_turn` (agento žodžiai `anchor`)
    nekeičiamas.

## Rezultatas
(commit'ai, compare URL, kas liko)
