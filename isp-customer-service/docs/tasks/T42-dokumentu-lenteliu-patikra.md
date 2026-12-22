# T42 — Dokumentų lentelių patikra ir pasenusios būsenos

**Būsena:** vykdoma · **Šaka:** `claude/doc-table-checks-fd7b36` · **ROADMAP:** tooling / docs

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
(sesija čia užrašo, ką aptarėme ir nusprendėme)

## Rezultatas
(commit'ai, compare URL, kas liko)
