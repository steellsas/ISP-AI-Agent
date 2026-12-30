# T51 – Pakeitus adresą nelieka seno adreso gedimo

**Būsena:** vykdoma · **Šaka:** `claude/funny-goldberg-b34a2a` · **Sprendimai:** D-23, D-31

## Tikslas
Kai jau atpažintas klientas pasako, kad skambina dėl kito adreso, naujo adreso diagnostika prasideda iš naujo: niekas iš seno adreso gedimo į ją nepatenka.

## Kodėl
Rasta T48 metu ([T48](T48-agentas-pasitikslina.md), „Rasta, bet čia netaisoma“). `reopen_identification` išvalydavo klientą ir diagnozę, bet ne `state.case`. Patikrinta per visus ėjimus: perėjus iš CUST001 (`no_mac_observed`) į CUST112 (`router_hung`) agentas toliau klausė apie maitinimo laidą, naujo gedimo nepasakė ir jo skambutyje paleido `simulate_router_power_on`. Vien išvalyti `case` neužtenka: seni atsakymai buvo perskaitomi iš naujo, o antram klientui `update_mac` atmesdavo limitas.

## Daroma
1. `state.case` pradedamas iš naujo visas (`CaseState()`), ne pavieniai laukai.
2. Sakiniai, pasakyti tarp identifikacijos ir adreso keitimo, nebeskaitomi kaip faktai ir tiketo „paskutiniai žodžiai“. Pats `heard_utterances` netrumpinamas: pagal jo ilgį taisyklės skaičiuoja kliento ėjimus.
3. `intake.symptoms` perskaičiuojami iš likusio pasakojimo.
4. Linijos veiksmų skaitikliai (`update_mac`, `reset_port`, `simulate_*`) naujam klientui prasideda nuo nulio.
5. Kai vardas jau žinomas, patvirtinus naują adresą rezultatas (skola, avarija, gedimas) pasakomas iškart.
6. Žinios dialogas (`state.closing`: skolos ginčas, pasiūlymas registruoti, pabaigos skaitikliai) ir `ticket.request_type`, `request_note` pradedami iš naujo; lieka tik `secondary_problems_asked`.

**Išlieka:** problema, skambinančiojo vardas, `anamnesis_*`, pasakojimas iki pirmos identifikacijos, adreso keitimo sakinys ir pokalbio tekstas, kurį mato modelis.

## Nedaroma
Kiti skambučio būsenos laukai (žr. „Liko“); prompt'ai; adreso keitimo atpažinimas ir jo klausimo tekstas.

## Atlikta, kai
- [x] testai per visus ėjimus: adreso keitimas ir ėjimai po jo, ta pati kortelė abiem adresais, antras keitimas, „ne, dėl to paties“, tiketo įrašas
- [x] visas `pytest` žalias, `ruff` švarus
- [x] ARCHITECTURE.md atnaujinta
- [ ] pilnas eval ne blogesnis nei 56/56 (`9bd5559`)
- [ ] `/code-review high`, radiniai aptarti su Andriumi

## Sprendimai eigoje
- 5 punktus Andrius patvirtino 2026-12-30; įgyvendinta po T48 sujungimo (`573d972`). Galutinis T48 kodas plano nepakeitė.
- 6 punktą Andrius patvirtino 2026-12-30 kaip skolos ginčo likutį. Visa `closing` grupė, ne vien `debt_*`: `handover_offers` limitas bendras su skolos pasiūlymu, o likęs `request_type` sustabdytų naujo adreso patikrą (`ensure_diagnosed`).
- `simulate_*` skaitikliai pridėti prie 4 punkto: kitaip žingsnis galėtų būti palaikytas jau atliktu.
- Prabėgom užrašyti seno adreso faktai (`notes`, `kind="fact"`) ištrinami, ne atmetami: `notes.add` tos pačios vertės antrą kartą neužrašo, todėl atmestas užrašas nutildytų tą patį faktą naujam adresui.

## Rezultatas
**Commit'ai:** `a4dbdb0` pataisa, testai ir ARCHITECTURE.md; `72fb1fd` užduotis; po jo – skolos ginčo likutis (6 punktas).

| Kas | Rezultatas | Kodas |
|---|---|---|
| Testai | 5800 žalių, iš jų 17 naujų | su 6 punktu |
| `ruff` | švarus | su 6 punktu |
| Pilnas eval | dar neleista | |
| `/code-review high` | dar neleista | |

`observe/test_api.py` kartais nulūžta su segfault LangGraph SQLite saugykloje (`end_session` → `_write_between_turns` kitoje gijoje). Tai ne šios užduoties klaida: paleidus po 24 kartus, `develop` (`573d972`) nulūžo 2, šaka 1. Atskira užduotis.

**Liko:**
- Klientui grįžus prie pirmojo adreso, jo linijos veiksmai gali būti atlikti dar kartą. Retas atvejis, siūloma palikti.
