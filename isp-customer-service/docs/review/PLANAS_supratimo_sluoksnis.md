# Planas: supratimo sluoksnis (po identifikacijos)

> **Būsena:** sutrumpintas planas (A dalis) patvirtintas 2026-12-07; originalus pasiūlymas (B dalis)
> lieka kaip šaltinis ir kontekstas užduočių sesijoms.
> **Paremta:** `develop` @ `675d116` (2026-12-05).
> **Kaip naudoti:** užduotys kuriamos pagal **A dalį**. B dalies skyriai (architektūra, kontraktai,
> taisyklės, rizikos, pamokos) yra kontekstas, kurį verta įdėti į kiekvienos užduoties sesiją.
> Kur A ir B nesutampa, galioja A.

---

# A. Sutrumpintas planas (Patarėjo redakcija, patvirtinta)

## A.1 Kodėl trumpinama

- Siekis: **greičiau** pakeisti supratimą, kad agentas mažiau priklausytų nuo kode surašytų frazių;
  geresnė latencija ir natūralumas. Pirma pagrindinis architektūrinis pakeitimas, tada prie jo
  derinama, ką dar reikia pataisyti.
- **GPU nėra.** Vietinio modelio stendas (B: S09) ir vietinis skaitytuvas su vLLM perkeliami į
  Production track. Dabar skaitytuvas naudoja esamą hosted modelį (Scaleway `gemma-4-26b-a4b-it`)
  per `services/llm/client.py` su `response_format`.
- Latencijos laimėjimas: tekstą dabar skaito keli atskiri LLM kvietimai (`understand`,
  `understand_ticket`, `understand_identity`, `classify_problem_llm`,
  `identify_phase._llm_reading`) ir šimtai rankinių frazių patikrų `decide/`. Juos keičia
  **vienas skaitytuvas per ėjimą** su JSON schema iš `Expectation`.
- 16 užduočių per 8+ savaites prieš demo yra per didelė rizika ROADMAP Stage 2–5 atžvilgiu.

## A.2 Eilė

```
T18 (U1) ─► T19: U3+U4 viena užduotis — fazė įjungta pagal nutylėjimą, senas ident. kelias ištrintas
              (U2 atsisakoma: R3/R4 sprendžiami T20 per handlerius)
                        │
T20 (N1)  PAGRINDINIS PAKEITIMAS
          D-29 · contracts (Expectation / Reading) · vienas LLM skaitytuvas su schema
          · validatorius · dispatcher su startup patikra
          Iškart perkeliama: bilieto kontaktai (uždaro ROADMAP E6) + identifikacija
          Viena vėliava UNDERSTANDING=legacy|layer → eval palygina abu kelius
                        │
N2  head / closing / dialog / reply per sluoksnį          (B: S12, S13)
N3  Case žingsniai, kartu su D-27 etapais                 (B: S14)
N4  lemos (spaCy / Stanza, CPU) greitoms taisyklėms · seni skaitytuvai ištrinami · CI siena
                                                          (B: S08, S05, S15)
──  Production track: vietinio modelio stendas su GPU, vLLM guided output, licencijų auditas
                                                          (B: S09, S10 vietinė dalis, S16)
```

Atskirai, bet kada: `langchain` / `langsmith` išėmimas iš `chatbot_core/pyproject.toml`
(B: S16 dalis), jei patvirtinta, kad nenaudojami.

## A.3 Ko atsisakoma arba kas atidedama

| Atsisakoma / atidedama | Kodėl |
|---|---|
| S01 inventoriaus dokumentas | lieka tik skaičiavimo skriptas T20 viduje |
| Shadow vėliava kiekvienam klausimui | viena bendra `UNDERSTANDING=legacy\|layer`; eval lygina kelius |
| Auksinis rinkinys ≥300 | ~100 peržiūrėtų atvejų iš logų ir eval; plečiama kartu su migracija |
| Testų matricos generatorius | testai rašomi per `stage.plan` kiekvienam perkeltam klausimui |
| S05 CI siena dabar | N4, kai teksto vietų nebėra kur perkelti |
| U2 (patvirtinimai R3, R4) | rankinis frazių kodas, kurį T20 pakeistų; sprendžiama T20 handleriais |

## A.4 Kas paliekama

- **Esamas test suite** (~2 980 testų) yra apsauginis tinklas. Lūžę testai neišmetami:
  atnaujinami lūkesčiai, priežastis užrašoma užduoties „Sprendimai eigoje“.
