# T37 – Demo skambučių ratas (6 skambučiai)
Būsena: retro · Šaka: claude/demo-call-round-435499 · ROADMAP: E8 (gyvas ratas po T31–T36)

## Tikslas
Šeši balso skambučiai, kurie tinka ir demo, ir patikrai: kaip agentas supranta, ką sako klientas, kaip identifikuoja, kaip analizuoja ir kaip sprendžia. Po rato kiekvienas skambutis išanalizuojamas atskirai kartu su Andriumi ir nusprendžiama, ką tobulinti.

## Skambučiai (klientai iš `docs/demo/DEMO_SCENARIJAI.md`; numerius ir būsenas patikrink DB)
| # | Skambutis | Klientas | Ką parodo | Baigtis |
|---|---|---|---|---|
| D1 | Skola | Tomas, Tilžės g. 60-3 | suma ir mėnesiai iš faktų (spalis, lapkritis); būtinai paklausti „O kiek tiksliai?“ ir „Kada paskutinį kartą mokėjau?“; „jau sumokėjau“ | žinia, be tiketo |
| D2 | Masinis gedimas | Rasa, Dainų g. 5-5 | apie avariją nesako, kol adresas nepatvirtintas; ETA; „kada sutvarkysit?“ | žinia, be tiketo |
| D3 | Pakibęs routeris | Paulius, Vilniaus g. 33-2 | „patikrinau liniją, srauto nėra, panašu, kad pakibęs“ → perkrovimas (dashboard „🔄 Routeris“) → patvirtinimas žodžiu ir telemetrija | išspręsta |
| D4 | Miręs routeris | Giedrius, Vilniaus g. 29 | maitinimo patikra → „tai nepadėjo, vadinasi…“ → laikinas tiltas per kompiuterį → suvestinė prieš tiketą | tiketas |
| D5 | WiFi (tik telefone) | Aldona, Ginkūnai, Žeimių g. 12-6 | kryžminis klausimas → WiFi žingsniai pagal instrukciją → „Ar tikrai baigti?“ ir „gedimo nebėra“ (S9c) | išspręsta |
| D6 | Nežinomas numeris + linija nutrūkusi | Vilma, S. Dariaus ir S. Girėno g. 25-45, skambina iš numerio, kurio nėra DB | identifikacija pagal adresą ir vardą, kabelio patikra, sąžiningas tiketas su pasakojimu „patikrinome…, meistras…“ | tiketas |

## Eiga
1. Paruošk `isp-customer-service/docs/testing/GYVI_SKAMBUCIAI_DEMO.md` (formatas kaip `GYVI_SKAMBUCIAI_T21_T26.md`):
   - „Prieš skambinant“: serveris, balso botas, ♻ DB (demo DB su šiandienos skolos datomis, `KAIP_TIKRINTI_IR_TAISYTI.md` §8a), Ctrl+F5;
   - suvestinės lentelė;
   - kiekvienam skambučiui pilnas scenarijus ėjimas po ėjimo: **Tu sakai** → **Agentas turi** (pažymėk fazę: supratimas / identifikacija / analizė / sprendimas) → **Nepavyko, jei**; ką daryti dashboard'e; viena šaka „jei nori pabandyti kitaip“. Scenarijus turi tikti vienam bandomajam skambučiui ir demo.
   Scenarijus sutikrink su kodu ir DB (kortelės, frazės, klientų būsenos), kad „Agentas turi“ atitiktų dabartinį `develop`, o ne seną dokumentą. Parodyk dokumentą Andriui ir LAUK pritarimo.
2. Andrius skambina ir praneša skambučių ID bei ✓/✗.
3. Kiekvienam skambučiui paruošk analizės kortelę iš trace (`call_timeline.jsonl`, agento trace):
   - pokalbis: kliento ir agento ėjimai su delsa (`asr.end → agent_start`);
   - 4 fazės: kaip suprato (AnswerKind, skaitytuvas), kaip identifikavo, kokią kortelę rinkosi ir kodėl, kaip sprendė (taisyklė su priežastimi);
   - kas gerai (verta rodyti demo);
   - kur galėjo būti geriau (tavo pastebėjimai) + vieta Andriaus pastaboms;
   - sprendimas kiekvienam pastebėjimui: klaida / sutarties keitimas / promptas / frazė / palikti.
   **Pateik po vieną kortelę ir lauk Andriaus pastabų, tik tada eik prie kitos.**
