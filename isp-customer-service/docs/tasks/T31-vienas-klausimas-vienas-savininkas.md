# T31 – Vienas klausimas, vienas savininkas

**Būsena:** retro · **Šaka:** `claude/question-owner-83abf2` · **ROADMAP:** E8 · **Sutartis:** 2.4.1–2.4.4, 2.1 (QUESTION, REFUSAL, mišrus ėjimas), 2.2.2, 2.3.9, 6.8

## Tikslas
Atsakymą skaito tik tas klausimas, kurį variklis ką tik uždavė. Kiti skaitytuvai faktus gali tik išgirsti (užsirašyti), bet veiksmo nesukelia.

## Kodėl
Dauguma T27 klaidų – ta pati šaknis: atsakymą perima ne tas klausimas (#121 Case įrodymų skaitytuvas identifikacijos „Ne“ → `lights=off` → tiketas; #122 tiketo dialogas perima vardo pataisymą; #124 „Ne, Tomas“ uždarymo metu laikomas atsisakymu). Dabar `dispatch.open_question()` grąžina pirmą klausimą pagal pirmenybę, kurio `is_open(state)` true; kiekvienas klausimas atvirumą skaičiuoja iš savo vėliavų, todėl atvirų gali būti keli. Case klausimų `dispatch` sąraše nėra – `case_rule.py` tekstą skaito pats (62 vietos). Kol atvirumas skaičiuojamas iš vėliavų, kiekvienas taisymas tik perstato pirmenybę. T32 (pasakojimas) ir fazių rėmas taip pat reikalauja žinoti, ką variklis paklausė.

## Daroma
**Pirmas etapas (mechanizmas):**
1. **Klausimų knyga:** būsenoje `asked` (`id`, savininkas – fazė arba `case`, ėjimas), užpildoma variklio, kai planas užduoda klausimą. `open_question()` grąžina tik jį; `is_open` lieka kaip galiojimo patikra, ne savininko parinkimas. D-31 `DECISIONS.md`.
2. **Case kaip savininkas be N3:** Case klausimai į sluoksnį neperkeliami (N3). Kai klausė Case, `asked.owner = "case"`; `case_rule.py` atsakymą skaito tik kai savininkas `case`. Kitais ėjimais Case gauna tik nugirstus faktus (2.4.4): gali pakeisti klausimų eilę, bet neatmeta kortelės ir nepradeda registracijos (#121).
3. **Kiti klausėjai** (tiketo dialogas, analitikas, wrap) neperima ėjimo, kurio savininkas kitas (#122).

**Antras etapas (atsakymų rūšys ir patikra):**
4. Atsakymų rūšys (2.1, 2.4.2): REFUSAL tiketo pasiūlymui „Nebenoriu meistro“ (#123); mišrus ėjimas uždarymo metu „Ne, Tomas“ (#124); QUESTION po „Ar dar kuo?“ (#130 ir T33 strict xfail `test_the_answer_after_a_fix["Taip, turiu dar klausimą"]`); modelio išgirstas „galiu“ Case žingsniui (#126) ir T33 strict xfail „taip“ su gatve – tai, ką išgirdo tik modelis, patvirtinama klausimu („… – ar teisingai?“), ne išmetama; „taip“ klausimo viduje („O kodėl taip yra?“) nėra sutikimas (B, 2.3.9).
5. `dispatch.check()`: kiekvienas klausimas turi FAREWELL, QUESTION ir mišraus ėjimo handlerį; kiekvienas planas, kuris užduoda klausimą, užpildo `asked`. Tikrina testas, ne peržiūra.
6. Ėjimo pabaigoje žinoma, ar atsakyta (2.4.3): neatsakytas perklausiamas iki ribos `limits.yaml`, tada fazės išėjimas su pavadinta priežastimi.

## Nedaroma
Case klausimų perkėlimas į sluoksnį ir teksto skaitymo šalinimas iš `case_rule.py` (N3); pasakojimas (T32); smulkių paketas („koks“, #125, #127, #129, #132); balso delsa ir ėjimo skilimas (#128); promptų keitimai (jei prireiktų – siūlyti ir derinti su Andriumi, žurnalas `docs/review/PROMPTAI.md`).

## Atlikta, kai
- [x] #121–#124, #126, #130, B – kiekvienas turi testą per `stage.plan`, taip pat kitam ėjimui; abu T33 xfail tampa paprastais testais
- [x] kiekvienam naujam ar pakeistam klausimui išvardintos visos atsakymų rūšys iš CLAUDE.md sąrašo ir kiekviena ištestuota
- [x] `dispatch.check()` aptinka klausimą be FAREWELL, QUESTION ar mišraus ėjimo handlerio (patikrinta testu)
- [x] D-31 įrašytas; sutarties 2.4 **[trūksta]** eilutės atnaujintos; `ARCHITECTURE.md`, `STATUS.md` tame pačiame PR
- [x] pytest ir ruff žali (3986 passed, 13 skipped, 29 xfailed)
- [x] eval: Andrius paleido iš pagrindinio checkout'o. Pilnas šakos eval – 306/307 patikrų (krito tik S9c), po pataisymo S9c `--runs 3` – 3/3 stabilus. Pilnas eval `--runs 3` prieš develop bazę nelygintas.

## Sprendimai eigoje
- Du etapai su sustojimu (Andrius): po 1–3 – pytest ir ataskaita, antro etapo planas atskirai.
- Pirmo etapo planas patvirtintas su sprendimais: S1 `dialog.asked` – naujas laukas, `active_question` kol kas lieka; S2 nugirstu laikomas tik faktas, pasakytas atsakant į kito savininko klausimą (pasakojimas be klausimo priimamas kaip iki šiol); S3 nugirsti faktai – `state.notes` (`kind="fact"`, `status="heard"`); S4 nutrauktas (barge-in) klausimas lieka `asked`.
- Pirmo etapo eigoje (mechanika, be naujų lūkesčių):
  - Kas paklausta, fiksuojama ėjimo pradžioje (`turn.asked_out`, `turn.case_owns`): handleris, uždaręs savo klausimą prieš skaitydamas atsakymą, atsakymo nepraranda.
  - Atsakymas be naujo klausimo (narratorius atsakė į kliento klausimą) palieka ankstesnį klausimą atvirą, kol jo būsena atvira (sutarties 2.4: atsakyti ir grįžti prie to paties klausimo).
  - Knyga sprendžia tarp savininkų; savininko viduje jo nuolatiniai klausimai skaito kaip iki šiol (`inform_wrap` paklaustas → `debt_news` vis tiek skaito), o uždarius paklaustą klausimą tame pačiame ėjime gali skaityti kitas to paties savininko klausimas (adresas patvirtintas → vardas iš užrašų).
  - Kito savininko klausimas gali laukti, kol paklaustas kitas (pabaigos patvirtinimas virš paslaugos pasirinkimo); `asked_mismatch` žymi tik atvirą klausimą be klausėjo arba to paties savininko.
  - `caller_owed` apima ir vardo perklausimą („Išgirdau – Paulius. Ar teisingai?“): kontaktų dialogas laukia, kol jis uždarytas (#122 šaknis: `head_rule` nepaleisdavo galvos taisyklių kontaktų etape).
  - Adreso pataisymas lieka atsakymas į bet kurį klausimą (jis tik užduoda patvirtinimo klausimą); vardas iš anksčiau girdėto sakinio skaitomas be vartų (`caller_intro(heard_before=True)`).
  - Atsisveikinimas į `problem_confirm`/`problem_service`/`name_confirm` – paklausto klausimo handleris perduoda pabaigos patvirtinimą (`dialog.confirm_end`), nes `free_turn` nebeperima kito savininko atsakymo.
  - `holder_clarify` knygoje kol kas neregistruojamas (ne layer klausimas).
- Antro etapo planas patvirtintas („Pritariu, pradėk“). 4–5 punktų sprendimai:
  - **Mišrus ėjimas** – bendra žymė `mixed`: skaitytuvas ją deda „taip“/„ne“ skaitymui, kai sakinyje lieka žodžių be mandagumo žodžių (`answer_filler`), ir tie žodžiai nėra atsisveikinimas ar „nebenoriu“ (`carries_more`). Kiekvienas klausimas deklaruoja `mixed`: savo handlerį arba `BY_KIND` (jo rūšies handleris skaito likusią dalį); be deklaracijos `dispatch.check()` krenta. Savą handlerį turi `closing_turn` (atsako kaip į klausimą, #124/#130) ir `inform_wrap` („Ne, Tomas“ – reakcija, ne atsisveikinimas, #124); kiti – `BY_KIND`.
  - **#130**: po „Ar dar kuo?“ sakinys, kurio taisyklės neperskaitė, bet jame yra turinio („Kadėl tai buvo?“), atsakomas kaip klausimas; uždarymo ėjimų riba (`closing_max_turns`) lieka.
  - **#123**: „nebenoriu (meistro)“, „nenoriu meistro“, „nieko nereikia“ – registracijos atsisakymas (`ticket_cancel`), vienas perklausimas, tada be tiketo.
  - **B (2.3.9)**: klausimo sakinyje „taip“ ar „ne“ viduje nėra sutikimas ar atsisakymas; sutikimą duoda tik pradžios žodis („Taip, ir kada paskambinsit?“) arba registravimo veiksmažodis.
  - **#126**: „Negaliu dabar. Ai, galiu.“ – skaitomas paskutinis sakinys apie priėjimą; tai, ką „galiu“ išgirdo tik modelis, perklausiama („Ar jūs jau prie routerio?“), ne išmetama.
  - **T33 likutis**: modelio „taip“ su gatve prie adreso klausimo – gatvė išgirsta kaip ir modelio VALUE (patikrinta registre, patvirtinama adreso perskaitymu), ne išmetama. `test_a_model_yes_with_a_part_is_not_taken` → `…_hears_the_part`.
  - `case.resolved` ir kiti Case planai, kai byla uždaryta, knygoje klausimo neįrašo („Ar dar kuo?“ – uždarymo nuolatinis klausimas).
- **Eval.** Andrius paleido šakos eval iš pagrindinio checkout'o: 306/307, krito S9c (`disposition`: tiketas vietoj `resolved`). Priežastis – „Gedimo nebėra, viskas susitvarkė“ į „Ar tikrai baigti?“: klausimas `end_confirm` valdė ėjimą, Case rezultatą tik nugirdo. Pataisymas (Andrius: variantas A, „perkelti užrašą“): `end_confirm`, perskaitęs „veikia“, perduoda ėjimą Case'ui (`turn.case_owns`), o tai, ką perceive nugirdo, įrašoma tuo pačiu keliu kaip Case'o paties ėjimo (`perceive.evidence.adopt_overheard`). S9c po pataisymo – 3/3.
- **6 punktas (Andrius: variantas A, testo sargas).** Testų rinkinyje tas pats klausimas iš eilės klausiamas daugiausia 7 kartus (`ident_part` iki savo saugos ribos), ir visais atvejais suveikia jo paties riba bei fazės išėjimas. Todėl: `question_asks_max: 8` (`limits.yaml`), knyga ėjimo pabaigoje žymi `answered` / `asked_again`, o viršijus ribą – `asked_over_cap`, dėl kurio testas krenta (kaip `asked_mismatch`). Variklio tinklo veikimo metu nėra: kiekvienam savininkui reikėtų savo išėjimo, kurio nė vienas kelias nepasiekia. Case žingsniai skaičiuojami savo ribomis (`step_repeat_max`, `case_fact_asks_max`).
- Andrius priėmė tris lūkesčių pokyčius: faktas, pasakytas per vardo perklausimą, lieka nugirstas (`notes`, ne `case.facts`); atsisveikinimą į `name_confirm` skaito pats perklausimas (`read=farewell`); atsisveikinus spėjimas paleidžiamas tame ėjime (`guess_passed`, ne `guess_stale`).

## Rezultatas
- PR #207 (sujungtas į `develop`): `c692cce`–`83b5a19` – 1–6 punktai ir peržiūros pataisymai.
- PR #208 (sujungtas į `develop`): `0dc863a` (eval sprendimas), `f9619e9` ir `a71af55` (S9c), eval rezultatas šiame faile ir STATUS.
- Liko: gyva patikra #121/#124/#126; pilnas eval `--runs 3` prieš develop bazę nelygintas.
- Retro: dvi pamokos `docs/lessons.md` (eval kritimo kelias teste; eval ant pataisymo commit'o).
