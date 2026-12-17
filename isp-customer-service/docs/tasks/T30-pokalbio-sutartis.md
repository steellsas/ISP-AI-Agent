# T30 – Pokalbio sutartis: dokumentas ir D-30

**Būsena:** retro · **Šaka:** `claude/conversation-contract-5c6018` · **ROADMAP:** Stage 2

## Tikslas
Sutartą juodraštį paversti projekto standartu: kaip agentas kalba kiekvienoje fazėje, kaip reaguoja į kiekvieną atsakymo rūšį, ko niekada nedaro, ir kaip atrodo srautai bei bylos medžiai kiekvienoje fazėje.

## Kodėl
T27 parodė, kad dauguma klaidų kartojasi dėl to paties: atsakymą perima ne tas klausimas, kuris jo laukė (#121–#124, #126, #130). Taisyklės dabar išbarstytos po D-23–D-29 ir pokalbius. Tolesnės užduotys (N4a, T31, T32, fazių rėmas, N3) turi remtis vienu dokumentu ir būti peržiūrimos pagal jį.

## Daroma
1. `docs/design/POKALBIO_SUTARTIS.md` (LT) – juodraščio v0.3 turinys: 1–6 skyriai (ėjimas, 2.1–2.5, fazės, kodo atitikmenys, K1–K7 sprendimai, srautai 6.0–6.9 su Mermaid). Antraštėje vietoj „JUODRAŠTIS v0.3“ – „v1.0“; pašalinti juodraščio formuluotes („kai jį patvirtinsi…“). Kiekvieną ribų, priežasčių, kortelių ir modulių nuorodą patikrinti pagal dabartinį `develop` (`knowledge/limits.yaml`, `registracija.yaml`, `intents.yaml`, `v2/cards/`, po T28/T29). Netikslumus taisyti pagal kodą ir juos išvardinti Andriui; tai, ko kode nėra, žymėti **[trūksta]**.
2. `docs/DECISIONS.md` → **D-30** (EN, trumpai): pokalbio sutartis yra standartas; eilutę laužantis pakeitimas yra peržiūros radinys; nuoroda į dokumentą; ką ji sujungia (D-23–D-29).
3. `CLAUDE.md` (`isp-customer-service/CLAUDE.md`): eilutė „Read first“ lentelėje ir viena eilutė „Design rules“ skyriuje su nuoroda į sutartį (EN).
4. `docs/ROADMAP.md`: eilė T30 sutartis → N4a (legacy kelio ir `UNDERSTANDING` jungiklio šalinimas) → T31 „klausimo savininkas“ (#121–#124, #126, #130, B) → T32 „pasakojimas iš Case“ (#131) → lygiagrečiai smulkių pataisų paketas (#125, #127, #129, #132, „koks“) ir balso užduotis (#128, numeris vėliau) → gyvas ratas → fazių rėmas → N3 (TV, #112) → N4b (lemos, CI patikra, kad `decide/` neskaito teksto).
5. Sutartyje skyrius „Radinys → sutarties eilutė“: #111–#132 (iš `docs/demo/DERINIMO_RADINIAI.md`; #121–#132 yra T27 šakoje `claude/live-round-t21-t26-089d43`, kuri gali būti dar nesujungta – skaityk per `git show`) susieti su taisykle, kurią jie laužo, ir užduotimi, kuri juos uždaro.

## Nedaroma
Kodo, promptų, testų ir eval keitimų; T31, T32 ar N4a įgyvendinimo.

## Atlikta, kai
- [x] `docs/design/POKALBIO_SUTARTIS.md` atitinka v0.3, nukrypimai nuo kodo ištaisyti arba pažymėti **[trūksta]**
- [x] D-30 įrašyta; `CLAUDE.md` ir ROADMAP atnaujinti
- [x] radinių susiejimo lentelė
- [x] Andrius peržiūrėjo; būsena `peržiūra` (docs užduotis, eval nereikia)

## Sprendimai eigoje
- Planas patvirtintas (Andrius). Šaka jau buvo lygi `origin/develop` (`3849f78`), `reset` nereikėjo.
- Juodraštis sutikrintas su `develop`; ištaisyta pagal kodą:
  - 3.1 / 6.2: neaiški tik paslauga → po `problem_service_asks_max` (2) tikrinama linija (`internet_down`), ne uždarymas; uždarymas tik po `problem_gate_max_turns` (4) tuščių ėjimų; `neaiskus_gedimas` – paslaugai be kortelės (TV).
  - 3.4: `unresolved_after_fix` yra verdikto vėliava (`verdicts.yaml`), ne registracijos priežastis; `homework` – modulis.
  - 3.5 / 6.8: `wrap_turns_max` galioja tik po žinios; po sprendimo – `closing_max_turns` (2). Tyla – `closing_silence_s` (5 s).
  - 6.4: kai netinka nė viena kortelė, `unclear_fault` registruoja `sprendimas_baigtas` (ne `neaiskus_gedimas`, žr. #121).
  - 6.0: golden 215/232 (T29 eval), ne 205/222.
  - 4: darbų eilė pakeista ROADMAP eile; „T30 balsas“ → balso užduotis be numerio.
  - T28/T29 pažymėti ✓ (3.1–3.5, 6.9).
- Pažymėta **[trūksta]**: mišraus ėjimo ir Case klausimų patikra `dispatch.check()` (2.4); pasakojimas iš Case (2.5, T32); simptomų pastabos intake (3.1); register kelio sutikimo klausimas ir „ne“ kelias (6.7, D-28 „Not built“); klausimas po „Ar dar kuo?“ (6.8, #130); grįžimas į intake dėl antros problemos (6.8).
- Repo `develop` `docs/tasks/README.md` turi dubliuotas T28 ir T29 eilutes (iš sujungimų), todėl `test_each_task_has_one_row` krenta ir be T30. Sprendžia Andrius.

## Rezultatas
- Commit'ai: `6298211` (užduotis, juodraštis), `4e70c63` (v1.0 pagal kodą), `f804a53` (radinių lentelė),
  `191d14f` (D-30, CLAUDE.md, ROADMAP); peržiūros pataisos `94e8001`, `74dade2`, `1de5a48`, `522cbd5`,
  `26ad5c4`, `fec64ca` (README dubliai T28/T29, Andriaus pritarimu).
- `/code-review high`: 6 radiniai, visi ištaisyti. Contract testai 32/32, ruff ir check-json žali. Eval nevykdytas (tik docs).
- Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...claude/conversation-contract-5c6018
- Sujungta: PR #205 (`d284b1d`). Retro: pamoka apie dokumento tikrinimą pagal kodą (`docs/lessons.md`).
- Liko: viskas, kas pažymėta **[trūksta]**, – N4a, T31, T32, fazių rėmas, N3 (ROADMAP E8).