- **Startup patikra:** kiekvienam klausimui yra handleris kiekvienai `AnswerKind`.
- **Eval:** smulkiems žingsniams `--runs 1`, užduoties pabaigoje `--runs 3` su vėliava
  (Andrius paleidžia iš pagrindinio checkout'o).
- **Gyvi balso skambučiai** po T20: ID-1, 2, 6, 7 ir bilieto scenarijus.

## A.5 Atviri klausimai (B §9): kas nuspręsta, kas rekomenduojama

| # | Klausimas | Būsena |
|---|---|---|
| 4 | GPU stendui | **Nuspręsta:** GPU nėra; vietinis modelis tik produkcijoje |
| 2 | Shadow vėliava | **Nuspręsta (sutrumpintas planas):** viena `UNDERSTANDING=legacy\|layer` |
| 1 | „`decide/` neskaito teksto“ galutinis tikslas | Rekomendacija: taip; išimtis – citatą perkelti į notes be atitikimo. `resolve_address` lieka įrankiu. Įrašoma D-29 (T20) |
| 3 | Realių skambučių frazės auksiniame rinkinyje | Rekomendacija: eval ir Andriaus bandomieji skambučiai su demo klientais (be realių asmens duomenų) |
| 5 | Case žingsniai ir D-27 | Rekomendacija: kartu su D-27 etapais (N3) |
| 6 | Vieta ROADMAP'e | Rekomendacija: T20 pakeičia E6; N2–N4 po E2b ir E3, jei nenuspręsta kitaip |

## A.6 Užduotys

- **T19** — U3+U4: likusios senojo kelio vietos (prieš fazės perėmimą, problemos vartai,
  persijungimas po adreso keitimo) perkeliamos į fazę; fazė įjungta pagal nutylėjimą; senas kelias,
  vėliava `PHASE_OWNED` ir `phase_owned` eval scenarijuose ištrinami; pilnas eval.
  Tekstą Patarėjas paruoš po T18 sujungimo.
- **T20** — N1: užduoties tekstas suderintas 2026-12-07; sesija paleidžiama, kai T19 sujungta.
  Pirmu commit'u įrašomas `docs/tasks/T20-supratimo-sluoksnis.md`.

---

# B. Originalus pasiūlymas

> **Kam:** Patarėjui (planuojančiam agentui), kuris skirsto užduotis per `/plan-task`, ir Andriui.
> **Būsena:** pasiūlymas; sutrumpintas variantas – A dalis.
> **Kaip naudoti:** 1–4 skyriai yra bendras kontekstas, kurį verta įdėti į kiekvienos užduoties sesiją.
> 5 skyriuje kiekviena užduotis (`S01`…`S16`) parašyta pagal `docs/tasks/README.md` šabloną.
> `S` numeriai yra tik šio plano vidiniai.

---

## Turinys

1. [Tikslas ir kodėl](#1-tikslas-ir-kodėl)
2. [Tikslinė architektūra](#2-tikslinė-architektūra)
3. [Taisyklės, kurios galioja visoms užduotims](#3-taisyklės-kurios-galioja-visoms-užduotims)
4. [Etapai, priklausomybės ir eiliškumas](#4-etapai-priklausomybės-ir-eiliškumas)
5. [Užduotys S01–S16](#5-užduotys)
6. [Rizikos ir atsitraukimas](#6-rizikos-ir-atsitraukimas)
7. [Priėmimo vartai ir matavimai](#7-priėmimo-vartai-ir-matavimai)
8. [Ko nedarome](#8-ko-nedarome)
9. [Atviri klausimai savininkui](#9-atviri-klausimai-savininkui)
10. [Kaip dirbti su Claude šiame plane](#10-kaip-dirbti-su-claude-šiame-plane)

---

## 1. Tikslas ir kodėl

### Tikslas

Iškelti **kalbos supratimą** iš variklio (`decide/`) į atskirą **supratimo sluoksnį**. Variklis
gauna tik tipizuotą `Reading` (atsakymo rūšis, reikšmė, citata, šaltinis, pasitikėjimas) ir pagal
jį sprendžia. Žalio skambintojo teksto variklis nebeskaito.

### Kodėl

1. **Sprendimų kodas skaito tekstą.** Pavyzdys: `decide/rules/identify_phase.py:155` `read_answer()`
   tikrina `text.lower()`, `vocab("address_refused")`, o komentaras sako `„jo" inside „rajonas" is no yes`.
   Teksto atitikimo vietų (`.lower()`, `_words`, `startswith`, `re.search`, `utterance`) `decide/`
   failuose (apytiksliai, pagal šablonus): `case_rule.py` 71, `reply.py` 54, `ticket.py` 49,
   `identification.py` 35, `identify_phase.py` 19, `head.py` 17.
2. **Iš to kyla pasikartojanti klaidų klasė.** `docs/lessons.md`: bent 8 iš ~33 pamokų yra apie
   praleistą atsakymo rūšį arba žodžių atitikimą (T01, T04, T07, T09, T11×2, T12, T16). Daugumą rado
   tik `/code-review`, o ne testai.
3. **Lietuvių morfologija daroma rankomis:** stiebai, poeilutės, `same_number_words`,
   `big_city_stems`, FAQ raktažodžiai. Retrieval pusėje taip pat naudojamas „savas lietuviškas
   stemming“ (`pyproject.toml`). Rankiniu kodu tai sunkiausia padaryti teisingai.
4. **`CLAUDE.md` taisyklė „A new engine question lists its answers“ vykdoma ranka.** Planas paverčia
   ją kodo struktūra: kiekvienas klausimas deklaruoja handlerius visoms atsakymo rūšims, o startup
   validacija patikrina, kad nė vieno netrūksta.
5. **Latencija ir vietiniai modeliai.** Kai skaitymas turi aiškų kontraktą, jį galima atiduoti mažam
   vietiniam modeliui su apribota išvestimi (vLLM + XGrammar), o vėliau keisti modelį neliečiant variklio.

### Kas NESIKEIČIA (principai lieka)

- **Variklis sprendžia, LLM skaito ir kalba.** Planas šį principą sustiprina.
- Faktas tik su citata, telemetrija svarbesnė už žodžius, žinios YAML, vienas `TurnPlan` per ėjimą.
- Žmogus pasiekiamas tik per bilietą (D-13).

---

## 2. Tikslinė architektūra

```mermaid
flowchart TD
  ASR[ASR tekstas] --> UL

  subgraph UL["SUPRATIMO SLUOKSNIS  agent/understanding/"]
    N["① Normalizacija<br/>skaičiai (lt_text), lemos"]
    R["② Taisyklių skaitytuvai<br/>uždari trumpi atsakymai pagal lemas"]
    L["③ LLM skaitytuvas<br/>apribota išvestis, schema iš Expectation"]
    V["④ Validatoriai<br/>citata yra ir palaiko reikšmę,<br/>confidence, LLM-only ir negrįžtama → patikslinti"]
    N --> R -->|neperskaitė| L --> V
    R -->|perskaitė| V
  end

  ENG -- "Expectation" --> UL
  V -- "Reading" --> ENG

  subgraph ENG["VARIKLIS  decide/  (be teksto)"]
    D["Dispatcher<br/>Reading.kind → handler"]
    C[Case · fazės · bilietas · uždarymas]
    D --> C
  end

  ENG --> PLAN[TurnPlan] --> SPK[narrate / speak]
```

### 2.1 Kontraktai

```python
# agent/understanding/contracts.py  (S04)

class AnswerKind(StrEnum):
    YES = "yes"
    NO = "no"
    VALUE = "value"                 # nauja reikšmė laukiamam slotui
    QUESTION = "question"           # skambintojas klausia
    REFUSAL = "refusal"             # nenori atsakyti / tęsti
    FAREWELL = "farewell"           # atsisveikina
    OTHER_ANSWER = "other_answer"   # atsako į kitą klausimą arba sako faktą ne savo eilėje
    UNCLEAR = "unclear"             # nesuprasta → perklausti kitais žodžiais

class Expectation(BaseModel):       # variklis → sluoksniui
    question_id: str                # "ticket_phone", "address_confirm", "step:lights", ...
    expects: Literal["yes_no", "value", "yes_no_or_value", "choice", "open"]
    value_type: str | None          # "phone", "hours", "street", "fact:lights", ...
    choices: list[str] | None       # leidžiamos reikšmės (canonical), jei uždaras rinkinys
    anchor: str                     # paskutinis agento klausimas (kontekstui ir LLM)

class Reading(BaseModel):           # sluoksnis → varikliui
    kind: AnswerKind
    value: Any | None
    quote: str                      # skambintojo žodžiai, patikrinti, kad yra tekste
    source: Literal["rule", "llm"]
    confidence: float
    side_facts: list[Fact] = []     # faktai, pasakyti ne savo eilėje (D-23 notes, in_passing)
```

### 2.2 Klausimo aprašas su handleriais

```python
# Kiekvienas variklio klausimas registruojamas taip (S06):
Question(
    id="ticket_phone_readback",
    expectation=Expectation(expects="yes_no_or_value", value_type="phone", ...),
    handlers={
        AnswerKind.YES:          commit_phone,
        AnswerKind.NO:           ask_phone_again,
        AnswerKind.VALUE:        read_back_new_phone,
        AnswerKind.QUESTION:     answer_then_repeat_readback,
        AnswerKind.REFUSAL:      keep_caller_id_and_note,
        AnswerKind.FAREWELL:     leave_unconfirmed_note,
        AnswerKind.OTHER_ANSWER: park_fact_then_repeat_readback,
        AnswerKind.UNCLEAR:      repeat_readback_other_words,
    },
)
# Startup validacija: trūksta handlerio bet kuriai AnswerKind → klaida, servisas nepasileidžia.
```

### 2.3 Kas kur

| Lieka variklyje (`decide/`, `case.py`) | Keliauja į sluoksnį (`understanding/`) |
|---|---|
| Kortelės, Case, diagnozė | `identify_phase.read_answer` ir panašūs skaitytuvai `decide/rules/*` |
| Fazių perėjimai, head guards logika | `perceive/detectors.py` atitikimas, `locales/lt/vocabulary.yaml` skaitymas |
| `TurnPlan`, gate, registracijos priežastys | `same_number_words`, `ident_same_address`, `big_city_stems`, FAQ raktažodžiai |
| Ledger, telemetrija > žodžiai | `adapters/asr/lt_text.py` normalizacija (naudojama per sluoksnį) |
| **Ką daryti** su kiekviena `AnswerKind` | **Kaip atpažinti** `AnswerKind` ir reikšmę |

`perceive/` mazgas lieka grafe, bet jo vidus pamažu tampa sluoksnio kvietimu.

---

## 3. Taisyklės, kurios galioja visoms užduotims

1. **Elgsena keičiama tik per šešėlinį režimą.** Kiekvienas perkeltas klausimas pirma veikia
   `shadow`: sprendžia senas skaitytuvas, naujas skaito lygiagrečiai, o nesutapimai rašomi į trace
   (`understanding_disagreement`). Perjungiama tik peržiūrėjus nesutapimus. Vėliava
   `UNDERSTANDING=<question_id>:legacy|shadow|layer`, kaip `PHASE_OWNED` (env > config puslapis > numatyta).
   *(A dalyje supaprastinta: viena `UNDERSTANDING=legacy|layer`.)*
2. **Auksinis rinkinys yra matas.** Kiekviena užduotis, liečianti skaitymą, paleidžia
   `eval/perception/run.py` ir negali pabloginti nė vieno `cases_reviewed.json` atvejo (pamoka T16:
   lyginti, ką pagauna senas ir naujas).
3. **Atsakymų rūšių sąrašas su sekančiu ėjimu.** Kiekvienam perkeltam klausimui testas per
   `stage.plan` kiekvienai `AnswerKind` **ir** sekančiam ėjimui (CLAUDE.md design rules, T04, T09 pamokos).
4. **LLM vienas nekeičia nieko negrįžtamo.** `Reading` su `source="llm"`, kuris atmestų, ištrintų
   ar užbaigtų (NO, REFUSAL, FAREWELL), varikliui reiškia tik patikslinimo klausimą. Tai T11
   principas, įgyvendinamas bendrai, validatoriuje.
5. **`decide/` neima naujo teksto atitikimo.** Nuo S05 bet kokia nauja `vocab(...)`, `.lower()` ar
   `in text` vieta `decide/` yra review klaida.
6. **Dokumentai tame pačiame PR** (T10 pamoka): `ARCHITECTURE.md` §6, §8, §14 vietos apie pakeistą skaitymą.
7. **Eval su vėliava prieš `peržiūra`** (T09 pamoka), iš pagrindinio checkout'o, kaip sutarta `CLAUDE.md`.
8. **Promptų keitimai** per `docs/review/PROMPTAI.md` su savininko sutikimu (CLAUDE.md).

---

## 4. Etapai, priklausomybės ir eiliškumas

### 4.1 Etapai

| Etapas | Užduotys | Rezultatas | Ar galima lygiagrečiai su identifikacijos balso testais |
|---|---|---|---|
| **A. Pagrindas (be elgsenos keitimo)** | S01, S02, S03, S04, S05 | Inventorius, auksinis rinkinys, sprendimas D-29, kontraktai, siena | **Taip**, identifikacijos neliečia |
| **B. Mechanizmas ir pilotas** | S06, S07 | Dispatcher + pirmas klausimas sluoksnyje (bilieto kontaktai) | **Taip** |
| **C. Kalbos įrankiai** | S08, S09, S10 | Lemos, vietinio LLM stendas, apribota išvestis | Taip |
| **D. Migracija** | S11, S12, S13, S14 | Identifikacija, head guards, reply, case žingsniai | **S11 tik po senojo identifikacijos kelio ištrynimo** |
| **E. Uždarymas** | S15 | Siena klaidos režimu, `decide/` be teksto | — |
| **Šalia** | S16 | Licencijų auditas on-prem | Taip, nepriklausomas |

### 4.2 Priklausomybių grafas

```mermaid
flowchart LR
  S01[S01 Inventorius] --> S03[S03 D-29 sprendimas]
  S02[S02 Auksinis rinkinys] --> S07
  S03 --> S04[S04 Kontraktai + fasadas]
  S04 --> S05[S05 Siena: įspėjimai]
  S04 --> S06[S06 Dispatcher + validacija]
  S06 --> S07[S07 Pilotas: bilieto kontaktai]
  S02 --> S08[S08 Lemos]
  S04 --> S08
  S02 --> S09[S09 Vietinio LLM stendas]
  S09 --> S10[S10 Apribota išvestis]
  S04 --> S10
  S07 --> S11
  ID[[Identifikacija: senas kelias ištrintas]] --> S11[S11 Identifikacija → sluoksnis]
  S08 --> S11
  S07 --> S12[S12 Head guards, closing, dialog]
  S07 --> S13[S13 reply: prieštaravimai]
  S12 --> S14[S14 Case žingsniai]
  S11 --> S15[S15 Siena: klaidos]
  S13 --> S15
  S14 --> S15
  S16[S16 Licencijos] -.-> S10
```

### 4.3 Siūloma eilė

```
Sav. 1–2  (kartu su identifikacijos balso testais)
          S01 ─► S03 ─► S04 ─► S05
          S02 (kaupia ir balso testų ėjimus)
          S16 (šalia, bet kada)
Sav. 3    S06 ─► S07 (shadow → layer)
Sav. 4–5  S08 ‖ S09 ─► S10
          [identifikacija: senas kelias ištrintas]
Sav. 6–7  S11 ‖ S12 ‖ S13
Sav. 8+   S14 (etapais, kartu su D-27) ─► S15
```

Savaitės yra orientacinės, eilę nustato savininkas. *(Galiojanti eilė – A.2.)*

---

## 5. Užduotys

> Laukas **Priklauso nuo** padeda nustatyti eilę. **Modelis** yra rekomendacija sesijai.
> A dalyje: S03, S04, S06, S07, S10 (hosted dalis), S11 sujungtos į T20; S12+S13 → N2;
> S14 → N3; S05+S08+S15 → N4; S09, S10 vietinė dalis, S16 → Production track.

---

### S01 — Inventorius: kur `decide/` skaito tekstą

**Būsena:** planuojama · **Šaka:** `docs/understanding-inventory` · **ROADMAP:** Stage 2 (E5 papildymas)
**Priklauso nuo:** — · **Modelis:** Opus (analizė), Explore subagentai po failą

#### Tikslas
Pilna lentelė: kiekviena vieta `decide/` (ir `case.py`, `closing.py`, `phase.py`), kuri skaito
žalią tekstą arba žodyną, su `failas:eilutė`, ką atpažįsta (kurią `AnswerKind` ar `value_type`),
į kokį klausimą atsakoma ir kokie testai ją dengia.

#### Kodėl
Be inventoriaus nežinoma migracijos apimtis ir kiek reikės `Expectation` tipų. Tai taip pat
pradinis matas, kuris turi mažėti iki 0 (S15).

#### Apimtis
- Daroma: `docs/review/SUPRATIMAS_INVENTORIUS.md`: lentelė (failas:eilutė · funkcija · klausimas /
  kontekstas · ką atpažįsta · žodynas (`vocab` raktas) · testai); suvestinė pagal failą ir `AnswerKind`;
  sąrašas klausimų, kuriems reikės `Expectation`.
- Daroma: skriptas `scripts/understanding_inventory.py`, kuris suskaičiuoja vietas (vėliau S05 / S15 matas).
- Nedaroma: jokio kodo keitimo `src/`.

#### Atlikta, kai
- [ ] Lentelėje yra visos `decide/` vietos, kurias randa skriptas (rankiniu būdu patikrinta ≥ 20 % atsitiktinai)
- [ ] Kiekvienai vietai nurodyta `AnswerKind` / `value_type`
- [ ] Klausimų sąrašas su apytiksliu `Expectation` tipų skaičiumi
- [ ] Skriptas paleidžiamas `uv run python scripts/understanding_inventory.py` ir išveda skaičių pagal failą

#### Pastabos sesijai
- Explore subagentams **neleisti testų** (T05 pamoka) arba duoti worktree receptą.
- Ieškoti ne tik `decide/`: `perceive/detectors.py` funkcijos, kviečiamos iš `decide/`, irgi skaičiuojamos.

---

### S02 — Auksinis rinkinys v2: `Reading` formatas ir ≥300 atvejų

**Būsena:** planuojama · **Šaka:** `feat/perception-eval-reading` · **ROADMAP:** Stage 2
**Priklauso nuo:** — (gali prasidėti iš karto; S04 formatą tik patvirtina) · **Modelis:** Sonnet (kodas), Opus (žymėjimo taisyklės)

#### Tikslas
`eval/perception/` pradeda vertinti **`Reading`** (`kind`, `value`, `quote` yra tekste) ne tik
`turn_type` ir `facts`. Rinkinyje yra ≥300 peržiūrėtų atvejų iš realių ir eval skambučių, padengiančių
visas `AnswerKind` ir pagrindinius klausimus (bilietas, identifikacija, žingsniai, uždarymas).

#### Kodėl
Tai vienintelis matas, kuriuo galima palyginti seną ir naują skaitymą, modelius ir lemas. Dabar
`cases_reviewed.json` turi 10 atvejų, `cases.json` 120 (neperžiūrėtų).

#### Apimtis
- Daroma: atvejo formatas papildomas `expect.reading: {kind, value}` ir `context.question_id`,
  `context.expects`, `context.value_type`; senas formatas palaikomas.
- Daroma: `run.py` ataskaita pagal `AnswerKind` ir `question_id` (tikslumas, painiavos matrica).
- Daroma: rinkimo skriptas iš `logs/sessions/*` trace'ų ir eval stenogramų (`agent anchor`, frazė),
  kandidatai rašomi į `cases.json`; žmogus perkelia į `cases_reviewed.json`.
- Daroma: identifikacijos balso testų ėjimai įtraukiami, kai jie atsiras.
- Nedaroma: skaitymo logikos keitimas.

#### Atlikta, kai
- [ ] ≥300 atvejų `cases_reviewed.json`, kiekvienai `AnswerKind` ≥ 15
- [ ] Atvejai, kurie istoriškai buvo klaidos (lessons T04, T09, T11, T16, „jo“/„rajonas“), įtraukti
- [ ] `run.py --only reviewed` duoda pradinį tikslumą (baseline) pagal `AnswerKind`, įrašytas į `docs/review/SUPRATIMAS_BASELINE.md`
- [ ] testai žali, ruff švarus

#### Pastabos sesijai
- Žymėjimo taisyklės (kas yra `OTHER_ANSWER`, o kas `VALUE`) aprašomos `eval/perception/README.md` prieš žymint.
- Atvejis su asmens duomenimis (telefonas, adresas) iš realių skambučių: demo pasaulio duomenys tinka, realūs ne.

---

### S03 — Sprendimas D-29: supratimo sluoksnis

**Būsena:** planuojama · **Šaka:** `docs/d29-understanding-layer` · **ROADMAP:** Stage 2
**Priklauso nuo:** S01 (skaičiai) · **Modelis:** Opus

#### Tikslas
`DECISIONS.md` įrašas D-29: kas yra supratimo sluoksnis, kontraktai `Expectation` / `Reading`,
taisyklė „`decide/` neskaito teksto“, šešėlinis režimas ir migracijos tvarka. `ARCHITECTURE.md`
gauna naują skyrių (tikslinė būsena, pažymėta kaip „planuojama“).

#### Kodėl
`CLAUDE.md`: jei pakeitimas prieštarauja D-xx, sesija turi sustoti. Būsimos užduotys turi remtis
užrašytu sprendimu, ne šiuo planu.

#### Apimtis
- Daroma: D-29 (kontekstas, sprendimas, alternatyvos: palikti kaip yra / tik lemos / tik LLM; pasekmės).
- Daroma: santykis su D-23…D-27 (fazės): fazė lieka variklyje, skaitymas sluoksnyje.
- Daroma: `CLAUDE.md` design rules papildomas viena eilute apie `decide/` ir tekstą (įsigalioja nuo S05).
- Nedaroma: kodas.

#### Atlikta, kai
- [ ] D-29 suderintas su Andriumi
- [ ] `ARCHITECTURE.md` skyrius „Understanding layer (planned)“
- [ ] `CLAUDE.md` eilutė

---

### S04 — Kontraktai ir fasadas `understand(expectation, text) → Reading`

**Būsena:** planuojama · **Šaka:** `feat/understanding-contracts` · **ROADMAP:** Stage 2
**Priklauso nuo:** S03 · **Modelis:** Opus (dizainas), Sonnet (įgyvendinimas)

#### Tikslas
Naujas paketas `agent/understanding/` su `contracts.py` (`AnswerKind`, `Expectation`, `Reading`,
`Fact`) ir fasadu `understand()`, kuris **viduje kviečia esamus skaitytuvus** (`perceive/detectors.py`,
`perceive/understand.py`, `lt_text`). Elgsena nesikeičia.

#### Kodėl
Siena atsiranda be rizikos, ir visos tolesnės užduotys turi į ką remtis.

#### Apimtis
- Daroma: kontraktai (Pydantic), fasadas, `Reading` rašomas į trace (`understanding_reading`).
- Daroma: `GraphState.turn` gauna `expectation` ir `reading` laukus (scratch, kaip `plan`).
- Daroma: vėliava `UNDERSTANDING` (formatas iš §3.1) su config puslapio palaikymu kaip `PHASE_OWNED` (T15 pamokos dėl `os.environ` ir normalizuotų reikšmių).
- Nedaroma: joks `decide/` kodas dar nekeičiamas.

#### Atlikta, kai
- [ ] `understand()` grąžina `Reading` visiems S02 rinkinio atvejams (tikslumas = baseline, nes kviečia tą patį)
- [ ] trace rodo `understanding_reading` dashboard'e (bent kaip JSON)
- [ ] testai žali (pilnas suite, T15 pamoka), ruff švarus
- [ ] eval nepakito (`--runs 1` pakanka, elgsena ta pati)
- [ ] ARCHITECTURE.md atnaujintas

---

### S05 — Architektūros siena: `decide/` nemato teksto (įspėjimų režimas)

**Būsena:** planuojama · **Šaka:** `chore/understanding-boundary-warn` · **ROADMAP:** Stage 2
**Priklauso nuo:** S04 · **Modelis:** Sonnet

#### Tikslas
CI patikra, kuri praneša apie `decide/` importus iš `perceive.detectors` / `locales` žodynų ir
apie teksto atitikimo vietas. Kol kas tik įspėjimas, skaičius neturi didėti.

#### Kodėl
Be mašininės patikros nauji skaitytuvai `decide/` atsiras toliau (taip jau buvo su T14, T16).

#### Apimtis
- Daroma: `import-linter` kontraktas (`decide` ↛ `perceive.detectors`) `continue-on-error`.
- Daroma: S01 skripto skaičius CI žingsnyje; „ratchet“: skaičius negali didėti nuo `develop` reikšmės (failas `docs/review/supratimas_ratchet.txt`).
- Daroma: `.pre-commit-config.yaml` įrašas.
- Nedaroma: esamų vietų taisymas.

#### Atlikta, kai
- [ ] CI rodo skaičių ir krenta, jei jis padidėjo
- [ ] import-linter įspėjimas matomas CI
- [ ] `CLAUDE.md` „Commands“ papildytas

---

### S06 — Dispatcher ir handlerių pilnumo validacija

**Būsena:** planuojama · **Šaka:** `feat/understanding-dispatcher` · **ROADMAP:** Stage 2
**Priklauso nuo:** S04 · **Modelis:** Opus

#### Tikslas
Mechanizmas `Question(id, expectation, handlers)` ir `dispatch(question, reading, state, rt) → TurnPlan | None`.
Startup validacija (`contract/loader.py` kelyje): kiekvienas registruotas klausimas turi handlerį
kiekvienai `AnswerKind`, kitaip servisas nepasileidžia. Testų generatorius: kiekvienam klausimui ×
kiekvienai `AnswerKind` × sekantis ėjimas sukuria parametrizuotą testo skeletą.

#### Kodėl
Tai paverčia `CLAUDE.md` taisyklę „A new engine question lists its answers“ kodu ir uždaro dažniausią `lessons.md` klaidų klasę.

#### Apimtis
- Daroma: `agent/understanding/questions.py` (registras), `decide/dispatch.py` (variklio pusė, be teksto).
- Daroma: vienas trivialus klausimas (pvz., `dialog.end_confirm_answer`) perkeliamas kaip pavyzdys už vėliavos.
- Daroma: `tests/understanding/test_question_matrix.py` generatorius.
- Nedaroma: masinė migracija.

#### Atlikta, kai
- [ ] trūkstamas handleris → aiški startup klaida (testas)
- [ ] pavyzdinis klausimas veikia `legacy`, `shadow`, `layer` režimais, rezultatai sutampa
- [ ] matricos testai pavyzdiniam klausimui žali
- [ ] testai žali, ruff švarus

---

### S07 — Pilotas: bilieto kontaktų dialogas per sluoksnį

**Būsena:** planuojama · **Šaka:** `feat/understanding-ticket-contacts` · **ROADMAP:** Stage 2 (E6)
**Priklauso nuo:** S02, S06 · **Modelis:** Opus (handleriai), Sonnet (testai)

#### Tikslas
Telefono, valandų ir numerio perskaitymo po registracijos klausimai (`decide/rules/ticket.py`,
`decide/rules/closing.py` read-back) skaitomi per sluoksnį ir vykdomi per dispatcher'į.
`ticket.py` ir read-back kelias neskaito teksto.

#### Kodėl
Mažas, uždaras, gerai ištestuotas (`tests/ticket/` 13 failų) ir daug kartų degęs (T01, T04, T11).
ROADMAP E6 punktai (1), (2), (4) yra būtent atsakymų rūšių klaidos: „Taip, routeris jau dega“ per
read-back, klausimas po „pasakykite numerį dar kartą“, numeris pasakytas kaip klausimas. Pilotas juos uždaro natūraliai.

#### Apimtis
- Daroma: `Question` aprašai: `ticket_phone`, `ticket_hours`, `phone_readback`, `post_registration_phone`.
- Daroma: `Reading` iš `understand_ticket` + grounding (skaitmenys tekste, valandos iš skambintojo žodžių) per sluoksnio validatorių.
- Daroma: `shadow` bent 10 eval paleidimų ir visi gyvi skambučiai su bilietu, nesutapimų peržiūra, tada `layer`.
- Daroma: E6 (3): eval `ticket_phone` tikrina bilieto eilutę DB.
- Nedaroma: identifikacija, Case.

#### Atlikta, kai
- [ ] `scripts/understanding_inventory.py` rodo 0 vietų `ticket.py` ir closing read-back kelyje
- [ ] visos `tests/ticket/*` žalios be pakeitimų lūkesčiuose (arba pakeitimai pagrįsti „Sprendimai eigoje“)
- [ ] matricos testai visiems 4 klausimams
- [ ] E6 (1), (2), (4) turi testus ir praeina
- [ ] auksinis rinkinys: bilieto atvejų tikslumas ≥ baseline
- [ ] eval `--runs 3` bilieto scenarijams su `UNDERSTANDING=ticket_*:layer`
- [ ] shadow nesutapimų ataskaita `docs/review/` (kas, kodėl, kuris teisus)
- [ ] ARCHITECTURE.md §6 („Ticket contacts are grounded“) ir §8 atnaujinti

---

### S08 — Lemos normalizacijoje ir žodynai per lemas

**Būsena:** planuojama · **Šaka:** `feat/understanding-lemmas` · **ROADMAP:** Stage 2
**Priklauso nuo:** S02, S04 · **Modelis:** Sonnet (įgyvendinimas), Opus (palyginimo analizė)

#### Tikslas
Sluoksnio normalizacija prideda lemas. `vocabulary.yaml` ir detektorių atitikimas sluoksnyje
vyksta per lemas, o ne per stiebus ar poeilutes.

#### Kodėl
Pašalina „jo“ / „rajonas“, „nesu technikė“, „iš kurio“ tipo klaidų klasę (T11, T16).

#### Apimtis
- Daroma: bake-off spaCy `lt_core_news_sm/md` prieš Stanza `lt` ant S02 frazių ir ASR klaidų (tikslumas, latencija CPU, atmintis).
- Daroma: `vocab` atitikimas per lemas sluoksnyje, palyginimo ataskaita: ką pagauna senas, ką naujas (T16 pamoka: formos su priešdėliais ir linksniais, klausimai su tais pačiais žodžiais).
- Daroma: licencija patikrinama modelio `meta.json` / `LICENSE` (HF nurodo CC BY-SA 4.0, conda MIT; reikia tikslaus atsakymo).
- Svarstoma (atskira užduotis, jei verta): retrieval „savas stemming“ → lemos.
- Nedaroma: LLM skaitytuvo keitimas.

#### Atlikta, kai
- [ ] bake-off ataskaita ir pasirinkimas (`docs/review/`)
- [ ] auksinis rinkinys: nė vienas anksčiau teisingai perskaitytas atvejis nedingo; nauji pagauti išvardyti
- [ ] lemų latencija ≤ 20 ms p90 trumpai frazei CPU
- [ ] testai žali, ruff švarus

---

### S09 — Vietinio LLM skaitytuvo stendas

**Būsena:** planuojama · **Šaka:** `feat/reader-bench` · **ROADMAP:** Production track (P3), MODELIAI „Stendas B“
**Priklauso nuo:** S02 · **Modelis:** Opus (analizė)

#### Tikslas
Išmatuoti skaitymo tikslumą ir latenciją ant S02 rinkinio kandidatams: Gemma 4 26B-A4B (dabartinis),
EuroLLM-9B-Instruct, mažas Gemma 4 variantas, (atskaitai) gpt-4o-mini. Su apribota išvestimi ir be jos.

#### Kodėl
Sprendimas dėl vietinio modelio turi remtis mūsų užduotimi ir kalba, ne bendrais benchmarkais
(`docs/archive/MODELIAI.md` §6 jau siūlo tą patį).

#### Apimtis
- Daroma: `scripts/reader_bench.py`: tas pats promptas, tas pats rinkinys, ataskaita pagal `AnswerKind`, p50/p90.
- Daroma: paleidimas per hosted OpenAI-suderinamą endpoint'ą (be GPU) arba vLLM, jei GPU yra; abiem atvejais `guided_json` / `response_format` su schema.
- Nedaroma: produkcinio kelio keitimas.

#### Atlikta, kai
- [ ] lentelė: modelis × (tikslumas pagal `AnswerKind`, JSON validumas, p50/p90)
- [ ] rekomendacija ir kaina (GPU dydis pagal MODELIAI §10)
- [ ] licencijos patvirtintos iš modelio `LICENSE` failo (Gemma 4: Apache 2.0 nuo 2026-04; EuroLLM: Apache 2.0)

---

### S10 — LLM skaitytuvas su apribota išvestimi

**Būsena:** planuojama · **Šaka:** `feat/understanding-guided-reader` · **ROADMAP:** Stage 2 / P3
**Priklauso nuo:** S04, S09 · **Modelis:** Opus

#### Tikslas
Sluoksnio ③ žingsnis: JSON schema generuojama iš `Expectation` (`kind` enum, `value` iš `choices`
arba tipo), kviečiama per `services/llm/client.py` su `response_format` / vLLM `guided_json`.
Validatorius ④: citata yra tekste, citata palaiko reikšmę (tipui specifinis: skaitmenys, lemos,
choices), LLM-only negrįžtami → patikslinti.

#### Kodėl
Vienas skaitytuvas visiems klausimams vietoj `understand`, `understand_ticket`, `understand_identity`,
`problem_classifier` atskirų promptų. Validus JSON visada, be pakartojimų. Modelį galima keisti per konfigūraciją.

#### Apimtis
- Daroma: vienas promptas `prompts/sensors/reader.md` su `Expectation` blokais (promptų keitimas per `PROMPTAI.md`).
- Daroma: provider palaikymas `local/…` su `guided_json`; fallback: JSON mode + validacija.
- Daroma: §8 „Known holes“ uždarymas per bendrą validatorių (citata palaiko reikšmę).
- Nedaroma: `speak` promptas.

#### Atlikta, kai
- [ ] auksinis rinkinys ≥ baseline visoms `AnswerKind`
- [ ] JSON validumas 100 % su guided, ≥ 99 % be jo
- [ ] skaitymo p50 ≤ 300 ms ant pasirinkto vietinio modelio (arba užrašyta, kodėl ne)
- [ ] ARCHITECTURE.md §8 lentelė atnaujinta (vienas reader vaidmuo)

---

### S11 — Identifikacija per sluoksnį

**Būsena:** planuojama · **Šaka:** `feat/understanding-identify` · **ROADMAP:** Stage 2 (E5)
**Priklauso nuo:** **senasis identifikacijos kelias ištrintas**, S07, S08 · **Modelis:** Opus

#### Tikslas
`identify_phase` klausimai (`offer`, `note_confirm`, `address_confirm`, `choose_*`, `ask_code`,
`address_again` ir kiti iš ARCHITECTURE §4.2) yra `Question` su handleriais. `read_answer()` ir
`_llm_reading()` iš `decide/rules/identify_phase.py` dingsta, skaitymas vyksta sluoksnyje (`ident_reader` tampa S10 skaitytuvu).

#### Kodėl
Didžiausia ir dabar aktyviausiai keičiama skaitymo vieta. Daroma tik kai lieka viena versija, kad nereikėtų perkelti dukart.

#### Apimtis
- Daroma: adreso dalys (`city`, `street`, `house`, `apartment`) kaip `value_type`; kodas (`AB-…`) kaip `value_type=account_code`.
- Daroma: `big_city_stems`, `ident_same_address`, `address_refused` → sluoksnio žodynai per lemas.
- Daroma: §8 „Known holes“ identifikacijos punktai uždaromi per validatorių (LLM `no` prie `note_confirm` → tik patikslinimas).
- Daroma: shadow ant visų identifikacijos eval scenarijų ir gyvų skambučių, tada `layer`.
- Nedaroma: registro paieška (`resolve_address`), ji lieka įrankiu.

#### Atlikta, kai
- [ ] `identify_phase.py` teksto vietų = 0 (S01 skriptas)
- [ ] matricos testai visiems identify klausimams
- [ ] eval `I*`, `S*` `--runs 3` ne blogiau nei prieš
- [ ] gyvi balso scenarijai iš PR #179 praeina telefono linijoje
- [ ] ARCHITECTURE §4.2 ir §8 atnaujinti

---

### S12 — Head guards, closing ir dialog klausimai per sluoksnį

**Būsena:** planuojama · **Šaka:** `feat/understanding-head-closing` · **ROADMAP:** Stage 2
**Priklauso nuo:** S07 · **Modelis:** Sonnet (pagal S07 šabloną), Opus review

#### Tikslas
`decide/rules/head.py`, `closing.py`, `dialog.py`, `requests.py` atsakymų skaitymas (end confirm,
farewell mid-process, name confirm, caller intro, reopen) per sluoksnį ir dispatcher'į.

#### Kodėl
Šie klausimai kertasi su visais kitais (atsisveikinimas ar atsisakymas bet kurioje vietoje), todėl
jų vienoda semantika (`FAREWELL`, `REFUSAL`) labiausiai sumažina netikėtas sąveikas.

#### Atlikta, kai
- [ ] teksto vietų skaičius šiuose failuose = 0
- [ ] matricos testai
- [ ] eval pilnas `--runs 3` (su savininko leidimu, CLAUDE.md)

---

### S13 — Prieštaravimų atsakymai (`reply.py`) per sluoksnį

**Būsena:** planuojama · **Šaka:** `feat/understanding-reply` · **ROADMAP:** Stage 2
**Priklauso nuo:** S07 · **Modelis:** Opus

#### Tikslas
`conflict` ir `flip` atsakymų skaitymas (ARCHITECTURE §5.3) per `Question` su handleriais; `reply.py` neskaito teksto.

#### Kodėl
`reply.py` turi ~54 teksto vietas; T07 ir T13 rodo, kad čia sąveikos su kitais klausimais yra subtiliausios.

#### Atlikta, kai
- [ ] `reply.py` teksto vietų = 0
- [ ] T07, T13 testai žali be lūkesčių keitimo
- [ ] matricos testai `conflict`, `flip`

---

### S14 — Case žingsnių atsakymai per sluoksnį (kartu su D-27)

**Būsena:** planuojama · **Šaka:** `feat/understanding-case-steps-<n>` (keli PR) · **ROADMAP:** Stage 2 (D-27)
**Priklauso nuo:** S12 · **Modelis:** Opus (kiekvieno etapo planas), Sonnet (mechaninis perkėlimas)

#### Tikslas
Modulio žingsnių atsakymai (`awaiting` faktas, `homework`, `reach_later_words`, `away_callback_words`,
„nepadėjo“) skaitomi sluoksnyje. `case_rule.py` gauna `Reading` ir neturi teksto vietų. Daroma
etapais, suderinus su D-27 (variantas V2).

#### Kodėl
Didžiausias failas (3 767 eil., ~71 teksto vieta); geriausia daryti paskutinį, kai metodas patikrintas.

#### Apimtis
- Daroma: modulių YAML `answers:` aprašai, kur žingsnis turi uždarą atsakymų rinkinį (`Expectation.choices` iš YAML, „Code = mechanics, files = behaviour“).
- Daroma: etapai po ~3 modulius, kiekvienas su shadow.
- Nedaroma: Case sprendimų logikos keitimas.

#### Atlikta, kai
- [ ] `case_rule.py` teksto vietų = 0
- [ ] diagnosis eval scenarijai `--runs 3` ne blogiau
- [ ] ARCHITECTURE §5.4 ir §14 atnaujinti

---

### S15 — Siena klaidos režimu ir sutvarkymas

**Būsena:** planuojama · **Šaka:** `chore/understanding-boundary-enforce` · **ROADMAP:** Stage 2
**Priklauso nuo:** S11, S13, S14 · **Modelis:** Sonnet

#### Tikslas
import-linter ir S01 skaičius CI tampa klaida. `legacy` skaitytuvai ištrinami. `UNDERSTANDING` vėliava
lieka tik `shadow|layer` testavimui arba ištrinama.

#### Atlikta, kai
- [ ] CI krenta, jei `decide/` skaito tekstą
- [ ] mirę skaitytuvai ištrinti (`perceive/detectors.py` dalys, `understand_ticket`, `understand_identity`, jei nebenaudojami)
- [ ] ARCHITECTURE §6, §8, §14 be „legacy“ eilučių; STATUS atnaujintas

---

### S16 — Licencijų auditas on-prem diegimui

**Būsena:** planuojama · **Šaka:** `docs/license-audit` · **ROADMAP:** Production track
**Priklauso nuo:** — (lygiagreti) · **Modelis:** Opus

#### Tikslas
`docs/LICENCIJOS.md`: kiekviena priklausomybė ir modelis, licencija iš tikro `LICENSE` failo,
ar leidžia komercinį on-prem diegimą, įsipareigojimai (attribution, share-alike, copyleft).

#### Kodėl
Diegimas kliento serveryje teisiškai yra **platinimas**. `scripts/get_piper_voices.py` nurodo, kad
fonemizatorius ir piper1-gpl yra **GPL-3.0**, o Ingutė yra **OpenRAIL-D 1.0** (su naudojimo apribojimais).
Tai reikia išspręsti prieš pirmą sutartį.

#### Apimtis
- Daroma: Python priklausomybės (`uv` licencijų išrašas), modeliai (LLM, ASR, TTS, embeddings, lemos), Docker image'ai.
- Daroma: GPL komponento izoliacijos variantai (atskiras TTS servisas su API riba; alternatyva rhasspy/piper MIT + savas fonemizatorius) ir klausimai teisininkui.
- Daroma: `langchain` / `langsmith` priklausomybės `chatbot_core/pyproject.toml` patikra (STATUS sako „not used“), nenaudojamos išimamos atskiru PR.
- Nedaroma: teisinė išvada (tik paruošta medžiaga).

#### Atlikta, kai
- [ ] lentelė su visomis runtime priklausomybėmis ir modeliais
- [ ] rizikų sąrašas (GPL, OpenRAIL, CC BY-SA) su siūlomais sprendimais
- [ ] klausimai teisininkui

---

## 6. Rizikos ir atsitraukimas

| Rizika | Tikimybė | Poveikis | Sumažinimas | Atsitraukimas |
|---|---|---|---|---|
| Naujas skaitymas blogesnis už seną kai kuriems atvejams | vidutinė | skambučiai klysta | shadow + auksinis rinkinys + „nė vienas atvejis nedingo“ | `UNDERSTANDING=legacy` (A dalis: visam sluoksniui) |
| LLM skaitymas lėtina ėjimą | vidutinė | latencija | taisyklių skaitytuvai lieka pirmi; vienas kvietimas vietoj kelių; vėliau mažas vietinis modelis | skaitytuvą išjungti klausimui, palikti taisykles + perklausimą |
| Migracija užtrunka, dvi sistemos ilgai gyvena kartu | aukšta | dviguba priežiūra | ratchet CI (N4), migracija blokais (T20, N2, N3) | — |
| Dispatcher'is per griežtas (handleriai „dėl formos“) | vidutinė | dirbtinis kodas | bendri handleriai (`answer_then_repeat`, `repeat_other_words`) kaip numatyti, aiškiai pažymėti | — |
| Auksinis rinkinys per mažas ar šališkas | vidutinė | klaidinantis matas | istorinės klaidos, ASR iškraipymai, balso testų ėjimai; plečiamas su migracija | — |
| Lemų modelis nepažįsta ASR iškraipytų žodžių | aukšta | atitikimas nepagauna | lemos + stiebų fallback žodynuose, LLM antroje vietoje | — |
| T20 per didelė, daug testų lūžta vienu metu | vidutinė | ilga užduotis | vėliava `legacy\|layer`; jei reikia, du PR (bilietas, tada identifikacija) | `UNDERSTANDING=legacy` |
| GPL TTS komponentas on-prem | žinoma | teisinė | S16, TTS kaip atskiras servisas | edge-tts tik demo; kitas TTS |

---

## 7. Priėmimo vartai ir matavimai

| Matas | Kaip matuojama | Tikslas |
|---|---|---|
| Teksto atitikimo vietos `decide/` | `scripts/understanding_inventory.py` | mažėja kiekviena užduotimi, 0 po N4 |
| Skaitymo tikslumas pagal `AnswerKind` | `eval/perception/run.py --only reviewed` | ≥ legacy kiekvienai rūšiai; dingę atvejai išvardyti |
| LLM kvietimų skaičius per ėjimą | trace | mažėja (vienas skaitytuvas) |
| Skaitymo latencija | trace, `scripts/latency_report.py` | ne blogiau nei legacy; vietinis modelis p50 ≤ 300 ms (produkcija) |
| Pokalbių eval | `run_eval.py --runs 3` | ne blogiau nei `develop` baseline |
| `lessons.md` klaidų klasė | naujos pamokos apie „praleistą atsakymo rūšį“ | 0 perkeltiems klausimams |

---

## 8. Ko nedarome

- Nekeičiame principo „variklis sprendžia“: LLM `Reading` niekada netampa veiksmu be variklio handlerio.
- Nekeičiame Case diagnozės logikos, kortelių ar fazių modelio (D-23…D-28).
- Neperrašome `speak` sluoksnio (atskiras darbas: `context_card.py` rašymas į būseną, ARCHITECTURE §14).
- Nekeičiame LangGraph grafo struktūros (4 mazgai lieka).
- Nedarome gyvo perjungimo žmogui (D-13).

---

## 9. Atviri klausimai savininkui

> Atsakymai ir rekomendacijos – A.5.

1. **D-29:** ar sutinki su taisykle „`decide/` neskaito teksto“ kaip galutiniu tikslu (S15), ar paliekame išimtis (kokias)?
2. **Shadow vėliava:** vienas `UNDERSTANDING` kintamasis su `question_id` sąrašu, ar po vėliavą kiekvienai sričiai (`UNDERSTANDING_TICKET`, …)?
3. **Auksinis rinkinys:** ar galima naudoti realių bandomųjų skambučių frazes (anonimizuotas), ar tik demo ir eval?
4. **S09:** ar yra GPU stendui, ar bake-off daromas per hosted endpoint'ą (OpenRouter, Scaleway, HF)?
5. **S14:** ar Case žingsnių migraciją jungiame su D-27 etapais, ar darome atskirai po D-27?
6. **Eiliškumas su ROADMAP:** kur tai įsiterpia tarp E2b, E3 (keli problemos), E4 (TV) ir latencijos L-svertų?

---

## 10. Kaip dirbti su Claude šiame plane

| Darbas | Modelis | Įrankis / režimas |
|---|---|---|
| Dizainas (T20: kontraktai, skaitytuvas, dispatcher) | Opus | Plan mode; `engineering:architecture` skill ADR'ui (D-29) |
| Mechaninė migracija pagal šabloną (N2, N3 dalys) | Sonnet | `/plan-task` užduotis su aiškiu „Atlikta, kai“ |
| Auksinio rinkinio kandidatų rinkimas | Haiku / Sonnet | skriptas + žmogaus peržiūra |
| Review kiekvienam PR | Opus | `/code-review high`, `security-review` skaitytuvui (LLM įvestis) |
| Po kiekvienos užduoties | — | `/retro` → `lessons.md` |

**Pamokos iš `lessons.md`, kurias verta įdėti į kiekvienos užduoties sesiją:**
- Atsakymų rūšys su sekančiu ėjimu, atsakymas į kitą klausimą, vardas vietoj reikšmės (T01, T04, T09).
- Keičiant rūšį, Grep visas vietas, kurios ją skaito (T11).
- Žodyno pakeitimai lyginami senas prieš naują ant formų su priešdėliais ir linksniais (T16).
- Pilnas test suite prieš `peržiūra`, env vėliavų nutekėjimas (T15).
- Teiginį „variklis daro X“ tikrinti visu keliu iki `stage.plan` (T10).
- ARCHITECTURE atnaujinti tame pačiame PR (T10).

---

# Priedas. T20 užduoties tekstas (suderintas 2026-12-07)

> Užduoties sesija pirmu commit'u nukopijuoja jį į `docs/tasks/T20-supratimo-sluoksnis.md`.

**Būsena:** planuojama · **Šaka:** `feat/understanding-layer` · **ROADMAP:** Stage 2 (E5, E6)
**Priklauso nuo:** T19 (senas identifikacijos kelias ištrintas) sujungta į `develop`
**Plano šaltinis:** `docs/review/PLANAS_supratimo_sluoksnis.md` (A dalis; B: S03, S04, S06, S07, S10, S11)

## Tikslas
Kalbos supratimas iškeliamas iš variklio į `agent/understanding/`. Variklis gauna tipizuotą
`Reading` (rūšis, reikšmė, citata, šaltinis, pasitikėjimas) ir pagal jį sprendžia per handlerius.
Perkeliama iš karto: **bilieto kontaktai** ir **identifikacijos fazės klausimai**.

## Kodėl
- `decide/` skaito žalią tekstą šimtuose vietų (`.lower()`, `vocab()`, `re.search`); iš to kyla
  dažniausia `lessons.md` klaidų klasė (praleista atsakymo rūšis, žodžių atitikimas: T01, T04,
  T07, T09, T11, T12, T16). Agentas per daug priklauso nuo kode surašytų frazių.
- Tekstą skaito keli atskiri LLM kvietimai (`understand`, `understand_ticket`,
  `understand_identity`, `classify_problem_llm`, `identify_phase._llm_reading`). Vienas skaitytuvas
  per ėjimą = mažiau kvietimų, mažesnė latencija, natūralesnis supratimas.
- Taisyklė „A new engine question lists its answers“ tampa kodu, ne rankiniu darbu.

## Apimtis
**Daroma:**
1. **D-29** `DECISIONS.md`: supratimo sluoksnis; `decide/` tikslas – neskaityti teksto
   (išimtis: citatą perkelti į notes be atitikimo); santykis su D-23 (LLM grąžina signalą su
   citata, variklis tikrina). `CLAUDE.md` design rules: viena eilutė.
2. **Kontraktai** `agent/understanding/contracts.py`: `AnswerKind` (yes, no, value, question,
   refusal, farewell, other_answer, unclear), `Expectation` (question_id, expects, value_type,
   choices, anchor), `Reading` (kind, value, quote, source rule|llm, confidence, side_facts).
3. **Skaitytuvas** `understand(expectation, text) → Reading`:
   ① normalizacija (`lt_text`, skaičiai); ② greitos taisyklės uždariems trumpiems atsakymams;
   ③ **vienas LLM kvietimas** su JSON schema iš `Expectation` (`services/llm/client.py`,
   `response_format` json_schema, jei Scaleway palaiko; kitaip json_object + validacija);
   ④ validatorius: citata yra tekste ir palaiko reikšmę (skaitmenys, choices); `source=llm`
   NO/REFUSAL/FAREWELL prie negrįžtamo veiksmo → tik patikslinimo klausimas.
   Naujas promptas `prompts/sensors/reader.md` – per `docs/review/PROMPTAI.md`, su Andriaus sutikimu.
4. **Dispatcher** `Question(id, expectation, handlers)` + `dispatch(...)` variklio pusėje be teksto.
   Startup patikra: trūksta handlerio bet kuriai `AnswerKind` → servisas nepasileidžia.
5. **Perkėlimas:**
   - bilieto kontaktai: `ticket_phone`, `ticket_hours`, `phone_readback`, `post_registration_phone`
     (`decide/rules/ticket.py`, `closing.py` read-back); uždaro ROADMAP E6 (1), (2), (4);
     E6 (3): eval `ticket_phone` tikrina bilieto eilutę DB;
   - identifikacija: visi `identify_phase` klausimai (offer, note_confirm, address_confirm,
     ask_* adreso dalys, ask_code, code_go, address_again…); `read_answer()` ir `_llm_reading()`
     dingsta; adreso dalys ir `account_code` – `value_type`. T18 radiniai 5 ir 7 bei U2 (R3: adresas
     pirmame sakinyje → vienas patvirtinimas; R4: savitaisa, o po „ne“ klausti, kuri dalis
     neteisinga) sprendžiami čia per handlerius.
6. **Vėliava** `UNDERSTANDING=legacy|layer` (env > config puslapis > legacy, kaip `PHASE_OWNED`;
   T15 pamokos), įrašoma į `versions.flags` ir eval istoriją; eval `--understanding legacy|layer`.
7. **Matas:** `scripts/understanding_inventory.py` skaičiuoja teksto vietas `decide/` pagal failą
   (prieš / po). Auksinis rinkinys `eval/perception/`: ~100 peržiūrėtų atvejų iš logų ir eval
   (bilietas, identifikacija, ≥8 kiekvienai `AnswerKind`, istorinės klaidos: „jo“/„rajonas“,
   ID-6/ID-7 ASR frazės). Ataskaita pagal `AnswerKind`, legacy prieš layer.
8. **Trace:** `understanding_reading` kiekvienam ėjimui, matomas dashboard'e.
9. **Docs** tame pačiame PR: ARCHITECTURE §4.2, §6, §8, §12 (latencija), §14; STATUS.

**Nedaroma:** head / closing (išskyrus read-back) / dialog / reply / Case žingsniai (N2, N3);
lemos ir CI siena (N4); vietinis modelis (produkcija); `speak` keitimas; grafo struktūra;
registro paieška (`resolve_address` lieka įrankiu).

## Atlikta, kai
- [ ] D-29 įrašytas, suderintas su Andriumi
- [ ] startup patikra: trūkstamas handleris → klaida (testas)
- [ ] `ticket.py` read-back kelyje ir `identify_phase.py` teksto vietų = 0 (skriptas)
- [ ] testai per `stage.plan` kiekvienai `AnswerKind` + sekantis ėjimas kiekvienam perkeltam klausimui
- [ ] E6 (1), (2), (4) testai praeina; E6 (3) eval tikrina DB
- [ ] pilnas test suite žalias; pakeisti lūkesčiai pagrįsti „Sprendimai eigoje“
- [ ] auksinis rinkinys: layer ≥ legacy kiekvienai `AnswerKind`, dingę atvejai išvardyti
- [ ] LLM kvietimų skaičius ir skaitymo latencija per ėjimą: prieš / po (trace)
- [ ] eval su `--understanding layer` `--runs 3` (Andrius paleidžia iš pagrindinio checkout'o) ne blogiau nei legacy
- [ ] ruff švarus; ARCHITECTURE ir STATUS atnaujinti

## Pastabos sesijai
- Didelė užduotis. Jei planuojant matosi per didelė – siūlyk skaidyti į du PR
  (a: kontraktai + skaitytuvas + dispatcher + bilietas; b: identifikacija) ir lauk sprendimo.
- Pamokos: keičiant rūšį Grep visas vietas, kurios ją skaito (T11); žodyno pakeitimai senas prieš
  naują ant priešdėlių ir linksnių (T16); pilnas suite ir env vėliavų nutekėjimas (T15);
  teiginį tikrinti iki `stage.plan` (T10).
