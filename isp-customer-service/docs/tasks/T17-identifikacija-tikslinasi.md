# T17 — Identifikacija tikslinasi: pakartoja adresą ir sąžiningai pasako, ko nerado

**Būsena:** peržiūra · **Šaka:** `feat/identify-retry-and-honest-end` · **ROADMAP:** P1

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
- [x] testai visoms C atsakymų rūšims ir D pabaigai + kitas ėjimas
- [x] testai žali (`uv run pytest`), ruff švarus
- [ ] eval su vėliava: `I*` `--runs 3` ne blogiau; jei reikia – naujas scenarijus „tas pats adresas du kartus“ (eval leidžia Andrius iš pagrindinio checkout'o po sujungimo; worktree `.env` neturi – jo neliesk)
- [x] STATUS.md ir `docs/ARCHITECTURE.md` §4.2 (identify žingsniai) atnaujinti

## Sprendimai eigoje
- 2026-12-05: D pabaiga – „abu kartu“ (pasakoma, ko nerasta + perskambinimo įrašas pagal D-23), Andrius.
- 2026-12-05: planas patvirtintas. Šaka remiasi `origin/develop` `024c36a` – perbazuoti nereikėjo.
  Retry – tik kai registras kažko nerado; D – tik kai adresas girdėtas Šiaulių zonoje (be adreso / ne
  zonoje lieka `not_client_goodbye`); „taip“ be adreso į pakartotinį klausimą – ne „tas pats“.
- Eigoje (Andriui peržiūrėti): „dalių kelias išsemtas“ = `ident_retry_after_stale` (2) ėjimai iš eilės, kai
  klientas sakė adreso dalis, o naujo neatsirado. Ne „registro not_found“, kaip plane: registro neatpažinta
  gatvė („Saulės gatvė 5“) kortelėje net nepasirodo, o „nežinau“ vis tiek neskaičiuojamas.
- „Tas pats“ lyginama su tuo, kas laikyta klausimo metu (`asked.held`): pakartota gatvė percepcijoje
  tampa „heard“, todėl ėjimo progresas ją laikytų nauja.
- Po pakartotinio klausimo „nežinau“ į kodo klausimą – kodo klausiama dar kartą, tada D pabaiga.
- Po `/code-review high` (Andrius: „taisyk visus 7“): „tas pats“ – tik kaip atskiri žodžiai ir ne po „ne“;
  miestas, pridėtas prie tos pačios gatvės, – tas pats adresas (be gatvės – nauja informacija); D pabaiga
  (kodo nėra / nerastas) – tik kai adreso kelias išsemtas (`address_spent`: kodo klausta dėl to ir nieko naujo
  neatsirado), kitaip kaip T14 (`not_client` arba kita adreso dalis). Du testai pataisyti, 5 nauji.

## Rezultatas
- Commit'ai: `46e917f` (užduotis), `975c3d9` (kodas, testai, docs), `7c72867` (7 review radiniai), merge su
  `develop` (T15, T16; konfliktai tik `STATUS.md` D5 ir `tasks/README.md`).
- Testai: 29 fazės testai `test_phase_address_again.py`; visas rinkinys žalias (2911 passed), ruff švarus.
  `/code-review high`: 7 radiniai (4 svarbūs), visi pataisyti.
- Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...feat/identify-retry-and-honest-end
- Liko: eval su vėliava `I*` `--runs 3` (Andrius, iš pagrindinio checkout'o); galimas naujas scenarijus
  „tas pats adresas du kartus“.
