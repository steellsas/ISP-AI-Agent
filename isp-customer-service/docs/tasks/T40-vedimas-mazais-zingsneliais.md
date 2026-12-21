# T40 – Vedimas mažais žingsneliais ir aiški išvada
Būsena: planuojama · Šaka: feat/small-step-guidance · Sutarties eilutė: K10, K12, 2.5, 6.5

## Tikslas
Klientas pirma išgirsta, ką radome, o tada gauna po vieną paprastą veiksmą.

## Kodėl
Andriaus pastebėjimas: agentas skuba, daug pasako vienu metu, klientas nespėja. Radiniai #138, #145, #147, #148, #149, #153. Priežastys ir skambučių ID: [GYVI_SKAMBUCIAI_DEMO.md](../testing/GYVI_SKAMBUCIAI_DEMO.md); planas ir eilė: [T37_TAISYMU_PLANAS.md](../testing/T37_TAISYMU_PLANAS.md).

## Apimtis
**Daroma**
1. Telefono, kompiuterio ir routerio nurodymai (`equipment`, `modules`) suskaidyti: vienas veiksmas + vienas klausimas (K12, #147).
2. Išvada „ką patikrinau + ką manau“ prieš pirmą klausimą sakoma visada: variklio žodžiai arba `required` patikra,
   o ne vien nurodymas modeliui; išspręsti prieštaraujančius nurodymus modelio kortelėje (#148, #138).
3. „Ar kitame įrenginyje internetas veikia?“ iškart po įrenginio; atsakymas keičia kelią: veikia → įrenginys,
   neveikia → routeris (K10, #149).
4. Miręs routeris: „ar dega bent viena lemputė?“ (#145). Po tilto linijoje sakomas tikras įrenginys (#153).

**Nedaroma:** žingsnio ciklo logika (T39), nauji gedimai ir kortelės.

**Prieš tai:** T39 sujungta, nes liečiamos tos pačios vietos. Naujas frazes ir promptų pakeitimus Andrius tvirtina prieš
įrašant; promptai – į `docs/review/PROMPTAI.md`.

## Atlikta, kai
- [ ] testas: nė vienas vedimo nurodymas neturi dviejų veiksmų;
- [ ] „telefone neveikia“ eina pagal siūlomą dialogą radinių dokumente;
- [ ] K10 klausimo atsakymų rūšys išvardytos ir ištestuotos kartu su ėjimu po jų (ISP CLAUDE.md);
- [ ] testai žali (`uv run pytest`), ruff švarus;
- [ ] eval: Wi-Fi ir miręs routeris scenarijai – leidžia Andrius;
- [ ] ARCHITECTURE.md, sutarties „[trūksta]“ žymos ir radinių būsenos atnaujintos tame pačiame PR.

## Sprendimai eigoje

## Rezultatas
