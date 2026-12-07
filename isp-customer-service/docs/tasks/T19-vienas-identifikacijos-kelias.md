# T19 — Vienas identifikacijos kelias (U3+U4)

**Būsena:** vykdoma · **Šaka:** `refactor/identify-one-path` · **ROADMAP:** Stage 2 (E5a: U3, U4)
**Priklauso nuo:** T18 (sujungta #180) · lygiagrečiai su T20

## Tikslas
Identifikaciją visada veda fazė (D-23, `identify_phase.plan`). Senasis kelias (kopėčios `head.unidentified_address`, `caller_intro` ir kt.), vėliava `PHASE_OWNED` ir jos dalys eval'e ištrinami. Lieka vienas kelias.

## Kodėl
- Du keliai = dviguba priežiūra; balso skambučiai su T18 rodo, kad fazė veikia geriau.
- T21 (identifikacija per supratimo sluoksnį) turi perkelti vieną kelią, ne du.
- M3 eval (2026-12-07): identify 159/162, off 153/156; visi I* 3/3 abiem keliais.

## Apimtis
**Daroma:**
1. **U3 – likusios senojo kelio vietos į fazę** (ARCHITECTURE §4.2 „where the old path still runs“):
   a) prieš fazės perėmimą (nėra problemos ir adreso dalies) – fazė perima nuo pirmo ėjimo arba aiškiai užrašoma, kas tą ėjimą veda;
   b) problemos vartai (`_problem_gate_reply`);
   c) ėjimo likutis, kai identifikacija atidaroma iš naujo po adreso keitimo (`reopen_confirm_answer`, `address_correction`).
   Kiekvienai vietai: kokie atsakymai ten ateina (CLAUDE.md answer kinds) ir testas per `stage.plan` + sekantis ėjimas.
2. **Įjungti fazę visada**, paleisti visą test suite, sutvarkyti testus, kurie tikrino senąjį kelią (perrašyti į fazės lūkesčius arba ištrinti, jei tikrino tik seną mechaniką – sąrašas „Sprendimai eigoje“).
3. **U4 – ištrinti:** policy eilutes, kurios tarnauja tik senajam keliui (8, 9 ir kitas, jei patvirtinta visu keliu iki `stage.plan`); nebenaudojamas `identification.py` / `head.py` pakopas; `PHASE_OWNED` (env, config puslapis, `versions.flags.phase_owned`, eval `--phase-owned`, `phase_owned` eval scenarijuose); mirusius promptus / žodynus, jei tik senojo kelio. Vardo kopėčios (`caller_name`, `name_confirm`, `holder_clarify`, `result_to_procedure`) lieka – jos veikia po commit abiem keliais.
4. **Docs:** ARCHITECTURE §4.2 (vienas kelias), D-23 „Status“, STATUS, ROADMAP E5a (U3, U4 atlikta; atidėti radiniai lieka), `docs/testing/` vietos su `--phase-owned`.

**Nedaroma:** naujas elgesys ar atidėti balso radiniai (R5, „nes“ kaip neiginys, LLM „ne“, pabaigos sakinys, T18 radiniai 5 ir 7 – jie T21 / vėliau); supratimo sluoksnis (T20, T21); vardo kopėčių keitimas.

