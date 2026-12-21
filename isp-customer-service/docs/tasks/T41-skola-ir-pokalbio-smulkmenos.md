# T41 – Skola ir pokalbio smulkmenos
Būsena: vykdoma · Šaka: claude/debt-and-small-talk-07788e · Sutarties eilutė: K8, K11, 2.1, 3.2, 6.8

## Tikslas
Skolos ginčas aiškus ir pilnai užrašytas, o įprastame pokalbyje mažiau nereikalingų ėjimų.

## Kodėl
Radiniai #133, #134, #136, #137, #140, #141, #142, #143, #158. Priežastys ir skambučių ID: [GYVI_SKAMBUCIAI_DEMO.md](../testing/GYVI_SKAMBUCIAI_DEMO.md); planas ir eilė: [T37_TAISYMU_PLANAS.md](../testing/T37_TAISYMU_PLANAS.md).

## Apimtis
**Daroma**
1. Skola: žinia trumpa (K11); ginče po vieną klausimą – kada, kiek, kaip; pabaigoje perskaitymas atgal; pataisymas
   mišriame ėjime („Ne, 49… Taip, registruoti“) įrašomas (#133, #134).
2. Vardas, tiksliai sutampantis su savininku, nebetikslinamas (K8, #136). Turi likti atmetama: „Roma“ ≠ „Tomas“,
   „Darasa“ ≠ „Rasa“; savininko vardas nesakomas (#78).
3. Po „taip“ į adreso pasiūlymą adresas nekartojamas (#137).
4. „25, 45“: neradus namo 2545, tikrinama, ar registre yra 25-45, ir klausiama „Ar 25 namas, 45 butas?“ (#158).
5. Prašymas atsiųsti meistrą po avarijos žinios gauna atsakymą (#140).
6. „Bet kada?“ į laiko klausimą – reikšmė (#142); „Ar dar kuo?“ vieną kartą (#143).
7. Modelio kalbos klaidos: žinios priminimas ir laiko atsakymas – variklio frazėmis (#141).

**Nedaroma:** gatvių atpažinimas (atskiras ratas vėliau), sutikimo klausimas register keliuose.

Galima daryti lygiagrečiai su T38.

## Atlikta, kai
- [ ] Tomo ginčo tikete yra data, suma ir būdas (testas pagal `…143035…`);
- [ ] identifikacija su žinomu numeriu ir savininko vardu bent ėjimu trumpesnė;
- [ ] naujų skolos klausimų atsakymų rūšys ištestuotos (ISP CLAUDE.md);
- [ ] testai žali (`uv run pytest`), ruff švarus;
- [ ] eval: skola, masinis gedimas, `I*` identifikacija – leidžia Andrius;
- [ ] ARCHITECTURE.md, sutarties „[trūksta]“ žymos ir radinių būsenos atnaujintos tame pačiame PR.

## Sprendimai eigoje
Andrius patvirtino planą su visais keturiais siūlymais (2026-12-21):
- **P1.** Suma ir paskutinis mokėjimas ginčo pasiūlyme nesakomi, kol klientas nepaklausė (K11).
- **P2.** Atskiro „Ar teisingai – 49 €?“ nebėra: klausiama po vieną dalį, viską patvirtina perskaitymas pabaigoje.
- **P3.** Prašymas atsiųsti meistrą po žinios: pirmą kartą paaiškinama, kodėl nereikia, antrą – registracijos pasiūlymas.
- **P4.** Mokėjimo mėnuo be dienos yra pakankamas atsakymas į „Kada mokėjote?“.

Įgyvendinant paaiškėjo:
- Adresas įrašomas tik klientui pasakius „taip“, todėl frazė `echo_address` pašalinta visai.
- Vardas, pasakytas dar prieš klausimą „koks jūsų vardas?“, ir toliau tikslinamas: tame ėjime rezultato dar nėra.
- „kiek ne mokėjau?“ (ASR perskirtas žodis) skaitoma kaip klausimas apie sumą: modelis sumos nebemato, todėl atsakyti turi variklis.

## Rezultatas
