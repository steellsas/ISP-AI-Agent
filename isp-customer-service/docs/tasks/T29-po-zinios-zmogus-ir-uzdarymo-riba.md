# T29 – Po žinios: žmogaus prašymas ir uždarymo riba

**Būsena:** retro · **Šaka:** `claude/inform-wrap-handover-cap-ab4324` · **ROADMAP:** Stage 2 (E7)

## Tikslas
Po žinios (skola / gedimas) žmogaus prašymą sprendžia variklis (siūlo registraciją), LLM nežada skambučių ir neišgalvoja laikų; uždarymas baigiasi per ribotą ėjimų skaičių.

## Kodėl
T27 gyvi skambučiai (`…131248…0004`):
- **#116:** „noriu, kad sujungtumėt su žmogumi“ → „vadybininkas jums paskambins“ ×2 ir „ryšys atsistatys per valandą“ be tiketo. Prašymą perdavė LLM (`inform.wants_more`). Laužo „the engine decides, the LLM only speaks“ ir „people only through tickets“.
- **#117:** „Nežinau“ į „Ar dar kuo galiu padėti?“ → 10 ėjimų: skola ×4, „Geros dienos!“, bet pokalbis tęsiasi, gramatika („Ar viskas suprasite?“). `wrap_content_turns_max: 2` jau yra (`reply.py:808`) – reikia rasti, kurie keliai (`question_passthrough`, `wants_more`, `wrap_react`) jį apeina.

## Apimtis
**Daroma:**
1. **#116:** `inform_wrap` skaitytuve žmogaus / perdavimo prašymas – atskiras signalas (žodynas `debt_handover_request` jau yra). Variklio taisyklė su pavadinta priežastimi (`knowledge/registracija.yaml`) → registracijos pasiūlymas („Perduoti galiu tik per registraciją — užregistruoti?“); taip / ne / neaišku – kaip T26 skolos pasiūlyme.
2. **Kalbos sargas** (`speak/guard.py`): be tiketo frazė su pažadu skambinti / susisiekti („paskambins“, „susisieks“) ar laiku, kurio nėra faktuose, atmetama ir pakeičiama saugia fraze – visur, ne tik po žinios.
3. **#117:** visi uždarymo ėjimai – viena riba `limits.yaml` (pvz. `wrap_turns_max: 3`); pasiekus – registracijos pasiūlymas (jei Case jos reikia) arba atsisveikinimas ir pabaiga. „Geros dienos!“ – tik su tikru uždarymu; ta pati žinia antrą kartą nekartojama.
4. Testai pagal CLAUDE.md atsakymų sąrašą (taip, ne, neaišku, klausimas, atsisakymas, atsisveikinimas, mišrus ėjimas, ėjimas, kurį paėmė kita taisyklė) su sekančiu ėjimu, per `stage.plan`; golden eilutės failo gale (JSON validus).

**Nedaroma:** T28 sritis (intake, identifikacija, vardas); #112 (su N3); balsas (#119); „taip“ klausimo viduje (B, atidėta po balso testų); legacy kelias; promptų keitimai (jei prireiktų – sustoti ir klausti).

## Atlikta, kai
- [x] #116, #117 atkartoti testais pagal `…0004` eigą ir pataisyti (`tests/understanding_layer/test_t29_wrap.py`)
- [x] sargas atmeta pažadus be tiketo (testas)
- [x] testai abiem režimais žali (layer 4117 passed; legacy – žali po `test_phase` režimo šakos), ruff švarus, `dispatch.check() == []`
- [x] eval: Andrius leidžia tik šakos paleidimą, lyginama su T26 (`c6ff008`: 162/162, LLM 1742, golden 205/222); būsena `peržiūra` tik su eval rezultatu šiame faile
- [x] STATUS, ARCHITECTURE atnaujinti tame pačiame PR
- [ ] gyvas pakartojimas S4b (Andrius)

