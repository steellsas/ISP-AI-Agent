# T42 — Dokumentų lentelių patikra ir pasenusios būsenos

**Būsena:** retro · **Šaka:** `claude/doc-table-checks-fd7b36` · **ROADMAP:** tooling / docs

## Tikslas
Po PR sujungimų `docs/tasks/README.md` ir `docs/STATUS.md` neturi dubliuotų eilučių; jei atsiranda – pagauna commit'as arba CI.

## Kodėl
Dubliuotos eilutės po merge kartojasi 8-ą kartą (lessons 2026-12-22), dabar ir STATUS.md; kiekvieną kartą tvarkoma ranka per retro. CI jau leidžia `pytest` per PR ir push į `develop`, ir `chatbot_core/tests/contract/test_data_files.py::test_each_task_has_one_row` tikrina README, bet: dublikatas atsiranda tik sujungus du švarius PR; STATUS.md netikrinamas; vietinio hook'o nėra (`.pre-commit-config.yaml` turi tik ruff ir bendrus hook'us).

## Daroma
1. Skriptas `scripts/check_doc_tables.py` (vieta – pasiūlyk plane): kiekvienoje markdown lentelėje pirmo stulpelio raktas unikalus (README – `T<NN>`, STATUS – eilutės pavadinimas). Išvestis: failas, eilutė, pasikartojęs raktas; nenulinis exit kodas.
2. `test_each_task_has_one_row` praplečiamas (arba šalia naujas testas) – ta pati patikra ir STATUS.md, kad ją vykdytų CI.
3. Vietinis `pre-commit` hook'as (`repo: local`), paleidžiantis skriptą, kai commit'e keičiasi `docs/**/*.md`.
4. README: T13, T15, T26, T33 būsena `peržiūra` → tikroji pagal `git log` (sujungtas PR? buvo retro šaka `docs/retro-T<NN>`?). Ką nustatei – į „Sprendimai eigoje“.

## Atmetimo atvejai (testuojami)
- ta pati reikšmė skirtingose lentelėse – ne klaida;
- antraštė ir skirtuko eilutė (`|---|`) praleidžiamos;
- tuščias pirmas stulpelis praleidžiamas;
- lentelė kodo bloke (```) netikrinama;
- hook'as nesuveikia, kai keičiami ne docs failai.

## Nedaroma
- kodo / agento elgsenos pakeitimai (įskaitant „Nesutinku“ klaidą);
- GitHub nustatymai (pvz. „require branch up to date“) – gali tik pasiūlyti Andriui;
- `/plan-task` skill'o (`~/.claude`) pakeitimai.

## Atlikta, kai
- dirbtinai pridėta antra T36 eilutė README arba antra „Understanding“ eilutė STATUS.md numuša testą ir hook'ą (patikrink ir grąžink);
- dabartiniai `develop` failai (po retro merge) praeina;
- visi testai, `ruff check` ir `ruff format --check` žali; `/code-review high` padarytas, radiniai pateikti;
- T13/T15/T26/T33 būsenos atitinka git istoriją;
- eval nereikia (agento kodas nesikeičia).

## Sprendimai eigoje
- **Skriptas `scripts/check_doc_tables.py`** (šalia kitų repo įrankių; testai jį krauna per
  `importlib`, kaip `test_noise_bench.py`). Tik stdlib. Lentelė – iš eilės einančios `|` eilutės;
  antraštė ir skirtuko eilutė praleidžiamos; raktas – pirmas langelis be `**…**`; tuščias
  praleidžiamas; ``` ir `~~~` blokai praleidžiami. Exit: 0 švaru, 1 dublikatas
  (`failas:eilutė: repeated key 'X' (first at line N)`), 2 failo nėra (kad perkeltas failas
  nenutildytų patikros).
- **Tikrinami tik README ir STATUS** (be argumentų): kitose docs lentelėse pirmas stulpelis
  kartojasi teisėtai (`lessons.md` – data).
- **Hook'as `doc-table-keys`** (`repo: local`, `language: python`, `pass_filenames: false`,
  `files: ^isp-customer-service/docs/.*\.md$`): suveikia, kai commit'e keičiasi bet kuris docs
  `.md`, ir tikrina abu failus – merge'as gali sugadinti README, net jei liečiamas STATUS.
- **CI:** `test_each_task_has_one_row` pakeistas į `test_each_table_row_key_appears_once`
  (README ir STATUS) + `test_the_task_list_has_task_rows` (apsauga nuo parserio, kuris nieko
  neranda). Atmetimo atvejai ir hook'o `files` regex – `tests/contract/test_doc_tables.py`.
- **Būsenos pagal `git log origin/develop`:** T13 (PR #170, retro #178), T15 (PR #173, retro #176),
  T33 (PR #206, retro #209) → `retro` (jų failai jau sakė `retro`); T26 – PR #197 sujungtas, retro
  šakos ir `lessons.md` įrašų nėra → `atlikta` (README ir failas).
- Retro šaka `docs/retro-T37-T38-T41` sujungta (#226) prieš 4 punktą; `origin/develop` sumerge'intas
  į šaką be force-push.

## Rezultatas
- Commit'ai: `d22e2fa` užduotis; `d6e3114` skriptas, testai, hook'as; `9880f5a` merge `origin/develop`
  (retro #226); `8464765` T13/T15/T26/T33 būsenos.
- Patikra: antra T36 eilutė README ir antra „Understanding“ eilutė STATUS.md numuša skriptą
  (exit 1, failas:eilutė:raktas), `test_each_table_row_key_appears_once` ir hook'ą; grąžinus – žalia.
  `develop` failai po retro merge praeina (exit 0). Hook'as ne docs failui – „Skipped“; realiame
  docs commit'e – „Passed“. 10 hook'o testų krenta su senu config'u.
- Testai: 4504 passed, 13 skipped, 29 xfailed (prieš merge; krito tik 2 laukiami – `develop`
  dublikatai, po merge žali); `ruff check` ir `ruff format --check` žali. Eval nereikia.
- `/code-review high`: svarbių radinių nėra.
- Liko (pasiūlymas Andriui): GitHub branch protection „Require branches to be up to date before
  merging“ `develop` šakai – tada du švarūs PR nesusijungtų be CI ant bendro rezultato.
- Sujungta: PR #227 (`0f034c5`). Retro: pamoka `lessons.md` 2026-12-22 – būsenų sutapimo patikra siūloma atskira užduotimi.
