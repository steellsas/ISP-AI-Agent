# T41 – Skola ir pokalbio smulkmenos
Būsena: retro · Šaka: claude/debt-and-small-talk-07788e · Sutarties eilutė: K8, K11, 2.1, 3.2, 6.8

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
- [x] Tomo ginčo tikete yra data, suma ir būdas (testas pagal `…143035…`);
- [x] identifikacija su žinomu numeriu ir savininko vardu bent ėjimu trumpesnė;
- [x] naujų skolos klausimų atsakymų rūšys ištestuotos (ISP CLAUDE.md);
- [x] testai žali (`uv run pytest`), ruff švarus;
- [x] eval: skola, masinis gedimas, `I*` identifikacija – leidžia Andrius;
- [x] ARCHITECTURE.md, sutarties „[trūksta]“ žymos ir radinių būsenos atnaujintos tame pačiame PR.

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

- Skola: ginčo detalės klausiamos po vieną (kada, kiek, kaip); suma ir paskutinis mokėjimas sakomi tik paklausus, ir tada juos sako variklis, ne modelis (K11).
- Identifikacija: tikslus savininko vardas nebetikslinamas (K8); patvirtintas adresas nekartojamas; „25, 45“ išbandomas kaip namas ir butas.
- Po žinios variklis atsako į prašymą atsiųsti meistrą ir klausimą „kada sutvarkysit?“; „Bet kada?“ yra atsakymas; neaiškus „ne“ į „Ar dar kuo galiu padėti?“ užbaigia pokalbį.
- `/code-review high` rado 11 klaidų, visos pataisytos atskirais commit'ais su testais.
- Testai žali, išskyrus `test_each_task_has_one_row` (T36 README įrašyta dukart, taip jau `develop`).
- Eval (Andrius, 2026-12-22, kodas `e58a9b2`, visas rinkinys): 315/315 patikrų, netikėtų scenarijų klaidų 0.
- Sujungta PR #223. Šis rezultato commit'as push'intas po merge ir į `develop` atkeltas retro šakoje. Retro 2026-12-22 (bendra su T37 ir T38).
- Liko (peržiūros radiniai, buvę ir prieš T41): „Nesutinku“ skaitoma kaip sutikimas registruoti (`consent_yes` randa „sutinku“ žodžio viduje); „Tomo žmona“ laikoma vardu „Tomo“.
