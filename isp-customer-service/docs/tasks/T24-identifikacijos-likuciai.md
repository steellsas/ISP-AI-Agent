# T24 – Identifikacijos ir bilieto likučiai

**Būsena:** vykdoma · **Šaka:** `claude/identification-leftovers-0d1a68` · **ROADMAP:** Stage 2 (E5a)

## Tikslas
Uždaryti po T21–T22 likusias identifikacijos ir bilieto spragas; G1 (krenta nuo T19) neleidžia eval pasiekti 162/162.

## Daroma
1. G1: pasiūlymas klausiamas 2 kartus, scenarijaus „Taip“ ateina 4 ėjime.
   - D3 (Andrius patvirtino): pirma nustatyti, kuri eiga teisinga. Sesija pateikia abu variantus su trasa (taisyti scenarijų arba variklį, kad pasiūlymas nekartotų be reikalo) ir rekomendaciją; sprendžia Andrius.
2. „Dainų gatvė 5 5“: kelios registro alternatyvos → perklausti („namas 5, butas 5 – ar teisingai?“), ne spėti.
3. Paties kliento pradėtas paraidžiavimas („V kaip Vilnius…“) be agento prašymo.
4. `stuck_backstop` (`decide/rules/dialog.py`) problemos vartuose: be kilpos, sąžininga pabaiga.
5. T22 review radiniai:
   - #4 `cancel_confirm_reasked` neatstatomas – atstatyti kiekvienam naujam klausimui;
   - #5 „mhm nu“ į `ticket_phone` („Ar tiks numeris, iš kurio skambinate?“) priima numerį – perklausti (tas pats dvejonės helper'is kaip T22);
   - #6 golden R57 lūkesčio pakeitimo priežastis įrašyti prie atvejo;
   - golden R40 / R41 (`yes` + `register` vietoj `value register`) – sutvarkyti lūkestį arba pateikti prompto pasiūlymą.
6. Golden `cases_reading.json` – nauji atvejai tik failo gale (T23 irgi prideda).

**Nedaroma:** S4b ir laisvi ėjimai, `head.py`, `closing.py`, nauja `open` Expectation (T23); I13 „nebe-“ (N4); balso dalykai (tekstas dukart, 5,5 s delsa, R5 vardo žingsnis – galima T25 po gyvų skambučių rato). Promptai – tik pasiūlymas, suderinus su Andriumi įrašomi į `docs/review/PROMPTAI.md`.

## Atlikta, kai
- [ ] G1 praeina 3/3 arba Andriaus sprendimas įrašytas „Sprendimai eigoje“
- [ ] kiekvienam punktui testas per `stage.plan` (kiekviena rūšis + sekantis ėjimas, mišrūs ėjimai), abu režimai; suite žalias; ruff; startup handlerių patikra `[]`
- [ ] eval šakos kodu (Andrius, `git switch --detach`, p95 A/B toje pačioje sesijoje prieš `develop`): pass ≥ 156/162, flaky ≤, golden ≥ be naujų NO/REFUSAL/FAREWELL klaidų, p95 ≤ +10 %, LLM kvietimų ≤ 1751
- [ ] docs (STATUS, ROADMAP jei keičiasi), `/code-review high`, būsena `peržiūra`

## Pastabos sesijai
Šablonas T21–T22 (`tests/understanding_layer/`, `test_t22_gaps.py`). G1 offline atkartojamas tik su `CLASSIFIER=on` (T21 pamoka). Pamokos: Grep visas vietas, kurios skaito rūšį (T11); žodynas ant priešdėlių ir linksnių (T16); env vėliavų nutekėjimas (T15); testas tvirtina laukiamą kelią (T21); po `ruff --fix` – abu režimai (T21); mišrūs ėjimai (T22).

## Sprendimai eigoje
- 2026-12-09 · Andrius patvirtino planą: skaitymo pataisos – `layer` (legacy lieka strict xfail su
  priežastimi), bendra mechanika – abu keliai; G1 – sprendimo vartai po offline trasos;
  „5 5“ – alternatyva perklausiama nauja fraze per `address_confirm` žingsnį, kelios tinkančios
  alternatyvos – adresas perklausiamas (pasirinkimo klausimas nekuriamas); `stuck_backstop` vartuose
  nebeveikia (vartų pabaiga `no_problem_goodbye`); R40 / R41 – prompto papildymas
  `ticket_cancel_confirm.md`.

## Rezultatas
