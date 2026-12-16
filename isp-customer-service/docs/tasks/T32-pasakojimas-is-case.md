# T32 – Pasakojimas iš Case
Būsena: vykdoma · Šaka: claude/case-narration-a14a14 · Sutarties eilutė: 2.5 · Uždaro: #131

## Kodėl
Agentas turi aiškinti, ką daro: „Patikrinau liniją: iki routerio ryšys geras, bet srauto nėra. Panašu, kad routeris pakibęs, todėl dabar jį perkrausime.“ Šiandien tai pasakoma tik prieš žingsnį (`reason_for`) ir prieš tiketą (`case.summary`). Kai hipotezė pasikeičia, agentas nieko nepaaiškina. Tiketo priežastis kartais imama iš netinkančio šablono, pavyzdžiui, #131: „pasirinkote specialistą“, nors klientas nieko nesirinko (`panel_device=no`).

## Principas
Pasakojimo turinį sudeda variklis iš Case faktų, kortelių, `explain` ir `needs.<faktas>.why`. Variklis jį perduoda kaip directive, o LLM tik suformuluoja. Ko variklis neperduoda, to LLM kortelėje (`speak/context_card.py`) nėra.

## Daroma
| # | Vieta | Kas pasakoma | Dabar |
|---|---|---|---|
| 1 | Įeinant į analizę | ką patikrinau ir ką radau (telemetrija) | patikrinti, ar visada pasakoma, ir užpildyti spragas |
| 2 | Hipotezė pasikeičia (kortelė atmesta, imama kita) | „Tai nepadėjo, vadinasi, ne X. Dabar patikrinsime Y, nes…“ | trūksta, reikia sukurti |
| 3 | Prieš naują žingsnį | `needs.why` arba modulio paaiškinimas | yra (`case.reason_for`); reikia išvardyti korteles ir modulius be `why` ir juos papildyti YAML'e |
| 4 | Prieš tiketą (`_summary_words` `decide/rules/case_rule.py`) | ką patikrinome, ko telefonu nepavyko, ką darys meistras | yra, bet priežastis turi būti imama iš faktų. #131: `panel_device=no` → „neturite įrenginio“. Formuluotė „pasirinkote“ leidžiama tik tada, kai yra kliento pasirinkimo faktas |

- Frazės ir priežasčių žemėlapis laikomi YAML (`locales/lt/phrases.yaml`, kortelės), ne kode.
- Ilgis: ne daugiau kaip 2 trumpi sakiniai prieš klausimą. Srauto sargas nukerpa ties 200 simbolių.
- Promptų pakeitimus, jei jų prireiks, pirma reikia suderinti su Andriumi, tada įrašyti į `docs/review/PROMPTAI.md`.

## Nedaroma
N3 (Case klausimų skaitymas), fazių rėmas, bendras promptų perrašymas, naujos kortelės.

## Atlikta, kai
- [ ] kiekvienai iš 4 vietų yra testas per `stage.plan` su pasakojimu ir kito ėjimo testas („kodėl?“, „gerai“, atsisakymas, atsisveikinimas);
- [ ] yra testas, kad jokia suvestinė nesako „pasirinkote“ be kliento pasirinkimo fakto (#131 sakinys);
- [ ] yra testas, kad pasakojime nėra faktų, kurių variklis neperdavė;
- [ ] pytest ir ruff žali;
- [ ] eval: pilnas `--runs 3` (pasakojimas liečia visus diagnozės kelius, ~0,30 USD; paleidžia Andrius);
- [ ] `docs/demo/DERINIMO_RADINIAI.md` #131 ir sutarties §2.5 „[trūksta]“ pažymėti ✓, `docs/ARCHITECTURE.md` atnaujinta.

## Sprendimai eigoje
## Rezultatas
