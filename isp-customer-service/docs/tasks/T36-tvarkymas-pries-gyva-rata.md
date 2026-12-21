# T36 – Tvarkymas prieš gyvą ratą
Būsena: retro · Šaka: claude/pre-round-cleanup-83a555

## Kodėl
Prieš gyvą skambučių ratą (T37) reikia: pigaus smoke eval'o patikrai prieš skambinant, švarių priklausomybių ir realistiškos skolos (dabar demo skola – 2026 m. liepa ir rugpjūtis, o skambinama gruodį).

## Daroma
1. **Smoke rinkinys:** perkelti `0eb9a31` (šaka `origin/feat/test-groups-eval-smoke`) ant `develop`: cherry-pick ir konfliktų sprendimas. Patikrinti, ar visi 10 smoke scenarijų vis dar egzistuoja ir atitinka sritis po T31–T35; pasenusius pakeisti ir užrašyti „Sprendimai eigoje“. `pytest -m analysis` ir `-m solution` žymės – ant naujų diagnozės testų failų taip pat, jei jų atsirado po `0eb9a31`.
2. **LangSmith šalinimas:** `langchain` ir `langsmith` iš `chatbot_core/pyproject.toml`, LangSmith blokas `shared/src/utils/config.py` (laukai, `apply_to_environment`, spausdinimas), dvi env eilutės ir komentaras `chatbot_core/src/agent/eval/run_eval.py`, `uv.lock` atnaujinimas. Pirma patikrinti, kad niekas jų neimportuoja (taip pat tranzityviai per kitą paketą). `.env` neliečiamas ir nespausdinamas.
3. **Skolos datos (variantas B):** demo DB'ės (`database/isp_database.db`, kuria skambinama) sąskaitų mėnesiai skaičiuojami nuo šiandienos: neapmokėti – prieš 2 ir 1 mėn., apmokėtas – prieš 3 mėn. (`paid_date` tame mėnesyje). Testų ir eval DB (`isp_database.test.db`, `isp_database.eval.db`, `eval.sqlite`) lieka su fiksuotomis datomis, kad testai nepriklausytų nuo mėnesio. Išsiaiškinti, kaip DB statoma iš `database/seeds/` ir kur geriausia įdėti santykines datas (seed'o SQL su `date('now', …)` ar statymo skriptas) – variantus su rekomendacija parodyti plane. Patikrinti, kad agento skolos žinia sako teisingus mėnesių pavadinimus (gruodžio skambutyje: spalio ir lapkričio). Aprašyti, kaip demo DB perkuriama (`docs/testing/KAIP_TIKRINTI_IR_TAISYTI.md` arba ten, kur jau aprašyta).

## Nedaroma
Variklio, supratimo ar promptų pakeitimai; gyvo rato sąrašas (T37).

