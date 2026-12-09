# T24 – Identifikacijos ir bilieto likučiai

**Būsena:** retro · **Šaka:** `claude/identification-leftovers-0d1a68` · **ROADMAP:** Stage 2 (E5a)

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
- [x] G1 praeina 3/3 arba Andriaus sprendimas įrašytas „Sprendimai eigoje“
- [x] kiekvienam punktui testas per `stage.plan` (kiekviena rūšis + sekantis ėjimas, mišrūs ėjimai), abu režimai; suite žalias; ruff; startup handlerių patikra `[]`
- [x] eval šakos kodu (Andrius, `git switch --detach`, p95 A/B toje pačioje sesijoje prieš `develop`): pass ≥ 156/162, flaky ≤, golden ≥ be naujų NO/REFUSAL/FAREWELL klaidų, p95 ≤ +10 %, LLM kvietimų ≤ 1751
- [x] docs (STATUS, ROADMAP jei keičiasi), `/code-review high`, būsena `peržiūra`

## Pastabos sesijai
Šablonas T21–T22 (`tests/understanding_layer/`, `test_t22_gaps.py`). G1 offline atkartojamas tik su `CLASSIFIER=on` (T21 pamoka). Pamokos: Grep visas vietas, kurios skaito rūšį (T11); žodynas ant priešdėlių ir linksnių (T16); env vėliavų nutekėjimas (T15); testas tvirtina laukiamą kelią (T21); po `ruff --fix` – abu režimai (T21); mišrūs ėjimai (T22).

## Sprendimai eigoje
- 2026-12-09 · Andrius patvirtino planą: skaitymo pataisos – `layer` (legacy lieka strict xfail su
  priežastimi), bendra mechanika – abu keliai; G1 – sprendimo vartai po offline trasos;
  „5 5“ – alternatyva perklausiama nauja fraze per `address_confirm` žingsnį, kelios tinkančios
  alternatyvos – adresas perklausiamas (pasirinkimo klausimas nekuriamas); `stuck_backstop` vartuose
  nebeveikia (vartų pabaiga `no_problem_goodbye`); R40 / R41 – prompto papildymas
  `ticket_cancel_confirm.md`.
- 2026-12-09 · **G1 (D3) – Andrius: A, taisomas scenarijus.** Offline trasa (`CLASSIFIER=on`, 0,9,
  layer): 1 → pasiūlymas (1); 2 „Nuo ryto neveikia, niekas nenutiko“ → pasiūlymas (2); 3 „Vakar
  vakare dar veikė“ → limitas `ident_offer_asks_max: 2` išnaudotas → `ask_address`; 4 „Taip“ →
  pasiūlymas (3, patvirtinti, ne spėti); 5 „Petras, nuomininkas“ → `ask_address_2`; 6 „Taip“ →
  `give_up.no_progress` (`declined`). Ėjimai 2–3 atsakė į seną anamnezės klausimą, kurio T19 eiga
  nebeklausia; 3 ėjimas išmestas – „Taip“ priima pasiūlymą, `inform.template` (sustabdyta dėl skolos).
  Variklis nekeičiamas. Legacy G1 krenta abiem atvejais: „nenutiko“ (ne „neveikia“, kaip rašė T21)
  atitinka `\bne\w*` → „ne“ – N4 (kaip I13).
- Įgyvendinant (sesija):
  - **„5 5“** (abu keliai, mechanika): priežastis patvirtinta – `perceive/slots.lookup_heard_address`
    rasdavo 5-5, bet ėjimo skaitymas likdavo „namas 55“, o fazės `_apply_said` jį grąžindavo. Dabar
    vienintelė registre rasta alternatyva pakeičia ir ėjimo skaitymą, `identify.other_reading`
    įsimena; pirmas `address_confirm` sako `reading_confirm` „Ar teisingai supratau — Šiauliai,
    Dainų g., namas 5, butas 5?“. Kelios rastos alternatyvos – nė viena neimama (`ambiguous`).
    Tas pats mechanizmas dabar ima ir „Dainų gatvė 5, butas 55“ (registre tik 5-5): perklausiama
    „namas 5, butas 5“ vietoj „Buto 55 neradau“ – abiem keliais (anksčiau legacy xfail). Testas
    „plikas 5 po `apartment_again`“ perkeltas ant „butas 8“ (be alternatyvų), kad kelias liktų tikrinamas.
  - **Paraidžiavimas be prašymo** (layer): `understanding/rules/identify.spelled_unasked` – gatvės
    klausimui ≥ 2 poros „trumpas žodis + kaip + žodis ≥ 3 raidžių“; fazė ima paraidžiavimą pagal
    skaitytuvo signalą `spelling` (ne pagal `asked.spell`). Legacy – strict xfail.
  - **Problemos vartai:** `stuck_backstop` grąžina None, kol nėra kliento ir problemos. Rasta ir
    tikra kilpa (buvo ir prieš T24): pakartotas „Alio“ vartuose nieko neskaičiavo (`stuck_count` 0,
    `ask_problem_count` 0) – „Kuo galiu padėti?“ be galo. Pirmas pasisveikinimas lieka nemokamas,
    kiekvienas kitas skaičiuojamas į `problem_gate_max_turns` (`intake.greeted`), pabaiga –
    `no_problem_goodbye`, `not_a_customer`. `test_repeat_guard.py` backstop mechanikos testai
    stato būseną po vartų (`problem_type`), ėjimo testai – identifikuotą klientą.
  - **#4:** `cancel_confirm_reasked` atstatomas `_refuse_registration` (naujas raundas), ne
    klausimo sakytojuje (ten ir perklausimas – būtų kilpa).
  - **#5:** `says_same_number` ir `read_ticket_phone` (layer), legacy `ticket_capture` –
    `is_hesitant_yes` → UNCLEAR → `ticket.retry_phone`. Golden R15 („mhm nu“ į `ticket_phone`)
    lūkestis `yes` → `unclear` su `note`.
  - **#6:** R57 `note` – kodėl `farewell`. Nauji golden failo gale: I86 (paraidžiavimas be
    prašymo), I87 („Kaip ir sakiau, Tilžės gatvė“ – ne paraidžiavimas), T14 („Mhm“ – vis dar „taip“).
  - **R40 / R41:** prompto papildymas `ticket_cancel_confirm.md` (sutikimas registruoti – `value
    register`), įrašas `docs/review/PROMPTAI.md`.
  - Testai: `tests/understanding_layer/test_t24_gaps.py` (G1 su klasifikatoriumi 0,9 ir 0,6; „5 5“ –
    taip / mišrus taip / ne / pataisytas butas / klausimas / dvejonė / atsisveikinimas / atsisakymas
    + sekantis ėjimas; alternatyvų vienetiniai; paraidžiavimas; vartai; bilietas), abu režimai, kur
    taikoma. Suite: layer 3610 passed, legacy 3621 passed + `test_phase.py` pataisa (abu režimai
    žali); ruff švarus; `dispatch.check()` → `[]`.
