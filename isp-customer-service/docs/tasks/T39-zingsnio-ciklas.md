# T39 – Žingsnio ciklas: agentas laukia, mato ir tikrina
Būsena: vykdoma · Šaka: claude/step-cycle-9cf0e6 · Sutarties eilutė: 6.4, K9, 2.1, 2.3.9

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
  Kiekvienas – variklio ėjimas be LLM. **Reikia Andriaus patvirtinimo.**
- **„Pririšau“ sakoma tik po sėkmingo įrankio** (`turn.tool_ok`) ir kai linijoje eina srautas.
  Su nepavykusiu `update_mac` (`success: false`) agentas būtų pasakęs „pririšau“, nes
  `_action_ran` skaičiuoja iškvietimus, ne sėkmę.
- **Nutrauktas ėjimas nesako ir parašytų žodžių** (`execute/say.py`). Modelio kelias tai jau darė,
  parašytų žodžių kelias – ne (senesnė spraga). T39 ją išryškino, nes „palaukit“ dabar gauna
  parašytą frazę. Atskiras commit'as. **Reikia Andriaus patvirtinimo.**
- `test_steps` „Palaukite“ perkrovimo žingsnyje: laukiama `case.wait_doing` vietoj `case.reboot`
  (sutarties 6.4 elgesys).

## Rezultatas