## Atlikta, kai
- [x] pytest ir ruff žali;
- [x] `uv sync` ir `uv run pytest` veikia be `langchain`/`langsmith` (`langchain` pašalintas iš pagrindinio venv; `langsmith` lieka per `langgraph`);
- [x] `run_eval.py --suite smoke` veikia (paleidžia Andrius iš pagrindinio checkout'o);
- [x] perkurtoje demo DB'ėje skolos mėnesiai – spalis ir lapkritis (šiandien gruodis); testų DB nepakeista;
- [x] STATUS.md ir `chatbot_core/src/agent/eval/README.md` atnaujinti.

## Sprendimai eigoje
- **Smoke sąrašas nekeistas.** Visi 10 scenarijų tebėra `scenarios.json`, nė vienas ne `known_bug`, naujų scenarijų po `0eb9a31` neatsirado. Sritys padengtos: identifikacija (I1, I10), sąskaitos žinia (S8), skolos ginčas (R4), mazgo gedimas (D3), pakibęs routeris (D8), negyvas routeris ir tiltas (S4), kliento pusė (S9), meistras vidury sprendimo (D8d), TV tiketas (T1). T32 pasakojimas girdimas D8, S9 ir S4. Cherry-pick'e konfliktas buvo tik eval README; ten `args` sąraše išimtas po T33 nebeegzistuojantis `understanding` (lieka tik senose eilutėse).
- **Naujos žymės:** `test_case_narration.py` → `analysis` + `solution` (pasakoja ir analizės įėjimą, ir žingsnio priežastį); `test_faq_match.py` → `solution` (FAQ meistro pasirinkimo eigoje).
- **LangSmith lieka tranzityviai:** `langgraph` → `langchain-core` → `langsmith`, todėl jo iš `uv.lock` pašalinti negalima, kol naudojamas LangGraph. Išimtos tiesioginės priklausomybės (`langchain` iš lock'o dingo), `config.py` blokas pašalintas. Sekimą išjungiančios `run_eval.py` eilutės pakeistos bendra `utils.config.tracing_off()`. Peržiūros radinio pataisa: ją kviečia ir `load_env`, todėl sekimas išjungtas ir programai bei balso botui. Anksčiau, jei `.env` sekimą įjungdavo, `langchain-core` siųsdavo skambučius į LangSmith. Kriterijus „be `langchain`/`langsmith`“ reiškia „be tiesioginių priklausomybių“. `.env` turinio nežiūrėjau: `LANGCHAIN_*` eilutes, jei yra, Andrius gali išmesti pats.
- **Skolos datos – Python funkcija, ne SQL:** `shared/src/database/demo_dates.py` `shift_invoices_to(conn, today)` perstumia visas sąskaitas taip, kad naujausias seed'o mėnuo (2026-08) taptų praėjusiu mėnesiu. Kviečiama tik tada, kai statoma demo DB: `scripts/seed_data.py` (kai kelias yra `isp_database.db`; eval'as nustato `DATABASE_PATH`) ir `app/admin.reset_db()` (kai `database_path() == DEFAULT_DB`). Seed'o SQL ir testų DB statymas (`conftest`) nekeisti. `date('now')` seed'e atmestas: tą patį failą skaito testų ir eval DB. Atskiras SQL failas atmestas, nes jo neįmanoma ištestuoti su fiksuota data. Pataisos po peržiūros: naujausias mėnuo skaitomas iš lentelės (`MAX(period)`), todėl kartotinis perstūmimas nieko nekeičia. Diena, kurios naujame mėnesyje nėra, tampa paskutine mėnesio diena. Data ateina iš `demo_dates.today()`, kurią testai pakeičia.
- **Smoke rinkinys, kuriame yra neegzistuojantis scenarijus**, dabar baigiasi kodu 2 ir parodo, kurių scenarijų trūksta. Anksčiau jie būdavo tyliai praleidžiami.
## Rezultatas
- **Smoke eval** (`--suite smoke`, šakos kodas pagrindiniame checkout'e, 2026-12-17): 10/10 scenarijų, 60/60 patikrų, netikėtų kritimų 0.
- **pytest:** 4151 praėjo, 13 praleisti, 29 xfail; paleista be `langchain` venv'e. **ruff** žalias.
- **Demo DB:** skolos žinia sako „Skola 49 eurai 98 centai už spalį ir lapkritį. Paskutinis mokėjimas gautas rugsėjo 5 d.“; testų DB lieka 2026-07/08.
- **`/code-review high`:** 5 radiniai (1 jau buvęs: programa siųsdavo sekimą į LangSmith, jei `.env` jį įjungdavo; 4 smulkūs), visi pataisyti atskirais commit'ais.
- **`uv sync`** iš worktree'o nepaleistas: jis būtų nukreipęs pagrindinio venv editable paketus į worktree'ą ir išmetęs balso paketus. Vietoj jo iš pagrindinio venv pašalintas tik `langchain` (`uv pip uninstall`).
- **Pamoka retro:** merge jau trečią kartą sugrąžino dvigubas eilutes į `docs/tasks/README.md`. Sprendžiant konfliktą tame faile, palikti naujesnę būseną.
- **Sujungta:** PR #220 (`8bffaed`). Šis rezultato commit'as buvo push'intas po merge, todėl į `develop` pateko tik per retro šaką.
- **Siūloma tolesnė užduotis:** `pre-commit` hook'as, kuris paleidžia `test_each_task_has_one_row`, kai keičiasi `docs/tasks/README.md` (dvigubos eilutės kartojasi 7-ą kartą; siūlyta jau T11 ir T23 retro).
