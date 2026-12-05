# T17 — Identifikacija tikslinasi: pakartoja adresą ir sąžiningai pasako, ko nerado

**Būsena:** vykdoma · **Šaka:** `feat/identify-retry-and-honest-end` · **ROADMAP:** P1

## Tikslas
Neradus adreso, agentas paprašo viso adreso dar kartą ir palygina su girdėtu; neradus nei adreso, nei kodo – sąžiningai pasako, ko nerado, ir palieka perskambinimo įrašą.

## Kodėl
Andriaus norima identifikacijos eiga (T14 sesijoje, 2026-12-04): klientas diktuoja dalimis → agentas kartoja dalis → miestas ne zonoje iškart pasakomas → neradus dalies pasakoma, ko ieškota ir ko nerasta → prašoma viso adreso dar kartą → tas pats? „Išgirdau tą patį, tokio adreso neradau“ → abonento kodas → nerado → sąžininga pabaiga. A (miestas įvardijamas) ir B (nerasta gatvė įvardijama) padaryti T14 (`a5993a9`). Liko C ir D. Andrius D patvirtino „abu kartu“.

## Apimtis
- Daroma:
  1. C – „Pasakykite, prašau, visą adresą dar kartą“, kai dalių kelias išsemtas; palyginimas su girdėtu: tas pats → „Išgirdau tą patį – tokio adreso neradau“ → abonento kodo žingsnis; kitas adresas → resolver'is iš naujo. Visos atsakymų rūšys pagal CLAUDE.md taisyklę „A new engine question lists its answers“ (taip, ne, nauja reikšmė, klausimas, atsisakymas, atsisveikinimas, ragelis, faktas ne laiku, kodas vietoj adreso, vardas vietoj reikšmės) + kitas ėjimas; testai per `stage.plan`, kiekviena atvira būsena turi įvardytą klausėją ir uždarytoją (T13 pamoka, CLAUDE.md).
  2. D – „abu kartu“: neradus nei adreso, nei kodo – „Nei adreso, nei abonento kodo rasti negaliu. Užrašiau jūsų numerį ir ką išgirdau – kolega perskambins.“ Lieka D-23 variantas A (kontaktinis įrašas `unidentified_reason=callback_requested`, `needs_review`, girdėtas adresas ir problema, D-14); pridedamas aiškus pasakymas, ko nerasta.
  3. „Dar kartą“ – tik vieną kartą; tas pats adresas nėra progresas (D-23 „progress, not counts“); nauji skaičiai – `knowledge/limits.yaml` (T15 lygiagrečiai perkelia identify ribas – suderink, jei T15 sujungta pirmiau).
  4. Frazės – `locales/lt/phrases.yaml`, ne kode.
- Nedaroma: senų laiptų keitimas, intake, LLM prompt'ai (tik pasiūlius ir Andriui pritarus, tada `docs/review/PROMPTAI.md`).

## Atlikta, kai
- [ ] testai visoms C atsakymų rūšims ir D pabaigai + kitas ėjimas
- [ ] testai žali (`uv run pytest`), ruff švarus
- [ ] eval su vėliava: `I*` `--runs 3` ne blogiau; jei reikia – naujas scenarijus „tas pats adresas du kartus“ (eval leidžia Andrius iš pagrindinio checkout'o po sujungimo; worktree `.env` neturi – jo neliesk)
- [ ] STATUS.md ir `docs/ARCHITECTURE.md` §4.2 (identify žingsniai) atnaujinti

## Sprendimai eigoje
- 2026-12-05: D pabaiga – „abu kartu“ (pasakoma, ko nerasta + perskambinimo įrašas pagal D-23), Andrius.
- 2026-12-05: planas patvirtintas. Šaka remiasi `origin/develop` `024c36a` – perbazuoti nereikėjo.
  Retry – tik kai registras kažko nerado; D – tik kai adresas girdėtas Šiaulių zonoje (be adreso / ne
  zonoje lieka `not_client_goodbye`); „taip“ be adreso į pakartotinį klausimą – ne „tas pats“.

## Rezultatas
(commit'ai, compare URL, kas liko)
