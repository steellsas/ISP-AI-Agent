# T25 – Problemos vartai per supratimo sluoksnį (N2b)

**Būsena:** vykdoma · **Šaka:** `claude/understanding-problem-gate-f4dfa1` · **ROADMAP:** Stage 2 (E7, N2)
**Priklauso nuo:** T23 (#192), T24

## Tikslas
Problemos vartų (`decide/rules/identification.py`, `_problem_gate_reply`) skaitymą perkelti į supratimo sluoksnį: L1 trigeriai (`classify_problem`, `no_problem_marks`), L2 modelis (`classify_problem_llm`) ir atsakymas į „Ar gerai suprantu – …?“ (`problem_guess`). Variklis gauna `Reading` ir taisykle su vardu sprendžia: priimti, perklausti, ribos atsakymas ar klausti dar kartą.

## Kodėl
`classify_problem_llm` – paskutinis atskiras LLM skaitytuvas už sluoksnio ribų (PLANAS: G, D-29). Atsakymas į problemos perklausimą skaitomas `DETECTORS["yes_no"]` tiesiai: D-23 simetrija čia negalioja („mhm nu“ – niekas neperklausia, tik „taip“ priimamas). Vartai sprendžia, ar skambutis apskritai tęsiasi.

## Daroma
1. Expectation `problem` (`value_type` = problemos tipas iš `knowledge/intents.yaml` katalogo):
   - taisyklių skaitytuvas: L1 trigeriai; paneigimas („problemų neturiu“) → `NO`;
   - modelio skaitytuvas: bendras reader su katalogo variantais; kontekstas – paskutiniai išgirsti sakiniai (`problem_classifier_heard_tail`).
2. D1 (Andrius patvirtino): pasitikėjimas be naujo `Reading` lauko – validatorius modelio rodmenį paverčia rūšimi: ≥ `problem_llm_commit_confidence` → stiprus `VALUE`; ≥ `problem_llm_confirm_confidence` → silpnas `VALUE` (per `case.confirm` – „Ar gerai suprantu – …?“); mažiau → `UNCLEAR`; nežinomas tipas → `OTHER_ANSWER`. Slenksčiai lieka `limits.yaml`.
3. D2 (Andrius patvirtino): naujo LLM kvietimo nepridėti – jei šio ėjimo perceive grąžino problemos etiketę („Wave 2a“), ji yra modelio rodmuo; atskiras kvietimas – tik kai jos nėra.
4. `problem_guess` atsakymas – klausimas `problem_confirm` su 8 `AnswerKind` handleriais: `YES` → priimti; `NO` / naujas tipas → skaityti iš naujo; `UNCLEAR` („mhm nu“) → perklausti vieną kartą (riba `limits.yaml`); `QUESTION` / `FAREWELL` / `REFUSAL` – kaip T23 laisvi ėjimai.
5. Ribos tipai (`not_ours`, `chat`) ir vartų limitas (`problem_gate_max_turns`) lieka variklio taisyklėmis su vardu; keičiasi tik skaitymas.
6. Testai per `stage.plan` kiekvienai rūšiai + sekantis ėjimas, mišrūs ėjimai; golden – `problem`, `problem_confirm` atvejai failo gale; po kiekvieno golden pakeitimo patikrinti, kad JSON validus.
7. Abu režimai: `UNDERSTANDING=legacy` lieka veikiantis iki N4 (legacy kelias pagal T21 šabloną).

**Nedaroma:** `classify_step` Case žingsniams (N3); `reply.py`, `requests.py` (N2 likutis); `understand_ticket` / `understand_identity` trynimas (N4); katalogo (`intents.yaml`) turinio keitimas; T23 radinys 5 („Nebenoriu“). Promptai – tik pasiūlymas, suderinus su Andriumi įrašomi į `docs/review/PROMPTAI.md`.

## Atlikta, kai
- [ ] `_problem_gate_reply` neskaito teksto (likusios vietos pagrįstos „Sprendimai eigoje“); `classify_problem_llm` kviečiamas tik per sluoksnį
- [ ] startup handlerių patikra `[]`; suite žalias abiem režimais; ruff
- [ ] eval šakos kodu (Andrius, `git switch --detach`, p95 A/B toje pačioje sesijoje prieš `develop`): pass ≥ 162/162, flaky ≤, golden ≥ (layer 150/165) be naujų NO/REFUSAL/FAREWELL klaidų, p95 ≤ +10 %, LLM kvietimų ≤ 1737
- [ ] ARCHITECTURE, STATUS, ROADMAP tame pačiame PR; `/code-review high`; būsena `peržiūra`

## Pastabos sesijai
Šablonai: T21 (identifikacija, legacy failas), T23 (`free.py`). G1 offline atkartojamas tik su `CLASSIFIER=on`. Pamokos: T11 (Grep visas vietas, kurios skaito rūšį), T16 (žodynas ant priešdėlių ir linksnių), T15 (env vėliavų nutekėjimas), T21 (testas tvirtina laukiamą kelią), T22 (mišrūs ėjimai; LLM kvietimas be galimybės praeiti validatorių nereikalingas), T23 (JSON konfliktai sprendžiami įrankiu ir tikrinami), T24 (kiekvienas pakartotinis klausimas turi ribą `limits.yaml`).

## Sprendimai eigoje

## Rezultatas
