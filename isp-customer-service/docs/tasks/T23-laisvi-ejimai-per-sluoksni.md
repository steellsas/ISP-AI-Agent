# T23 – Laisvi ėjimai per supratimo sluoksnį (N2a)

**Būsena:** vykdoma · **Šaka:** `claude/understanding-free-turns-bc39b7` · **ROADMAP:** Stage 2 (E7, N2)
**Priklauso nuo:** T22 (#190, `1de5abe`) · lygiagrečiai T24 (identifikacijos likučiai)

## Tikslas
Atsakymus, kurie ateina be agento klausimo arba kertasi su bet kuriuo klausimu (atsisveikinimas
proceso viduryje, atsisakymas tęsti, „dabar negaliu“, kliento klausimas, adreso pataisymas,
prisistatymas), ir uždarymo ėjimų atsakymus skaityti per supratimo sluoksnį (D-29), ne tekstu `decide/`.

## Kodėl
`head.py` ir `closing.py` vis dar skaito tekstą (`detect_farewell`, `vocab(...)`, `.lower()`). Šie
ėjimai kertasi su visais klausimais, todėl vienoda FAREWELL / REFUSAL / QUESTION semantika čia
labiausiai mažina netikėtas sąveikas. S4b (`declined` vietoj `ticket`) kyla būtent uždarymo ėjime.

## Daroma
1. Expectation `open` ėjimui be agento klausimo ir bendras „guard“ skaitymas prieš bet kurį klausimą.
   Rūšys – esamos 8 `AnswerKind`.
   - D1 (Andrius patvirtino): naujų rūšių nekurti; „dabar negaliu“ = `REFUSAL` su priežastimi `cannot_now`.
2. `head.py`: `end_confirm_answer`, `reopen_confirm_answer`, `farewell_mid_process`, `caller_intro`,
   `address_correction` – handleris kiekvienai `AnswerKind`.
3. `closing.py`: `plan` (demand, question), `maybe_finish`, `maybe_close_inform`, `_still_down`.
4. S4b: „Gerai, ačiū, veikia. Alio, kada dėl routerio paskambinsit?“ skaitomas kaip YES (veikia) +
   QUESTION; bilietą ar atsakymą sprendžia variklio taisyklė su vardu, analitiko signalas lieka signalu.
5. D2 (Andrius patvirtino): naujo LLM kvietimo laisvam ėjimui nepridėti – modelio rodmuo iš esamo
   perceive kvietimo; skaitytuvas kviečiamas tik ten, kur taisyklės nieko nerado ir perceive jo neturi.
6. Testai per `stage.plan` kiekvienai rūšiai + sekantis ėjimas; mišrūs ėjimai (atsakymas + kitas
   turinys vienu ėjimu, nauja `CLAUDE.md` taisyklė); golden `cases_reading.json` – nauji atvejai tik
   failo gale (T24 irgi prideda).
7. Abu režimai: `UNDERSTANDING=legacy` lieka veikiantis iki N4.

**Nedaroma:** `reply.py`, `requests.py` (vėlesnė N2 dalis), `classify_problem_llm` (N2b), Case
žingsniai (N3), lemos ir legacy trynimas (N4), `speak`. T24 failai: `identify_*`, `rules/ticket*`,
`dialog.py`. Promptai – tik pasiūlymas, suderinus su Andriumi įrašomi į `docs/review/PROMPTAI.md`.

## Atlikta, kai
- [ ] teksto vietų `head.py` ir `closing.py` → 0 arba kiekviena likusi pagrįsta „Sprendimai eigoje“
- [ ] startup handlerių patikra `[]`; suite žalias abiem režimais; ruff
- [ ] S4b praeina (eval 3/3)
- [ ] eval šakos kodu (Andrius, `git switch --detach`, p95 A/B toje pačioje sesijoje prieš `develop`):
      pass ≥ 156/162, flaky ≤, golden ≥ be naujų NO/REFUSAL/FAREWELL klaidų, p95 ≤ +10 %,
      LLM kvietimų ≤ 1751
- [ ] ARCHITECTURE, STATUS, ROADMAP tame pačiame PR; `/code-review high`; būsena `peržiūra`

## Pastabos sesijai
Šablonas T20–T22 (`tests/understanding_layer/`). Pamokos: Grep visas vietas, kurios skaito rūšį
(T11); žodynas ant priešdėlių ir linksnių (T16); env vėliavų nutekėjimas (T15); testas tvirtina
laukiamą kelią (T21); po `ruff --fix` – abu režimai (T21); mišrūs ėjimai (T22); LLM kvietimas, kurio
rezultatas niekada nepraeina validatoriaus, nereikalingas (T22).

## Sprendimai eigoje

## Rezultatas
