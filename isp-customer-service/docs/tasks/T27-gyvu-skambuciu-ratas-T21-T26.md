# T27 – Gyvų skambučių ratas po T21–T26

**Būsena:** vykdoma · **Šaka:** `claude/live-round-t21-t26-089d43` · **ROADMAP:** Stage 2 (E7)

## Tikslas
Gyvai (balsu) patikrinti, ką T21–T26 pakeitė agento elgesyje, ir surinkti radinius tolesniems sprendimams: balso užduotis ar N3, ir medžiaga „kaip agentas turi bendrauti“ aprašui.

## Kodėl
Gyvai netikrinta nuo T19. Per sluoksnį perėjo identifikacija, laisvi ėjimai, problemos vartai, skolos dialogas ir uždarymas. Eval 162/162, bet teksto testai nemato balso: ASR klaidų, pertraukimų, delsos, dvigubo teksto.

## Eiga
1. Sesija paruošia `docs/testing/GYVI_SKAMBUCIAI_T21_T26.md` pagal `GYVI_SKAMBUCIAI_T06_T07.md` formatą: „Prieš skambinant“ (serveris, ♻ DB, VAD), suvestinės lentelė, kiekvienam scenarijui **Tu** / **Agentas turi** / **Nepavyko, jei**, klientas ir telefono numeris iš DB (patikrink DB ir seed'us, kad scenarijus tikrai pasiekiamas – pvz. kliento skola S4), režimas (naršyklė / telefonas).
2. Andrius skambina ir įrašo skambučio ID bei ✓/✗.
3. Sesija išanalizuoja kiekvieno skambučio trace (`call_timeline.jsonl` ir agento trace): kas nutiko, kodėl, kurioje vietoje (taisyklė, skaitytuvas, AnswerKind). Radiniai – į `docs/demo/DERINIMO_RADINIAI.md` su skambučio ID.
4. Sesija pasiūlo tolesnes užduotis su rekomendacija. Kodo netaiso.

## Scenarijai (sesija sukonkretina, gali papildyti)
| # | Ką tikrinam | Iš kur |
|---|---|---|
| S1 | Identifikacija: diktuojamas numeris / adresas („Dainų 5 5“), raidžių diktavimas neprašius | T21, T24 |
| S2 | Vardo patikslinimas: „Ne, mano vardas Jonas, internetas neveikia“; pataisymas su „ačiū, viso gero“ | T22, T26 |
| S3 | Problemos vartai: neaiški problema → spėjimas → „ne“ → tikroji; pasisveikinimo ciklas | T24, T25 |
| S4 | Skolos dialogas: „jau sumokėjau“, „registruokite“, klausimas į pasiūlymą, suma, prašymas perduoti žmogui | T26 |
| S5 | Po žinios: „Nebenoriu kalbėti“ (uždaro), „taip“ į „ar dar kuo padėti?“ | T26 |
| S6 | Uždarymas: atsisveikinimas proceso viduryje, „Ar tikrai baigti?“, „Nebenoriu“ registracijos pasiūlymui | T23, T26 (D1) |
| S7 | Rezultatas su klausimu („Veikia, o kodėl taip buvo?“) – Case pasilieka ėjimą | T23 (S4b) |
| S8 | Žinoma spraga B: „O kodėl taip yra?“ į skolos pasiūlymą – ar registruoja bilietą | T26 atidėta |
| S9 | Balsas: tekstas nepasakomas du kartus, nėra ~5,5 s delsos, R5 – stebima visuose skambučiuose | balso skola |

Eilė: S4 → S6 → S2 → S1 → S3 → S5 → S7 → S8; jei laiko mažai – būtini S4, S6, S2.

## Nedaroma
Kodo, promptų, eval keitimai; taisymai (radiniai tampa užduotimis); „kaip agentas turi bendrauti“ aprašas (kita užduotis – T27 tik surenka medžiagą: tikras frazes ir agento atsakymus).

## Atlikta, kai
- [ ] skambučių sąrašas `docs/testing/` su realiais klientais / numeriais iš DB
- [ ] kiekvienas atliktas scenarijus – skambučio ID, ✓/✗, trace išvada
- [ ] radiniai `DERINIMO_RADINIAI.md`, kiekvienam pasiūlyta užduotis ar sprendimas
- [ ] rekomendacija: balso užduotis, N3 ar abu – ir eilė
- [ ] testai / ruff nekeisti (kodo neliečiama)

## Sprendimai eigoje
- 2026-12-10 · Andrius patvirtino skambučių planą (S1–S9 sukonkretinti į 14 skambučių,
  klientai iš `database/isp_database.db`). Šaka – worktree šaka `claude/live-round-t21-t26-089d43`
  (kaip T22–T26), ne `docs/live-round-T21-T26`.
- 2026-12-10 · Pirmi 8 skambučiai (`…115130…0001` – `…133426…0008`, visi telefono linija), radiniai
  #111–#120. Andrius renkasi kryptį A ir nustato pokalbio eilę:
  1. **Pirma – pirminė priežastis:** kas neveikia (internetas, televizija, telefonija ar kita) turi būti
     aiškiai suprasta prieš identifikaciją; neaiškiai pasakyta – patikslinti, ne spėti iš „neveikia“.
  2. **Tada identifikacija iki galo:** adresas → vardas (+ savininkas). Vardas yra identifikacijos dalis;
     rezultatas ir diagnozė – tik pasibaigus identifikacijai.
  3. **Po identifikacijos agentas reaguoja į kontekstą ir neskuba su veiksmais** (problemos pokytis
     pokalbio viduryje, prašymas žmogaus – ne pažadas be tiketo).
- 2026-12-10 · Andrius patvirtino patarėjo planą: likę skambučiai S6a, S6b, S5a, S7, S8 – ant dabartinio
  `develop`; **S2a, S1b, S3b atidedami** gyvam pakartojimui po T28/T29 (juos keičia T28 eilė). T28 ir
  T29 sesijas paleidžia patarėjas, ne ši sesija.

## Rezultatas
(commit'ai, compare URL, kas liko)