- `/code-review high` (5 radiniai), Andrius: taisyti 1, 3, 4, atskirais commit'ais:
  1. Atšaukimo patvirtinimo ratų skaičius nebuvo ribojamas: kiekvienas vien modelio atsisakymas
     atidarydavo naują ratą (su #4 atstatymu – po du klausimus). Dabar
     `ticket_cancel_rounds_max: 2` (`limits.yaml`), toliau vien modelio atsisakymas registracijos
     nestabdo; kliento žodžiai atšaukia kaip anksčiau.
  3. Paraidžiavimas be prašymo išmesdavo tame pačiame ėjime pasakytą namą – dabar namas ir butas
     lieka (`_apply_said(only=…)`).
  4. „namas 5, butas 5“ formuluotė rinkosi pagal `n == 0` – po atmesto kito adreso jos nebūdavo.
     Dabar pagal kilmę (kartą), nebe laikoma alternatyva pamirštama.
  Po pataisų suite: layer 3615 passed, legacy 3626 passed; ruff švarus.
  Eval (Andrius, pagrindinis checkout): praėjo.
  Liko: 2 (antras „mhm nu“ numeriui paima skambintojo numerį – esamas #80 atsarginis kelias),
  5 (paraidžiavimo slenksčiai kode, ne `limits.yaml`).

## Kaip paleisti šakos eval (Andrius, pagrindinis checkout, A/B toje pačioje sesijoje)
```powershell
git stash push -u -m t24-eval          # tik jei checkout'as nešvarus
git fetch origin
git switch --detach origin/develop
uv run python chatbot_core/src/agent/eval/run_eval.py --runs 3 --json t24_base.json
git switch --detach <T24 paskutinio commit'o sha>
uv run python chatbot_core/src/agent/eval/run_eval.py --runs 3 --json t24_branch.json
uv run python chatbot_core/src/agent/eval/perception/run.py --reading --json t24_reading.json
git switch develop
git stash list                         # jei buvo: rasti t24-eval, apply ir drop
```
Šaka nepush'inta – `git switch --detach <sha>` veikia, nes worktree ir pagrindinis checkout'as
dalijasi repo. Kriterijai: ≥ 156/162 (tikimasi G1 3/3), flaky ≤, golden ≥ 88 be naujų NO / REFUSAL /
FAREWELL klaidų (R40 / R41 – su nauju promptu), p95 (`user_turn` → `agent_reply`) ≤ +10 % prieš
`t24_base`, LLM kvietimų ≤ 1751.

## Rezultatas
Sujungta PR #191 (`9ed784e`). Commit'ai: `ca683f6` (užduotis), `f59989d` (G1 scenarijus), `168abf9`
(kitas skaitmenų skaitymas, neprašytas paraidžiavimas, problemos vartai), `887d64d` (bilietas),
`e5c18bd` (docs); peržiūros pataisos `29f0e76` (atšaukimo ratų riba), `9ec9ac3` (namas su
paraidžiavimu, „namas 5, butas 5“ pagal kilmę). Suite: layer 3615, legacy 3626 passed; ruff švarus;
`dispatch.check() == []`. Eval (Andrius) praėjo.

Liko: review #2 (antras „mhm nu“ → skambintojo numeris per #80 kelią), #5 (paraidžiavimo slenksčiai
kode), kelių tinkančių alternatyvų pasirinkimo klausimas, legacy strict xfail (neprašytas
paraidžiavimas, „butas 8“) – kartu su N4 arba atskira nedidelė užduotis.
