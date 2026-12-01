# Užduotys

> Vieta: `docs/tasks/README.md`. Viena užduotis yra vienas failas `T<NN>-trumpas-pavadinimas.md`.
> Sesijos pavadinimas sutampa su failu: `ISP-T07 TTS greitis`.

## Sąrašas

| ID | Užduotis | Būsena | Šaka | Sesija |
|---|---|---|---|---|
| T01 | Tiketo kontaktai tik iš kliento žodžių | retro | fix/ticket-contact-grounding | ISP-T01 tiketo kontaktų grounding |
| T02 | Testai neliečia repo failų | retro | fix/test-locale-isolation | ISP-T02 testų izoliacija |
| T03 | Eval istorija su versijomis | retro | feat/eval-history | ISP-T03 eval istorija |
| T04 | Numeris po registracijos tik perklausus | retro | fix/post-registration-phone-readback | ISP-T04 numeris po registracijos |
| T05 | Gyvų skambučių patikros ratas | retro | docs/live-check-round | ISP-T05 gyvų skambučių patikra |
| T06 | Trumpas „taip“ ir eval lūkesčiai | retro | fix/short-yes-and-eval | ISP-T06 trumpas taip ir eval |
| T07 | Faktų konflikto klausimas be vidinių reikšmių | retro | fix/evidence-conflict-wording | ISP-T07 konflikto klausimas |
| T08 | Balso įvesties vientisumas | planuojama | fix/voice-input-integrity | ISP-T08 balso įvestis |
| T09 | Fazė su tikslu: identifikacija variklio rankose | peržiūra | feat/phase-owned-identification | ISP-T09 identifikacijos fazė |
| T08 | Balso įvesties vientisumas | peržiūra | fix/voice-input-integrity | ISP-T08 balso įvestis |
| T09 | Fazė su tikslu: identifikacija variklio rankose | planuojama | feat/phase-owned-identification | ISP-T09 identifikacijos fazė |

Būsenos: `planuojama` → `vykdoma` → `peržiūra` (push, laukia PR) → `atlikta` → `retro` (padaryta).

---

## Šablonas (`T<NN>-pavadinimas.md`)

```markdown
# T<NN> — <pavadinimas>

**Būsena:** planuojama · **Šaka:** `<tipas>/<pavadinimas>` · **ROADMAP:** <etapas>

## Tikslas
Ką turime gauti (1–3 sakiniai).

## Kodėl
Kokią problemą sprendžia ir ką duoda. Nuoroda į STATUS/ROADMAP/radinį.

## Apimtis
- Daroma: …
- Nedaroma: …

## Atlikta, kai
- [ ] …
- [ ] testai žali (`uv run pytest`), ruff švarus
- [ ] eval: <kurie scenarijai> (jei liečia elgseną)
- [ ] STATUS.md / docs atnaujinti

## Sprendimai eigoje
(sesija čia užrašo, ką aptarėme ir nusprendėme)

## Rezultatas
(commit'ai, compare URL, kas liko)
```
