# T10 — Architektūros ir sprendimų dokumentai po T09

**Būsena:** vykdoma · **Šaka:** `docs/architecture-after-t09` · **ROADMAP:** P1

## Tikslas
`docs/ARCHITECTURE.md` ir `docs/DECISIONS.md` atitinka `develop` (`4db2729`); fazių diskusijos sprendimai įrašyti kaip D-xx su žyma „kol kas“.

## Kodėl
Užduočių sesijos pradeda nuo šių failų; dabar juose nėra T08/T09 pokyčių, o fazių sprendimai (2026-12-04) gyvena tik užrašuose.

## Apimtis
- Daroma:
  1. Visa architektūros peržiūros lentelė „(a) ARCHITECTURE.md / DECISIONS.md“ (§2–§14, D-05, D-16, D-23 būklė). Kiekviena eilutė prieš rašant patikrinama kode.
  2. Nauji D-xx („kol kas, tikslinama planuojant“) iš diskusijos pagal fazes: fazės forma (YAML laukai goal, done_when, reads, notes, behaviour, speak, knowledge, exit + `*_phase.py` už vėliavos), bendras taisyklių sluoksnis (D1, F1), `case_rule.py` V2 etapais (①②③, atmesti V3–V5), J3 (neišspręsta problema registruojama visada, vizitas tik sutikus, `fault_review`, b1, c1) – su D-23 frazės „technician only with consent“ pakeitimu ir nuoroda, kad tai sprendžia S7.
  3. STATUS pataisa: „balso eval jau yra“ netikslu – `--voice` = tekstas + analitikas fone, garso netikrina.
- Nedaroma: kodas, `knowledge/registracija.yaml`, ROADMAP perplanavimas, N1–N6 (balsas aptariamas vėliau).

## Atlikta, kai
- [ ] kiekviena (a) eilutė įrašyta arba pažymėta „kode kitaip“ (su vieta)
- [ ] nauji D-xx su šaltiniu (diskusija 2026-12-04, Andrius)
- [ ] testai, kurie tikrina docs, žali; ruff švarus
- [ ] STATUS.md pataisyta

## Sprendimai eigoje
(sesija čia užrašo, ką aptarėme ir nusprendėme)

## Rezultatas
(commit'ai, compare URL, kas liko)
