# T07 — Faktų konflikto klausimas be vidinių reikšmių

**Būsena:** vykdoma · **Šaka:** `fix/evidence-conflict-wording` · **ROADMAP:** P1 (po projekto peržiūros 2026-11-26) · **Modelis:** Opus

## Tikslas
Kai klientas prieštarauja tam, ką sakė anksčiau, agentas klausia aiškiai lietuviškai, be vidinių reikšmių,
ir šis klausimas nepertraukia jau vykstančio sprendimo (pvz., registracijos sutikimo).

## Kodėl
Gyvame skambutyje (2026-11-27 15:43, `logs/sessions/20261127-154322-987926-0001.txt`, skolos atvejis) agentas
klientui pasakė: „Norėčiau patikslinti dėl „restored“: pirmiau supratau „neturite“, o dabar — „paid“.
Kaip yra iš tiesų?“ Klientas nesuprato. Klausimas pasikartojo, kai klientas atsakė „Registruokit“ į
pasiūlymą registruoti — sutikimas buvo pertrauktas. Tai išgirs kiekvienas klientas su skolos ginču.

Šaltinis: `chatbot_core/src/agent/decide/rules/reply.py` ~229–242 (`hypothesis.ask(..., "conflict")`,
`gloss_label` / `gloss_value` iš `agent/evidence`, frazė `identification.evidence_conflict`).

## Apimtis
- Daroma:
  1. Rasti, kodėl `gloss_label` / `gloss_value` grąžina vidines reikšmes („restored“, „paid“) ir kodėl
     „neturite“ / „paid“ laikomi konfliktu (ar tai tikrai tas pats faktas).
  2. Kiekvienam faktui, kuris gali patekti į konfliktą, LT pavadinimas ir reikšmės — YAML'e. Jei LT
     reikšmės nėra, konflikto klausimas nesakomas su žaliu tekstu (saugus kelias, pvz. bendras patikslinimas).
  3. Konflikto klausimas neperima eilės, kai laukiama atsakymo į kitą variklio klausimą (registracijos sutikimas,
     patvirtinimas). Pagal CLAUDE.md taisyklę „A new engine question lists its answers“ — surašyti atsakymų rūšis
     ir testuoti kiekvieną.
  4. Testai: skolos ginčas („Aš mokėjau“, „Mokėjau 50 eurų“) → aiškus klausimas arba registracija; „Registruokit“
     po pasiūlymo → registracija, ne konflikto klausimas. Eval scenarijus šiam keliui (`--only`).
- Nedaroma: skolos ginčo logikos perdarymas; trumpas „taip“ (T06).

## Atlikta, kai
- [ ] nė vienas variklio klausimas nesako vidinės reikšmės (testas per visus konfliktuojančius faktus)
- [ ] „Registruokit“ po pasiūlymo veda į registraciją
- [ ] eval scenarijus skolos ginčui praeina 3/3 (`--only`)
- [ ] testai žali (`uv run pytest`), ruff švarus
- [ ] frazės pakeitimas — `docs/review/PROMPTAI.md`; radinys — `docs/demo/DERINIMO_RADINIAI.md`

## Sprendimai eigoje
- **Priežastis** (iš `logs/sessions/20261127-154322-987926-0001.jsonl`): perception LLM į „Aš mokiau“ įrašė
  `restored=no`; analitikas „Mokėjau“ pažymėjo kaip `contradiction` faktui `restored` su reikšme `paid`, kurios tas
  faktas neturi (`yes`/`no`). Tikro konflikto nebuvo. `restored` neturi `fact_label`, `paid` — jokio vertimo, todėl
  `gloss_*` grąžino žalius tekstus. Taisyklė stovėjo prieš `debt_offer_turn`, o analitikas tą patį signalą kėlė kas eilę.
- **Žodžiai:** {a}/{b} — tik paruošti `evidence.said_back` sakiniai (`case_rule.fact_words`); `{topic}` išmestas.
- **Nėra LT sakinio → neklausti** (Andrius 2026-11-28): konfliktas išsprendžiamas tyliai, lieka naujausias kliento žodis.
- **Atviras kito savininko klausimas → atmesti** (Andrius 2026-11-28): `safety`/`ident`/`inform`/`ticket` arba skolos
  dialogas (`facts`/`asked`) — konfliktas atmetamas, ne atidedamas (atidėtas iššoktų po registracijos).
- **Analitiko vartai:** reikšmė turi būti fakto kataloge (`fact_catalog.client_facts`), skirtis nuo esamos, raktas dar
  neišspręstas šiame skambutyje (`diagnosis.conflicts_settled`).
- Eval scenarijus — naujas `R4c_debt_dispute_bare_paid` failo gale (R4 lieka T06).

## Rezultatas
(commit'ai, compare URL, kas liko)