4. Pabaigoje: sprendimai sugrupuoti į pasiūlytas užduotis su rekomendacija ir eile (į sąrašą įtraukti ir trumpesnės skolos žinios idėją); radiniai į `docs/demo/DERINIMO_RADINIAI.md` (su skambučio ID) ir `docs/design/POKALBIO_SUTARTIS.md` §7; trumpa „kaip veikia“ santrauka kiekvienam skambučiui demo pristatymui; rekomendacija, ar reikia daugiau skambučių ir ar eilė „fazių rėmas → N3 → N4b“ lieka.

## Nedaroma
Kodo, promptų, eval ir frazių pakeitimai (radiniai tampa užduotimis).

## Atlikta, kai
- [x] 6 scenarijai dokumente, patvirtinti Andriaus;
- [x] kiekvienas atliktas skambutis: ID, baigtis, analizė bendroje lentelėje, aptarta su Andriumi (D6 nutrūko po vardo dėl Groq limito);
- [x] radiniai ir sprendimai užrašyti, pasiūlytos užduotys su eile;
- [x] testai / ruff nekeisti (kodas neliečiamas).

## Sprendimai eigoje
- 2026-12-18 · Andrius patvirtino planą: dokumentas → pritarimas → skambučiai → analizės kortelės po vieną → radiniai ir užduotys.
- 2026-12-18 · Andrius patvirtino scenarijus D1–D6 (`docs/testing/GYVI_SKAMBUCIAI_DEMO.md`); skambina iš pagrindinio checkout'o (`develop` `8bffaed`).
- 2026-12-21 · Andriaus prašymu skambučiai analizuojami kartu, vienu radinių sąrašu (P1–P25, `GYVI_SKAMBUCIAI_DEMO.md`), ne po vieną kortelę.
- 2026-12-21 · Andriaus pastebėjimai: vesti klientą mažais žingsneliais; prieš klausimus pasakyti, kas patikrinta ir ką manome; reaguoti į kliento veiksmą linijoje, ne kartoti; tarpai, pertraukimai ir delsa; laukimo garsas – daug vėliau.
- 2026-12-21 · Andrius: D6 identifikacijai užtenka, gatvės – vėliau atskirai; Groq limitą planuoja didinti; toliau – bendra visų trijų etapų peržiūra ir taisymų planas (`docs/testing/T37_TAISYMU_PLANAS.md`).
- 2026-12-21 · Andrius patvirtino planą ir S1–S5: eilė T38 → T41; vardo sutapimas be „Ar teisingai?“; agentas gali prabilti pirmas žingsnio metu; „ar kitame įrenginyje veikia?“ iškart; trumpa skolos žinia. Sutartyje – K8–K12.

## Rezultatas
- 7 skambučiai (D1–D6, D4 pakartotas), 27 radiniai: `docs/demo/DERINIMO_RADINIAI.md` #133–#159, sutarties §7.
- Užduotys T38–T41 (`planuojama`), eilė ROADMAP E8; „kaip veikia“ santrauka – `GYVI_SKAMBUCIAI_DEMO.md`.
- Daugiau skambučių prieš T38 nereikia. Kitas gyvas ratas po T41; jame ir kabelio kelias (Vilma), kuris liko neišbandytas.
- Eilė „fazių rėmas → N3 → N4b“ lieka, prieš ją – T38–T41.
- Kodas, promptai, eval ir frazės nekeisti.
- Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...claude/demo-call-round-435499
- Sujungta PR #222. Retro 2026-12-22 (bendra su T38 ir T41): pamokos `docs/lessons.md`.
