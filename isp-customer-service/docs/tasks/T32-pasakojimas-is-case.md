# T32 – Pasakojimas iš Case
Būsena: peržiūra · Šaka: claude/case-narration-a14a14 · Sutarties eilutė: 2.5 · Uždaro: #131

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
- [x] kiekvienai iš 4 vietų yra testas per `stage.plan` su pasakojimu ir kito ėjimo testas („kodėl?“, „gerai“, atsisakymas, atsisveikinimas);
- [x] yra testas, kad jokia suvestinė nesako „pasirinkote“ be kliento pasirinkimo fakto (#131 sakinys);
- [x] yra testas, kad pasakojime nėra faktų, kurių variklis neperdavė;
- [x] pytest ir ruff žali (4101 praeina; krenta tik `test_each_task_has_one_row` – README T31/T35 dublikatai, jau `develop`'e);
- [x] eval: pilnas `--runs 3` — 54/54 STABLE, nestabilių 0 (pasakojimas liečia visus diagnozės kelius, ~0,30 USD; paleidžia Andrius).
- [x] `docs/demo/DERINIMO_RADINIAI.md` #131 ir sutarties §2.5 „[trūksta]“ pažymėti ✓, `docs/ARCHITECTURE.md` atnaujinta.

## Sprendimai eigoje
- **Vienas failas `knowledge/narration.yaml`** (ne `summary_reasons.yaml`, kaip plane): jame ir linijos
  faktai (1 vieta), ir suvestinės priežastys (4 vieta). Tikrina `contract/narration.check` per kortelių
  patikrą: faktai iš kortelių žodyno, frazės yra, frazė su „pasirink“ privalo turėti `chosen`.
- **#131 priežastis:** `offer_guide.answered_when` įrašo `guide_agreed=no` kaip kliento faktą (kad žingsniai
  praleistų save). Tas pats įrašas lieka, bet faktas pažymimas `case.derived`; `chosen` taisyklė jo
  pasirinkimu nelaiko. Grupės: `has_computer=no` prieš `bridge_agreed=no`, `panel_device=no` prieš
  `guide_agreed=no` – sakoma tik pirma tinkanti.
- **1 vieta:** visos 7 sprendžiamos kortelės išvadą jau sako pirmame analizės ėjime (patikrinta per visą
  grafą). Spraga liko tik tada, kai kortelė dar nenusistovėjusi (kelios galimos) – ten `_announce_line`.
- **2 vieta:** kortelė numetama trijose vietose (`rules_out` naujam faktui, `_fix_did_not_help`,
  `_retry_or_give_up`) – visos per `case.dropped`. Formuluotės: „Tai nepadėjo, vadinasi, {ne}.“ ir
  „Tai keičia vaizdą: {ne}.“ (ne „pagal tai, ką pasakėte“ – kortelę atmeta ir telemetrija). `{ne}` iš
  `verdict.<gedimas>.not`, kurį turi kiekviena sprendžiama kortelė (testas). Su atmesta kryptimi
  faktų sąrašas nesakomas – tik atmesta kryptis ir nauja išvada (2 sakiniai).
- **3 vieta:** 5 kortelių `needs` (`no_mac_observed` lights, power_cable, outlet_works, lan_active;
  `healthy_to_router` fail_device) neturėjo `why`, nors 3 frazės `phrases.yaml` jau buvo – dabar nurodytos,
  2 naujos. Nauji `step_why`: `reach`, `panel_device`, `offer_guide`, `offer_bridge`, `offer_fix`,
  `cable_ready`, `wifi_ready`, `guide`. Krovėjas tikrina `needs.why` frazę; testas – kad kiekvienas
  `ask`/`instruct` žingsnis turi priežastį. `volunteered` faktai (be `ask`) priežasties nereikia.
- **Peržiūros pataisos** (Andrius: „taisyk 3 svarbius“): `narration` įtrauktas į žinių `reload()`;
  `case.dropped` išvalomas, kai grįžta ta pati kortelė ar ateina žinia (nebeišlieka iki vėlesnės kitos
  kortelės); linijos išvada nesakoma kartu su nugirsto fakto patvirtinimu (`OVERHEARD` judesys).
  Smulkūs radiniai (žodis „pasirink“ kode, `case.derived` nevalymas, „ONE short clause“) palikti.
- **Kortelės eilutė** (`context_card.py`) – vienintelis modelio kortelės pakeitimas, įrašytas `PROMPTAI.md`.
## Rezultatas
Visi „Atlikta, kai“ punktai įvykdyti. Pasakojimas keturiose vietose sudedamas iš Case faktų
(`knowledge/narration.yaml`, `case.pivot.*`, `verdict.<gedimas>.not`, `step_why`); #131 uždarytas.
46 nauji testai, pilnas suite žalias (krenta tik README dublikatų testas, sutvarkytas retro metu),
eval `--runs 3` 54/54 STABLE. `/code-review high`: 3 svarbūs pataisyti (`f431820`), 3 smulkūs ir
3 seni `develop` radiniai palikti. Būsena lieka `peržiūra`, kol PR nesujungtas.

**Liko:** smulkūs radiniai („pasirink“ kode, `case.derived` nevalomas, „ONE short clause“);
seni radiniai (atsisveikinimas po suvestinės nepatvirtinamas; „nespėjau pasakyti“, kai `fault` None;
`foreign_mac` → `stuck_backstop`); testas, kad kiekvienas `contract/` modulis su `get()` kešu yra
`reload()` sąraše.
