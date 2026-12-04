# T10 — Architektūros ir sprendimų dokumentai po T09

**Būsena:** retro · **Šaka:** `docs/architecture-after-t09` · **ROADMAP:** P1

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
- [x] kiekviena (a) eilutė įrašyta arba pažymėta „kode kitaip“ (su vieta)
- [x] nauji D-xx su šaltiniu (diskusija 2026-12-04, Andrius)
- [x] testai, kurie tikrina docs, žali; ruff švarus
- [x] STATUS.md pataisyta

## Sprendimai eigoje
- 2026-12-04: planas patvirtintas.
- c1 ir D-14 (Andrius): **D-14 nekinta** – registruotas incidentas → kontaktinis įrašas su `outage_id`;
  `append_ticket` tik kai incidentui jau yra atviras `network_fault`; incidento nėra → naujas `network_fault` (D-28).
- Nauji sprendimai: D-24 fazės forma, D-25 bendras sluoksnis, D-26 intake, D-27 `case_rule.py` V2, D-28 registracija (J3).
- STATUS: teiginio „balso eval jau yra“ pačiame faile nebuvo; patikslintos §8 ir §9 eilutės apie `--voice`.

### „Kode kitaip“ (dokumente parašyta pagal kodą, `4db2729`)
| (a) teiginys | Kode | Vieta |
|---|---|---|
| §4.2 LLM skaitytuvo praleidimas siauresnis (su vėliava) | sąlyga „po commit, ≤6 žodžiai“ nuo vėliavos nepriklauso | `perceive/perception.py` `_engine_read` |
| §4.2 fazės langas iki commit | baigiasi ir pasidavus ar užsidarius bylai | `decide/rules/identify_phase.py` `plan`, `give_up` |
| §5.2 eilės 4–10 | 6-os nėra, yra 7.5 | `decide/policy.py` `RULES` |
| §6 `same_number` išimtis | yra variklio taisyklėje, ne `execute/ticket.py` | `decide/rules/ticket.py:237` |
| M1 „du LLM refusal“ | trys LLM keliai | `decide/rules/ticket.py:218`, `decide/rules/case_rule.py` `_step_refused`, `decide/rules/identify_phase.py:202` |
| §14 žymės gyvos | gyva tik `bridge_bound`; `bridge_plug_reported`, `escalate_clarify_due` niekur nenustatomos True | `decide/rules/case_rule.py:3063`, `identification.py:84,89` |
| D-05 „viena frazė hipotezės nekeičia“ lieka | su išlyga: priimtas `rules_out` faktas kortelę numeta iškart | `decide/rules/case_rule.py` |

### Peržiūra (`/code-review high`)
10 radinių; Andrius: „taisyk visus“. 1 ir 2 radiniai atkurti laikinu testu per `stage.plan`
(testas neįtrauktas): konflikto klausimas pažymimas užduotu, bet nuskamba Case planas; `flip`
abejonė neužduodama ir blokuoja naujas. Dokumente aprašytas esamas elgesys; kodo pataisa – atskira užduotis.

## Rezultatas
- Pakeista: `ARCHITECTURE.md`, `DECISIONS.md`, `STATUS.md`. Kodas ir YAML nekeisti.
- pytest 2694 passed, 13 skipped, 31 xfailed; `ruff check` ir `ruff format --check` švarūs. Atskiro testo, tikrinančio docs, nėra. Eval neleistas.
- Commit'ai: `dd1967d`, `81ae8cc`, `5a7d7c8`. Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...docs/architecture-after-t09
- Sujungta: PR #166. Retro: pamokos `docs/lessons.md`; po T11 merge (#167) atnaujinti ARCHITECTURE §4.2, §5.3, §6, §8.
- Liko: kodo klaidos (konflikto klausimas, `flip` abejonė) – T13.
