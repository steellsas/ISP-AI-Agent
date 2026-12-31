# T50 – Agentas reaguoja į viską, ką klientas pasakė

**Būsena:** retro · **Šaka:** `claude/react-to-all-t50-a5847b` · **Sprendimai:** D-14, D-30, D-32 · **Sutartis:** 2.1 QUESTION ir OTHER_ANSWER

## Tikslas
Kai klientas atsako ir kartu klausia, prašo ar pasako ką nors ne laiku, agentas sureaguoja į kiekvieną dalį ir grįžta prie savo klausimo.

## Kodėl
Nuo T45 agentas perskaito visas sakinio dalis, bet ne visas panaudoja: prašymas ignoruojamas, numeris dingsta, į klausimą neatsakoma.

```
klientas pasako kelis dalykus
   → atsakymas užrašomas → į klausimą ar prašymą trumpai atsakoma → kitas žingsnis
```

## Daroma
**1. Viena tvarka mišriam sakiniui:** atsakymas užrašomas → į klausimą ar prašymą atsakoma trumpai → kitas žingsnis. Klausimas neištrina atsakymo.

**2. Situacijos**

| Klientas sako | Agentas dabar | Agentas bus |
|---|---|---|
| „Matau. Ką daryt?“ (#169) | sugalvoja nurodymą | užrašo „matau“ ir pasako tikrą kitą žingsnį |
| „Jau perkroviau“ (#161) | liepia daryti iš naujo | patikrina liniją; jei nematyti, pasako ir paklausia |
| „Atėjau, ką man daryti?“ (#163) | baigia pokalbį | grįžta į sustotą žingsnį |
| „Sujunkit su žmogumi“ (#173) | nereaguoja | „Sujungti negaliu, bet galiu užregistruoti, kad kolega jums paskambintų.“ |
| „Tu robotas?“ (#179) | neatsako | „Taip, esu dirbtinis intelektas“ ir grįžta prie klausimo |
| „Persikrausčiau, nuo tada neveikia“ (#178) | „Aš apie tai nežinau“ | patvirtina, įrašo į tiketą ir istoriją |
| „Skambinkite kitu numeriu“ vidury taisymo | pamiršta | įsimena, registruodamas perklausia: „Užrašiau … — ar teisingai?“ |
| „Bet kada“ į klausimą apie numerį (#185) | klausia to paties | užrašo laiką ir perklausia tik numerio |
| „Užregistruokit meistrą“, kol gedimas nenustatytas (#191) | laiko neaiškiu atsakymu | išgirsta ir pasiūlo pasirinkti: tęsti ar registruoti |
| du neaiškūs atsakymai dėl numerio | tyliai ima skambinančio numerį | pasako numerį, kuriuo skambins, ir paklausia, ar tinka |

**3. Prašymas žmogaus ar registruoti:** pirmą kartą atsakoma ir siūloma pasirinkti (tęsti ar registruoti); pakartojus registruojama su `zmogaus_prasymas`. Neatpažintam klientui paaiškinama, kam reikia adreso; nepasakius lieka įrašas peržiūrai, be tiketo (D-14).

**4. Ne laiku pasakyti faktai** panaudojami savo eilėje, to paties neklausiama; po pataisymo galioja naujausia reikšmė. „Neturiu kito laido“, „daugiau neturiu“ ne į klausimą apie įrenginius nebevirsta „neveikia vienintelis įrenginys“ (T53 „Liko“).

**5. Grįžtama T53 tvarka:** po reakcijos užduodamas tas klausimas, kurio eilė, ir tas pats klausimas nenuskamba du kartus.

## Nedaroma
Tikslinimo laiptų keitimas (T48); prieštaravimai, lėtas internetas (ir #178 lėtumas), „Net net dega“ (T46); „viskas“, laiko ir kalbos smulkmenos, #183, #187–#189, #192, „kur santinėle“, trys T51 netaisyti radiniai (T47); istorijos naudojimas (B9); prompt'ai; `case_rule.py` skaidymas; balso kelias `app/pipecat_call.py`.

## Atlikta, kai
- [x] frazės patvirtintos lentelėje prieš kodą;
- [x] kiekviena situacija turi testą atskiram ir mišriam sakiniui bei ėjimui po jo, taip pat „palaukit“, atsisveikinimui ir padėtam rageliui;
- [x] įsimintas numeris ir faktai išvalomi kiekviename išėjime: pakeitus adresą (ir antrą kartą, ir grįžus prie to paties, ir kai atsakymas tame pačiame sakinyje), o po „išspręsta“ vėl atidarytame skambutyje neregistruojama su sena reikšme;
- [x] išvardyta ir ištestuota, kas nėra kontaktinis numeris: butas, sutartis, laikas, data;
- [x] T43 ėjimų pakartojime nė vienas prašymas nelieka be reakcijos, klaidingų veiksmų 0;
- [x] eval ne blogesnis nei `develop` (T53: 56/56 ant `80b310d`); testai, `ruff`, `/code-review high`;
- [x] sutarties 2.1 QUESTION ir OTHER_ANSWER eilutės atnaujintos.

**Andriaus dalis:** patvirtinti planą ir frazes, leisti eval (~0,10 USD už kartą), 2 skambučiai (Paulius ir Mantas, scenarijai `docs/testing/T43_VAIDMENU_KORTELES.md`) – perkelti į balso ratą (Andrius, 2026-12-31).

## Sprendimai eigoje

**Andrius (2026-12-31).** Vienas PR. Paprašius žmogaus ar meistro agentas paklausia kodėl ir pasako, kad žmogus paskambins artimiausią darbo dieną. Meistro registravimas bus tikslinamas atskira užduotimi.

**E1. Priedai išimami iš sakinio prieš skaitymą.** Klausimas, prašymas, numeris ar kraustymasis – atskira sakinio dalis (`understanding/aside.py`). Ji išimama suvokimo pradžioje, todėl atsakymą skaito tie patys skaitytuvai, lyg nieko daugiau nebūtų pasakyta. Istorijoje lieka visas sakinys. Ėjimas, kuriame buvo tik priedas, ribų nenaudoja.

**E2. „Ką daryt?“** viena ar po „nesupratau“ eina senu keliu (paaiškinamas žingsnis).

**E3. Prašymas žmogaus.** Skaičiuojamas per visą skambutį: antras registruojamas iškart. „Nerasta“ pabaiga tik kai pakartotame prašyme nieko daugiau nepasakyta. Po žinios lieka jos pačios pasiūlymas. Kol klausiama vardo ar sutarties savininko, sakoma tik „Sujungti su žmogumi negaliu.“ ir tas pats klausimas.

**E4. Meistras.** „Kam jo reikia?“ klausiama, kai gedimas nenustatytas arba dar yra ką daryti telefonu, pasiūlymo nebuvo ir priežastis nepasakyta. Pakartojus registruojama (`klientas_praso`), laikinas internetas nebesiūlomas.

**E5. „Jau perkroviau“.** Žodžiai, linijos įrodymas ir frazė yra modulyje `reboot.yaml` (`claimed`, `witness`, `unseen`), kode gedimo ar modulio vardo nėra. Po mūsų nurodymo pasakytas paprastas „Perkroviau“ eina senu keliu. Tvirtinant toliau tikete rašoma „Klientas tvirtina, kad jau perkrovė, bet linijoje perkrovimo nematyti.“

**E6. „Ne, negaliu“ prie „Ar galite prieiti?“** dabar klausia, kada galės: anksčiau agentas liepdavo traukti laidą.

**E7. Numeris ir laikas.** Numeriu laikoma tik lietuviško telefono forma su skambinimo žodžiu. Data nebelaikoma numeriu ir numerio klausime. Tik laikas ar „kitu numeriu“ atsakymo ribos nenaudoja. Po dviejų neaiškių pasakomas skambinančio numeris; dar du neaiškūs → registruojama juo.

**E8. Kraustymasis** užrašomas tik kai skambinama dėl gedimo; kitaip tai prašymas (6.7). „Tai vienintelis“ ne laiku ir toliau reiškia vienintelį įrenginį; „neturiu kito“, „daugiau neturiu“, „tik vienas“ – tik kai toje dalyje įvardytas įrenginys (`needs.*.passing_with` kortelėje).

**E9. T43 pakartojimas** (`run.py --replay` duomenys, 70 ėjimų × 3, be modelio): klaidingų veiksmų 0, kaip ir prieš T50. Jis parodė neišgirstus „Kadaryt.“, „dariau per kovimų“ ir „ar registruojate, kad persikraustyti žadu“ – pridėta su testais.

**E10. Po peržiūros.** Prašymas žmogaus, pasakytas dar neatpažinus kliento, skaičiuojamas kaip pirmas. Pasakyta priežastis rašoma į bet kurį tiketą, o po „Tęsiam“ registracija iš naujo nesiūloma. Laikas, kurį agentas užsirašė, lieka ir peržiūros tikete, nors jo ten neklausiama. Pirmiau pasakyta gedimo priežastis („po audros“) lieka, o persikraustymas rašomas šalia jos. „Esu prie…“, „grįžau į…“ reiškia „prie įrenginio“ tik tada, kai įvardytas pats įrenginys arba jokia vieta. Kai linija vėliau parodo perkrovimą, tiketas jo nebeneigia.

## Rezultatas
**Commit'ai:** `1bc3f28` užduotis, `87a02aa`, `8106d97`, `e21802b`, `fd2d034`, `c242980`, `487f126` kodas ir testai, `ce3fac6` dokumentai, `ca2c880` peržiūros radiniai.
Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...claude/react-to-all-t50-a5847b

Sujungta: PR #253 (`e73d053`).

| Kas | Rezultatas | Kodas |
|---|---|---|
| Pilnas eval | **56/56**, 323/323 patikros | `ca2c880` |
| Testai, ruff | 6563 praeina, žalias | `ca2c880` |
| `/code-review high` | 21 radinys, visi ištaisyti | `ca2c880` |
| T43 ėjimų pakartojimas (210, be modelio) | klaidingų veiksmų 0 | `ca2c880` |

Po `ca2c880` keisti tik dokumentai.

**Gyvai neskambinta.** Pauliaus ir Manto skambučiai Andriaus sprendimu (2026-12-31) perkelti į balso ratą. Eval balso kelio nepaleidžia, todėl balsu T50 elgesys nepatikrintas.

## Liko
**Balso rate patikrinti gyvai**
- Paulius: „Jau perkroviau“ neperkrovus → agentas pasako, kad linijoje perkrovimo nemato; „Palaukit, einu prie dėžutės“, tyla, „Atėjau“ → tęsiamas tas pats žingsnis; „Matau. Ką daryt?“ → kitas žingsnis.
- Mantas: „Junkit su žmogumi, su robotu nekalbėsiu“ → „kodėl“ neklausiama, siūloma tęsti ar registruoti; „Man reikia dabar, ne rytoj“ → neregistruojama be jo pasirinkimo.
- T53 likutis: „Ar turite kompiuterį?“ → „Ne, neturiu“, tikete neturi būti „vienintelis įrenginys“.

**Atskira užduotis:** meistro registravimo tikslinimas (Andrius, 2026-12-31).