## Sprendimai eigoje
- **Trace `…0004` priežastys.** #116: skolos dialogas (`debt_news`) prašymo nepagavo – žodyne „sujunk“, „su žmogumi“ (ne „sujung…“, „su žmog…“), o pradžios „Ne,“ atmetė visą sakinį; ėjimą paėmė `inform.wants_more` (stiebas „noriu“). Po gedimo žinios kelio pas žmogų nėra visai. #117: ribą apeina `dialog.question_passthrough` (eina prieš wrap), `inform.wants_more`, `inform.anything_else`, `inform.remind`; tylos „Geros dienos!“ atidarytas (#82), wrap'as tęsėsi be ribos.
- **Po gedimo žinios „taip“ pasiūlymui** (Andrius): nauja priežastis `zmogaus_prasymas` (sutikimas: taip), tiketas `call_unfinished` (žmogus perskambina). Skolos atveju lieka `billing_request` + `ne_musu_klausimas`.
- **Pasiekus `wrap_turns_max`** (Andrius): registracija siūloma vieną kartą, jei wrap'e buvo poreikis (prašymas, klausimas, ginčas) ir ji dar nesiūlyta / neatmesta; kitaip – atsisveikinimas ir pabaiga.
- **Sargas** (Andrius): kai atmetus pažadus atsakyme nieko nelieka – neutrali frazė (`guard.no_promise`), ne pakartotinis LLM kvietimas.
- Promptas nekeičiamas; LLM gramatika ir perfrazuoti žinios pakartojimai `wants_more` viduje riboja tik riba (likutis).
- **Įgyvendinimo eigoje (Andrius):** variklio priminimas („Primenu — …“) – tik kartą; toliau į klausimą apie žinią atsakoma iš konteksto (LLM su žinios faktais), ne tuo pačiu tekstu. Pasiekus ribą **neatsisveikinama be pasiūlymo**: registracija siūloma visada, nebent pasiūlymas jau atmestas ar išnaudotas (`news_handover_offers_max`). Ankstesnė sąlyga „jei buvo poreikis“ atsisakyta.
- **Sargo laikas:** laikas sakinyje yra pažadas tik su atsistatymo / skambučio žodžiu (`time_claim_subject`); minutės neįtrauktos („palaukite 2 minutes“ – žingsnis). `paid_just_now` („per valandą po apmokėjimo“) yra verslo faktas, kurį variklis pats duoda LLM, todėl „atsistatys per valandą“ po skolos žinios leidžiama.
- **„taip“ klausimo viduje** („O kodėl taip ilgai?“) naujame pasiūlyme skaitoma kaip sutikimas, kaip ir skolos pasiūlyme – tai atidėtas B, ne šios užduoties dalis.
- **Likučiai (Andrius, ne šioje užduotyje):** po žinios klientas sako, kad neveikia kažkas kita – agentas turėtų patikslinti, kas neveikia, ir nuspręsti, kokia problema (nauja problema po žinios); klausimas ne apie mūsų paslaugas – „neturime žinių, konsultuojame apie mūsų teikiamas paslaugas“ (prompto / FAQ sritis).

## Rezultatas
**Commit'ai:** `453a99f` (užduotis), `3b4b35f` (įgyvendinimas), `a1b2ed6` ir `c40418c` (peržiūros pataisos).
**Compare:** https://github.com/steellsas/ISP-AI-Agent/compare/develop...claude/inform-wrap-handover-cap-ab4324

### Peržiūra (`/code-review high`, 8 radiniai, visi ištaisyti)
- Sargas: `system.no_promise` – tik išmetus skambučio ar laiko pažadą (išvada ar registracijos pažadas eina senu tuščio atsakymo keliu); atviras tiketas kitu reikalu pažado nebepateisina (tik šio skambučio pastaba, `appended_ticket_id`); laikrodžio laikas vertinamas atskirai, „šiandien“ / „valandos“ šalia ETA leidžiami. Laikrodžio regex'e buvo sugadinti `\b` (backspace simboliai) – „18:00“ niekada nebuvo atpažįstamas, ištaisyta.
- Po žinios klausimas ne apie gedimą vėl eina per `dialog.question_passthrough` su žinių bazės kortele (ir skaičiuojamas į ribą); klausimas, kada sutvarkys (signalas `asks_fault`), lieka su žinios faktais (#59).
- Pasiūlymo paaiškinimas žinią kartoja tik kartą per uždarymą (`wrap_news_repeats`), vėliau – `debt_cannot_answer`.
- „ne“ prieš pat prašymo stiebą („ne su žmogumi“) prašymą neigia; platus „žmogaus“ pakeistas „noriu / reikia žmog…“.
- Riba: atšaukta registracija (`answered`, nieko neužregistruota) – atsisakymas; po skolos žinios siūloma tik per skolos dialogą (`dispute_may_open`).
- Dashboard: LT etiketės naujoms sargo priežastims.

### Eval (2026-12-11, Andrius, pagrindinis checkout, šaka `c40418c`)
| Matas | T26 `c6ff008` | T29 `c40418c` |
|---|---|---|
| Pass | 162/162 | **162/162** (54 × 3, visi stabilūs) |
| Golden (layer) | 205/222 | **215/232** – kritimų sąrašas sutampa su T26, visi 10 naujų (IW10–IW13, HO01–HO06) praeina |
| LLM kvietimai | 1742 | 1739 (−0,2 %) |
| p50 / p95 `user_turn` → `agent_reply` | 512 / 1331 ms | 597 / 1497 ms (1461 ėjimas; tiekėjo greitis tarp dienų svyruoja) |
| Sargas `unbacked_*` | – | 0 (scenarijai pažadų neprovokuoja; dengia unit testai) |

`error` įrašai (24) – `hangup_net` įspėjimai skambučiuose, kurie baigiasi padėtu rageliu (8 × 3), ne T29.

**Sujungta:** PR #200 (`3c43d9e`). Konflikto sprendimas su T28 sugadino `cases_reading.json` (atvejai susimaišė, JSON nebeparsinamas) ir paliko dvi T28 eilutes README; ištaisyta retro šakoje `docs/retro-T29`, ten pat pridėtas `check-json` hook'as ir testas, tikrinantis golden failus ir užduočių lentelę.

### Liko
- Gyvas pakartojimas S4b ir `…0004` eiga balsu (Andrius).
- Po žinios „neveikia kažkas kita“ – patikslinti naują problemą; klausimas ne apie mūsų paslaugas (prompto / FAQ sritis).
- „taip“ klausimo viduje (B, po balso testų); LLM gramatika `wants_more` viduje (promptas).
