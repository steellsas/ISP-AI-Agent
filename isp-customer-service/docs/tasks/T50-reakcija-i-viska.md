# T50 – Agentas reaguoja į viską, ką klientas pasakė

**Būsena:** vykdoma · **Šaka:** `claude/react-to-all-t50-a5847b` · **Sprendimai:** D-14, D-30, D-32 · **Sutartis:** 2.1 QUESTION ir OTHER_ANSWER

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
- [ ] frazės patvirtintos lentelėje prieš kodą;
- [ ] kiekviena situacija turi testą atskiram ir mišriam sakiniui bei ėjimui po jo, taip pat „palaukit“, atsisveikinimui ir padėtam rageliui;
- [ ] įsimintas numeris ir faktai išvalomi kiekviename išėjime: pakeitus adresą (ir antrą kartą, ir grįžus prie to paties, ir kai atsakymas tame pačiame sakinyje), o po „išspręsta“ vėl atidarytame skambutyje neregistruojama su sena reikšme;
- [ ] išvardyta ir ištestuota, kas nėra kontaktinis numeris: butas, sutartis, laikas, data;
- [ ] T43 ėjimų pakartojime nė vienas prašymas nelieka be reakcijos, klaidingų veiksmų 0;
- [ ] eval ne blogesnis nei `develop` (T53: 56/56 ant `80b310d`); testai, `ruff`, `/code-review high`;
- [ ] sutarties 2.1 QUESTION ir OTHER_ANSWER eilutės atnaujintos.

**Andriaus dalis:** patvirtinti planą ir frazes, leisti eval (~0,10 USD už kartą), 2 skambučiai (Paulius ir Mantas, scenarijai `docs/testing/T43_VAIDMENU_KORTELES.md`).
