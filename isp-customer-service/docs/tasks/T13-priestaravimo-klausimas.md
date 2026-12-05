# T13 — Prieštaravimo klausimas: nuskamba arba nepažymimas

**Būsena:** retro · **Šaka:** `fix/contradiction-question` · **ROADMAP:** D-05 taisymai (T10 peržiūros radiniai)

## Tikslas
Faktų prieštaravimo klausimas (D-05) pažymimas užduotu tik tada, kai tikrai nuskamba, ir
`flip` abejonė užduodama bei uždaroma.

## Kodėl
T10 peržiūra rado du defektus; abu atkurti laikinu testu per `stage.plan` ant `1a04014`
(CUST009, `no_mac_observed`, `case.solution = 0`):

1. **Klausimas dingsta Case ėjime.** `reply._conflict_words` iškart pažymi `asked`, o
   `stage.plan` atmeta `diagnosis.*` scenarijų, kai planas yra `case.*`. Išeina `case.reach`,
   `contradiction.asked = True`, ir kitas kliento sakinys skaitomas kaip atsakymas į neištartą
   klausimą.
2. **`flip` neužduodama niekada.** Ją atidaro `analyst/node.py` (`already_answered`) ir
   `perceive/evidence.py` (`_story_flip_gate`), bet `hypothesis.ask` kviečiamas tik su
   `"conflict"` (užduodantis kodas dingo su evidence drive, `75e35a2` laikų valymas). Abejonė lieka
   atvira ir `hypothesis.doubt` atmeta visus naujus prieštaravimus.

## Sprendimas (Andrius patvirtino)
- Case, prieš pateikdamas **klausimą ar nurodymą** (`_step_plan`, `_learn`, `solve`), patikrina,
  ar yra užduotinas prieštaravimas. Jei yra, savo ėjimo nesudaro: klausimą pasako esamas reply
  sluoksnis. Veiksmai, išvados, registracija, meistro reikalavimas ir „negaliu dabar“ eina kaip ėję.
- Sulaikant atšaukiamos žingsnio žymės (`step_said`, `guide_said`, `awaiting`,
  `pending_evidence_key`), kad atsakymas nebūtų priskirtas žingsniui.
- Atsakymo į prieštaravimą ėjime neveikia konteksto skaitymas kitam trūkstamam faktui.
- `flip`: nauja frazė „Tik pasitikslinsiu — supratau, kad {a}. Ar teisingai?“. Taisyklės dėl kito
  atviro klausimo ir trūkstamų žodžių tos pačios kaip `conflict`.
- `flip` atsakymas: „taip“ arba pakartota reikšmė → faktas įrašomas; „ne“, nauja reikšmė, neaišku,
  klausimas, atsisakymas, atsisveikinimas → neįrašomas (nauja reikšmė įrašoma). Atsakytas
  prieštaravimas nebekeliamas (`conflicts_settled`, taip pat vartuose).
- „taip/ne“ skaitomas `detect_yes_no`, ne `fact_confirm_yes` poeilutėmis („jo“ randama „jokio“).
- Analitiko `already_answered` filtruojamas kaip `contradiction` (leistina reikšmė, neatsakyta).

## Apimtis
- Daroma: tai, kas aukščiau; testai per `stage.plan`; `docs/ARCHITECTURE.md` §5.3, §6, §14.
- Nedaroma: `conflict` atsakymo skaitymo taisyklės (T07), kitos `ARCHITECTURE.md` §8 skylės.

## Atlikta, kai
- [x] abu keliai padengti testais per `stage.plan`, įskaitant ėjimą po klausimo
- [x] atsakymų rūšys: taip, ne, nauja reikšmė, klausimas, atsisakymas, atsisveikinimas, padėjimas,
      atsakymas į kitą klausimą ar faktas ne vietoje, vardas ar rolė vietoj reikšmės
- [x] testai žali (`uv run pytest`), ruff švarus
- [ ] eval: prieš paleidžiant klausti
- [x] `docs/ARCHITECTURE.md` §5.3, §6, §14

## Sprendimai eigoje
- T10 ir T11 sujungti prieš įgyvendinimą; šaka perkelta ant naujo `develop`.
- Papildomai prie plano: `stage.plan` grąžina klausimą į „užduotiną“, jei nesulaikomas Case ėjimas
  (`case.confirm`, `case.how_to` ir pan.) jį atmeta; `turn.contradiction_answer` neleidžia
  atsakymo priskirti Case žingsniui (ir „Gerai“ nelaikomas „darau“).
- Pasekmė: „padariau“, pasakytas atsakant į prieštaravimo klausimą, žingsnio neužbaigia —
  nurodymas pakartojamas.
- `test_analyst_signals`: `already_answered` pavyzdys pakeistas į katalogo faktą (`outlet_works`).

## Rezultatas
- Sujungta į `develop`: PR #170 (merge `4b9ab47`; commit'ai `6703863`, `f1249bd`, `2c691c1`).
- Testai: `tests/understanding/test_contradiction_on_case_turns.py`; visas `pytest`
  2761 passed, 13 skipped, 31 xfailed; ruff švarus. Eval ir gyvas skambutis netikrinti.
- Neapimta: balsu nutrauktas, neišgirstas prieštaravimo klausimas lieka pažymėtas užduotu;
  „padariau“, pasakytas atsakant į prieštaravimo klausimą, žingsnio neužbaigia.
- Retro pamokos: `docs/lessons.md` (2026-12-04, T13).