## Atlikta, kai
- [ ] `grep -ri phase_owned` kode, testuose ir eval – 0 (docs istorijoje gali likti)
- [ ] senųjų kopėčių eilučių policy nėra; ištrintos funkcijos neturi kvietėjų
- [ ] U3 vietos turi testus per `stage.plan` kiekvienai atsakymo rūšiai + sekantis ėjimas
- [ ] pilnas test suite žalias; ištrinti / perrašyti testai išvardyti „Sprendimai eigoje“
- [ ] ruff švarus
- [ ] eval `I*` ir `S*` `--runs 3` šakos kodu ne blogiau nei M3 identify (#45); kaip paleisti šakos kodą – susitarti su Andriumi (worktree neturi `.env`)
- [ ] ARCHITECTURE, DECISIONS (D-23 Status), STATUS, ROADMAP atnaujinti

## Pastabos sesijai
- Lygiagrečiai dirba T20 (`feat/understanding-layer-core`): ji liečia `ticket.py`, `closing.py` read-back, `perceive/`, `services/llm/`, `versions.flags` (prideda `UNDERSTANDING`). Neliesk bilieto failų; galimi smulkūs konfliktai `policy.py`, `versions.flags` ir docs – kuri šaka sujungiama antra, ta juos ir sprendžia.
- Prieš trinant funkciją: Grep visus kvietėjus ir testus (T11); teiginį „senas kelias daro X“ tikrinti iki `stage.plan` (T10); pilnas suite ir env vėliavų nutekėjimas (T15).

## Sprendimai eigoje
- **Planas patvirtintas** (Andrius, 2026-12-07). Sekimas iki `stage.plan`:
  - **Eilutė 8 `caller_intro` lieka**: ji veikia tik po commit (`customer_id` nustatytas), tai vardo kopėčios, ne senasis kelias. Lieka ir 7.5 (vardo patvirtinimas) bei 10 (adreso keitimo pradžia).
  - **Eilutė 9 `unidentified_address` trinama**: su vėliava ji iki fazės tik pažymi `head_owner`, būsenos nekeičia.
  - **U3a:** ėjimus iki fazės perėmimo (nėra problemos ir adreso dalies) veda problemos vartai (intake, D-26). Senasis kelias tada klausia tik problemos, ne adreso. Kodas nesikeičia, užrašoma ARCHITECTURE §4.2.
  - **U3b:** kai vartai patvirtina problemą, tą patį ėjimą planuoja `identify_phase.plan`, ne senieji `_account_code_rung` / `_address_move`.
  - **U3c:** eilutė 5 atidaro identifikaciją iš naujo be `ask_heard_address`; pirmą fazės žingsnį fazė planuoja tame pačiame ėjime (vienas adreso patvirtinimas, ne du).
  - `runtime_config` `env_wins` mechanizmas lieka (jį naudos T20 `UNDERSTANDING`); trinamas tik `PHASE_OWNED` laukas. `versions.flags()` lieka ir grąžina `{}`.
  - `eval/history.py` kelio (`path`) stulpelis ir `--path` trinami; senos `history.jsonl` eilutės skaitomos kaip anksčiau.
  - Šaka pervadinta į `refactor/identify-one-path` (bazė `origin/develop` `d2187cb`).
- **Fazė visada – dvi fazės spragos (Andrius: variantas B, xfail ir vėliau).** Įjungus fazę visada krito
  23 testai. Du iš jų – tikros fazės spragos, kurias senasis kelias tvarkė (gyvas skambutis 2026-10-28):
  1. „Dainų gatvė 5 5“ fazė skaito kaip namą 55 (jo nėra) → `house_again` → `address_again`; senasis
     kelias, neradęs 55, bandė „namas 5, butas 5“.
  2. Plikas „5“ po `apartment_again` („Buto 55 šiame name neradau…“) nepriimamas kaip butas – fazė vėl
     klausia apie 55; priimamas tik „butas 5“.
  Abu `test_phase.py` srautai pažymėti `xfail(strict=True)` su priežastimi; darbas – ROADMAP E5a.
- **„Ką?“ į adreso patvirtinimą** kelis kartus: senasis kelias po 2 kartų siūlė kodą, fazė perklausia,
  o skambutį baigia saugiklis `ident_no_progress_max` (D-23 „progress, not counts“). Paliekama fazės
  elgsena, senasis testas ištrintas.
- **„nutraukti sutartį“** (`problem/test_phase.py`, xfail strict) per fazę praeina – xfail nuimtas.

## Rezultatas
—
