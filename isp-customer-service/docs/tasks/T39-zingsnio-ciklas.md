# T39 – Žingsnio ciklas: agentas laukia, mato ir tikrina
Būsena: retro · Šaka: claude/step-cycle-9cf0e6 · Sutarties eilutė: 6.4, K9, 2.1, 2.3.9

## Tikslas
Agentas žingsnio metu elgiasi kaip meistras: palaukia, pamato, ką klientas padarė, ir patikrina prieš eidamas toliau.

## Kodėl
Radiniai #139, #144, #150, #151, #152, #154, #155 – daugiausia svarbių klaidų iš T37 demo rato (miręs routeris – Giedrius, Wi-Fi – Aldona). Priežastys ir skambučių ID: [GYVI_SKAMBUCIAI_DEMO.md](../testing/GYVI_SKAMBUCIAI_DEMO.md); planas ir eilė: [T37_TAISYMU_PLANAS.md](../testing/T37_TAISYMU_PLANAS.md).

```
nurodymas ─► „dar darau“ ─────► „Gerai, palauksiu.“ (faktas nerašomas, nurodymas nekartojamas)
          ─► linija pasikeitė ► agentas prabyla pats (K9)
          ─► „padariau“ ──────► patikra ─► „Ar jau veikia?“ ─► kitas žingsnis
agento veiksmas („sekundėlę“) ► agentas pats tęsia, kai baigia
```

## Apimtis
**Daroma**
1. `status: doing` – faktas iš to ėjimo nerašomas, nurodymas nekartojamas (#139, #151).
2. Žingsnio metu linija tikrinama periodiškai; pasikeitus `device_seen` ar kitam laukiamam faktui agentas reaguoja (#150).
3. Po savo veiksmo (`bind`, `port_reset`) agentas pats tęsia iki patikros klausimo (#152).
4. Po kiekvieno pataisymo – patikra, taip pat kai faktas jau pasikeitė (`ladders/wifi.yaml`, `run_when: wifi_on=no`) (#154).
5. „Turiu kompiuterį“ – tik faktas, sutikimas tiltui klausiamas; neaiškus „galo?“ tikslinamas (#144).
6. Kita rozetė – atskiras žingsnis prieš išvadą; patikrinti visas frazes, kuriose po „?“ yra nurodymas, nes `speak/guard.py` (`one_question`) jį nukerpa (#155).

**Nedaroma:** Case klausimų perkėlimas į supratimo sluoksnį (N3), nurodymų skaidymas (T40), „Nesutinku“ / „Tomo žmona“ skaitytuvo klaidos (atskira užduotis). Planuojant nubrėžti ribą su N3, kad darbas nebūtų daromas du kartus.

**Atsargiai:** agento pradėtas ėjimas (K9) – nauja laukianti balso būsena ir dalijasi būsena su kliento ėjimu. Plane prieš kodą surašyk, kas bendra (būsena, tracer, DB, gijos) ir kaip kiekvienas sutvarkomas (kopija, žymė, lock), ir kiekvieną išėjimo kelią su testu: klientas prakalba tuo pačiu metu, tyla, ragelis, kitą ėjimą užima kita taisyklė (CLAUDE.md „A voice state that waits has a closer on every path“; T38 pamoka).

## Atlikta, kai
- [ ] Giedriaus (`…095905…`) ir Aldonos (`…100957…`) eiga atkartota testuose be šių klaidų;
- [ ] agento pradėtas ėjimas turi uždarymą kiekviename kelyje: klientas prakalbo, tyla, ragelis, kita taisyklė (testai);
- [ ] testai žali (`uv run pytest`), ruff švarus;
- [ ] eval: miręs routeris, pakibęs routeris, Wi-Fi scenarijai – šakos kodui pagrindiniame checkout'e leidžia Andrius PRIEŠ PR merge; jei neleidžiamas – faile aiškiai „eval neleistas: <priežastis>“;
- [ ] ARCHITECTURE.md, sutarties „[trūksta]“ žymos ir radinių būsenos atnaujintos tame pačiame PR.

## Sprendimai eigoje

- **K9 agento ėjimas tylos metu (#150 B dalis) iškeltas į atskirą užduotį** (Andrius, 2026-12-22).
  T39 linijos pokytį mato tik kliento ėjime (C2). Sutartyje K9 lieka **[trūksta]** su nuoroda;
  dizainas perduotas Andriui /plan-task'ui.
- **Tilto pasiūlymas – du klausimai** (Andrius): „Ar turite kompiuterį?“ (turėjimas – tik faktas) →
  „Ar sutinkate laikinai prijungti jį tiesiai prie linijos?“. Jei `has_computer=yes` jau žinomas –
  iškart sutikimas.
- **„Dar darau“ virš ribos** (`step_doing_max` 3): ne `case.guided_offer`, o įprasta žingsnio
  pagalba (esamas kelias). `guided_offer` skirtas tik vedamam sprendimui kliento įrenginyje.
- **Linijos nuotrauka** (`case.line_at`): kai išeina nurodymas, užrašoma, ką linija rodo kito
  veiksmo `requires` faktams. Žingsnis laikomas atliktu tik tada, kai linija pasikeitė PO
  nurodymo (svetimas įrenginys, matytas iš anksto, nieko neįrodo). Raktas – `fault.solution.step`,
  todėl kitam žingsniui nuotrauka negalioja; valoma `_advance` ir `_drop_card`.
- **Linija rodo atliktą žingsnį – Case pasilieka ėjimą** net kai žodžiai skamba kaip šalutinis
  klausimas („Kabelis, kuris išeina į sieną… Kišau“): tas pats kelias kaip `carries_a_fix_answer`,
  klausimas atsakomas tame pačiame atsakyme.
- **`plan_redecide_max` 3 → 5.** Planas sakė, kad 3 pakaks; testas parodė, kad demo tilte
  grandinė yra reflect → linijos skaitymas → bind → port_reset → patikra (4 perplanavimai).
  Kiekvienas – variklio ėjimas be LLM. Andrius pritarė (2026-12-22).
- **„Pririšau“ sakoma tik po sėkmingo įrankio** (`turn.tool_ok`) ir kai linijoje eina srautas.
  Su nepavykusiu `update_mac` (`success: false`) agentas būtų pasakęs „pririšau“, nes
  `_action_ran` skaičiuoja iškvietimus, ne sėkmę.
- **Nutrauktas ėjimas nesako ir parašytų žodžių** (`execute/say.py`). Modelio kelias tai jau darė,
  parašytų žodžių kelias – ne (senesnė spraga). T39 ją išryškino, nes „palaukit“ dabar gauna
  parašytą frazę. Atskiras commit'as. Andrius pritarė (2026-12-22).
- `test_steps` „Palaukite“ perkrovimo žingsnyje: laukiama `case.wait_doing` vietoj `case.reboot`
  (sutarties 6.4 elgesys).
- **C4 – patikra po pataisymo**: pasakytas nurodymas, kurio `run_when` nustojo galioti dėl kliento
  atsakymo, laikomas atliktu (`fix_took`), ne „nebetaikomu“. Po jo einanti patikra vykdoma
  nepaisant savo `run_when` (`case.fix_said`), o `skip_when` lieka. YAML nekeistas.
- **C5 – pavadinimai**: `offer_bridge` lieka pirmu klausimu (išvada + „Ar turite kompiuterį?“), bet
  skaito tik turėjimą (`detect_bridge_have`); naujas `bridge_consent` klausia sutikimo. Taip seni
  testai, laukiantys `case.offer_bridge` po maitinimo, liko teisingi. Naujas modulio laukas
  `ask_first`: kai ankstesnis kortelės žingsnis nevyko (kompiuteris jau žinomas), sutikimo
  klausimas pats pasako išvadą.
- **C5 – skaitytuvai**: „Kodėl taip?“ (klausimas be atsakymo) nėra „taip“ nei turėjimo, nei
  sutikimo klausimui; „nenoriu“ – atsisakymas net šalia „turiu“. `detect_reach`: ASR forma
  („galo“, „galu“…) su „?“ – ne atsakymas, žingsnis klausiamas iš naujo esamu keliu (atskiros
  „taip ar ne?“ frazės nepridėjau).
- **C6 – kita rozetė**: `power_other_socket` (kortelėje `run_when: [lights=off]`,
  `skip_when: [outlet_works=tried]`) su savu faktu `other_socket_lit`: `outlet_works` žodynas „taip“
  skaito kaip „rozetę išbandžiau“, o šiam klausimui „taip“ reiškia „užsidegė“. Užsidegė →
  patikra su priežastimi `cause.outlet`. Po neišsprendusio laido įkišimo, kai lemputės vis dar
  nedega, irgi klausiama kitos rozetės (`test_case_rule` lūkesčiai pakeisti).
- **C6 – frazės po „?“**: perrašytos visos žingsnių frazės (`modules.`, `pack.`, `equipment.`,
  `solver.`), kad klausimas būtų paskutinis; testas tai tikrina. `identification.*` frazės
  palikti: identifikacijos kopėčios sakomos kaip parašytos, sargas jų nekarpo.
- **Peržiūros pataisymai (Andrius: „taisyk visas 6“)**:
  - Pataisymas „prigijo“ tik dėl fakto, kurį jis keičia: naujas modulio laukas `changes`
    (`wifi_enable`, `wifi_join_own`, `wifi_join_same`, `cable_reseat`, `nic_enable`,
    `plug_power`). Patikra po jo praleidžia tik tų faktų `run_when`, kitos sąlygos lieka.
  - Po „palaukit / tuoj“ klausimas (ir be „?“), nesupratimas ar prašymas pakartoti →
    `asks_back`, ne „Gerai, palauksiu.“ (žodynai `tail_ask_words`, `tail_leading_words`).
  - Po žiūrėjimo žodžio („pažiūrėsiu, ar dega“, `look_marks`) klausiamasis žodis yra tai, ką
    klientas žiūrės, ne rezultatas.
  - Modelio `not_now`, `refuses`, `pushback` nesulaikomi; modelio `asks_back` – kaip klausimas.
  - Perėjimų riba ties tyliu veiksmu: sakomi paskutinio to ėjimo veiksmo žodžiai
    (`turn.action_say`).
  - Pririšimas pasakomas pirmas bet kuriame to ėjimo atsakyme, jei patikra jo nepasakė
    (be srauto). Testas imituoja „patikra be žodžių“: demo DB srautas eina ir be prievado
    perkrovimo.

## Rezultatas

- „Dar darau“ (#139, #151): žingsnio faktas nerašomas, agentas sako parašytą „Gerai, palauksiu.“
  ir nurodymo nekartoja; po `step_doing_max` (3) – įprasta žingsnio pagalba. Klausimas,
  nesupratimas ar prašymas pakartoti po „palaukit“ atsakomas, „pažiūrėsiu, ar dega“ – laukiama.
- Linija kliento ėjime (#150 A): pasikeitusi po nurodymo linija baigia žingsnį; pririšimas,
  prievado perkrovimas ir patikra – tame pačiame ėjime (#152), „pririšau“ – tik po sėkmingo
  įrankio. #150 B (agentas prabyla tylos metu, K9) – atskira užduotis, brief'as perduotas.
- Patikra po kiekvieno pasakyto pataisymo (#154), tik dėl fakto, kurį pataisymas keičia (`changes`).
- Tiltas – du klausimai (#144): turėjimas tik faktas, tada sutikimas; „galo?“ nėra „galiu“.
- Kita rozetė – savas žingsnis (#155); visos žingsnių frazės baigiasi klausimu (testas saugo).
- Giedriaus (`…095905…`) ir Aldonos (`…100957…`) eigos atkartotos `tests/diagnosis/test_t39_step_cycle.py`.
- `/code-review high`: 6 svarbūs radiniai, visi pataisyti atskirais commit'ais su testais.
  Testai: 4606 praėjo, 0 nepraėjo; `ruff check` / `format --check` švarūs.
- Andrius pritarė: `plan_redecide_max` 5, nutrauktas ėjimas nesako parašytų žodžių, nauji
  supratimo aprašai (`PROMPTAI.md`).
- Eval (Andrius, pagrindinis checkout, šakos kodas 930a159, 2026-12-22): `--suite smoke` –
  10/10 scenarijų, 60/60 patikrų, tarp jų miręs routeris (`S4_dead_router_bridge`), pakibęs
  routeris (`D8_router_hung`) ir Wi-Fi (`S9_client_side_phone_wifi`).
- Sujungta PR #229 (be eval rezultato commit'o – jis push'intas po merge, įrašytas retro šakoje).
  Retro 2026-12-22.
- Liko (atskiros užduotys): K9; `detect_reach("iki galo")` = taip; `device_registered` po
  pririšimo lieka „foreign“; raktažodžių skaitytuvas „Turiu, bet nenoriu“ / „Tik telefoną turiu“
  → `has_computer=yes`.
