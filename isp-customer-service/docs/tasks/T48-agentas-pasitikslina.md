# T48 – Agentas pasitikslina, o ne spėja

**Būsena:** retro · **Šaka:** `claude/clarify-dialogue-t48-2ae6a9` · **Sprendimai:** D-30, D-31, D-32

## Tikslas
Kai atsakymas neaiškus, agentas primena, ką klientas sakė, ir tikslinasi kitaip nei prieš tai. Pokalbis lieka dialogas ir grįžta prie to, ką reikia išsiaiškinti.

## Kodėl
Agentas dažnai kartoja tą patį klausimą arba pasiduoda; klientas nesupranta, ko iš jo norima, o agentas nepasako, ko nesuprato. T49 eval T3 pokalbyje jis tris kartus iš eilės pasakė „Noriu įsitikinti, kad gerai supratau: kitoje rozetėje lemputės užsidegė — ar teisingai?“, nors klientas kalbėjo apie skambinimo laiką ir numerį. Agentas neturi registruoti vien dėl to, kad nesuprato: jis turi žinoti, kodėl registruoja ir ko nepavyko išsiaiškinti.

## Daroma
0. **Pirmi žingsniai:**
   a) Eval scenarijai `T1`, `T3`, `S4f` atnaujinami: jų surašyti atsakymai nebesutampa su agento klausimais, nes nuo T45 agentas palaukia. Patikros nesilpninamos.
   b) **Vedimas (`case.guide`):** kai dokumento žingsniai baigėsi, o klientas sako „Ne, vis tiek neveikia“, variklis lieka ties vedimu ir modelis sugalvoja žingsnį („Factory Defaults“, klientas prarastų routerio nustatymus). Neigiamas atsakymas po paskutinio žingsnio veda į patikrą arba registraciją; nurodymai tik iš dokumento. Testas ir eval patikra (dabartinė to nepagauna). Aprašyta T49 faile, „Radiniai kitoms sesijoms“.
1. **Tikslinimosi laiptai** visiems gedimo dalies klausimams (pavyzdžiai, galutinius tekstus tvirtina Andrius):
   - ① primena ir tikrina, ar kalbama apie tą patį: „Sakėte, kad veikia. Kalbate apie internetą telefone?“
   - ② duoda pasirinkti: „Puslapiai atsidaro greitai, lėtai ar visai neatsidaro?“
   - ③ pasako, ko nesupranta, ir tikrina kitu būdu: „Dar nesuprantu, ar perkrovimas padėjo. Atidarykite bet kurį puslapį ir pasakykite, ką matote.“
   - ④ pasako priežastį ir perduoda kolegai: „Nepavyko išsiaiškinti, ar… Perduosiu kolegai, jis jums paskambins.“
2. Nauja informacija pradeda skaičiuoti iš naujo; riba galioja tik sukantis ratu. „Palaukit“ ir klausimas nėra neaiškūs atsakymai.
3. Primenama tik tai, ką klientas tikrai pasakė; po pataisymo – naujausia reikšmė.
4. Kiekvienas gedimo klausimas turi visas reakcijas, registruotas `dispatch`; jei kurios trūksta, servisas nepasileidžia (N3 dalis).
5. Radiniai (`docs/demo/DERINIMO_RADINIAI.md`): #160 „galėčiau“ = taip; #164 po pataisymo nelieka senos reikšmės; #166 „niekas nedega“ yra atsakymas; #176 „neturiu to telefono“ yra apie telefoną, ne routerį; #177 „mygtukų nematau“ paaiškinama kitaip.
6. Ištrinti seną skaitymą ir vėliavą `TURN_READING`.
7. **Viena riba vietoj kelių:** neaiškius atsakymus dabar skaičiuoja `step_repeat_max`, `stuck_fix_gives_up`, `held_result_*`, `stall_before_last_chance`; neaiškiems atsakymams juos pakeičia laiptai. Vedimas kliento telefone (`guided_*`) lieka kantresnis, kaip dabar. Jei kuri riba saugo ir ką nors kita, plane parodyk, kas su tuo bus.
8. **④ remiasi T49:** naudojamos priežastys `neaiskus_rezultatas` ir `nesusikalbame` (`knowledge/registracija.yaml`), naujų nekuriama. Vietoj bendro „nepavyko išsiaiškinti visko“ pasakoma, ko konkrečiai nepavyko, ir tai įrašoma į peržiūros tiketą. Meistras, vizitas ar laikas nežadami.
9. **Dėl neaiškumo meistras nesiūlomas:** po neaiškių atsakymų nebeklausiama „meistrą ar pabandome kartu?“; šis klausimas lieka tik tam, kas nenori ar negali tęsti.

## Nedaroma
Kitos reakcijos, įskaitant vidury taisymo pasakytą kitą kontaktinį numerį (T50); prieštaravimai, grįžimas atgal ir lėtas internetas (T46); identifikacijos ir tiketo kontaktų klausimai; „Užregistravau“ nesukūrus tiketo (atskira užduotis); `case_rule.py` skaidymas; prompt'ų derinimas; kiti T49 radiniai.

## Atlikta, kai
- [x] visi ①–④ tekstai patvirtinti lentelėje prieš kodą;
- [x] kiekvienas klausimas turi testus: ①→④, nauja informacija viduryje, „palaukit“, klausimas, atsisveikinimas, padėtas ragelis ir ėjimas po kiekvieno;
- [x] laiptų skaitiklis ir priminimui laikomi žodžiai išvalomi kiekviename išėjime, taip pat perėjus prie kito adreso ir atidarius skambutį iš naujo po „išspręsta“; testas kiekvienam;
- [x] tas pats sakinys nesakomas du kartus iš eilės, nebent klientas paprašo;
- [x] niekas neregistruojama be tikslios priežasties;
- [x] po paskutinio vedimo žingsnio agentas nesugalvoja naujo žingsnio;
- [x] 0 klaidingų veiksmų T43 ėjimuose;
- [ ] pilnas eval ne blogesnis nei `develop`, lyginama su tais pačiais atnaujintais scenarijais (senais: 53/56, krinta T1, T3, S4f) – šaka 56/56, `develop` su atnaujintais scenarijais nematuotas (Andriaus sprendimas);
- [x] senas skaitymas ir vėliava ištrinti; testai, ruff, `/code-review high`; sutarties (`docs/design/POKALBIO_SUTARTIS.md`) 2.1 UNCLEAR eilutė „2 kartus“ pakeista laiptais; ARCHITECTURE.md atnaujinta.

## Andriaus dalis
Patvirtinti planą ir tekstų lentelę, leisti eval (~0,10 USD už pilną), 2 skambučiai.

## Sprendimai eigoje
Planą, ①–④ tekstų lentelę ir S1–S6 Andrius patvirtino 2026-12-30.

- **S1.** T1 ir S4f krinta ir dėl patikrų: T1 draudžia „routerio“, nors jį sako patvirtinta išvada; S4f draudžia „kitą rozetę“, nors tai dabar kortelės žingsnis. T1 vietoj žodžio draudžia žingsnius; S4f reikalauja rozetės rezultato tikete.
- **S2.** Kai nėra ko priminti, laiptai prasideda nuo ②.
- **S3.** Diagnostikos klausimo ④: jei kortelė gali tęsti be atsakymo, tęsiama su prielaida ir įrašoma, ko neišsiaiškinta; registruojama tik tada, kai tęsti nebegalima.
- **S4.** „Lėtai“ į ② yra atsakymas: ne „išspręsta“, o peržiūra `neaiskus_rezultatas` su „veikia, bet lėtai“. T46 šį išėjimą pakeis.
- **S5.** Du PR. Pirmas – 0–5 ir 7–9 punktai. Antras – 6 punktas (`TURN_READING`), po Manto ir Luko skambučių.
- **S6.** Neaiškaus atsakymo sakinį sako variklio tekstas, ne modelis; `_unclear_case_answer` iš kortelės dingsta, `_one_more_chance` lieka tik tylai.

Įgyvendinant:

- **0b priežastis:** modelis „Ne, vis tiek neveikia“ perskaitė kaip prieštaravimą, todėl vedimas neužsidarė. Dabar po paskutinio punkto tai veda į patikrą.
- **Prieštaravimo klausimas eina pirmas (D-05):** kol jis laukia, laiptelis nekyla.
- **#176 tekstai:** „Supratau. Kada turėsite tą telefoną — šiandien ar vėliau?“ (dar „tą kompiuterį“, „tą įrenginį“). Tam reikėjo ir savų ①–④ tekstų (`case.clarify.question._device_when`), kurių lentelėje nebuvo: „Tą įrenginį turėsite šiandien ar kitą dieną?“, „Dar nesuprantu, kada galėsite. Ar šiandien dar turėsite tą įrenginį?“. Andrius patvirtino 2026-12-30.
- **#177:** kai žingsnis savo kitų žodžių neturi, sakomas esamas bendras telefono tekstas („Atidarykite telefono nustatymus. Ar matote „Wi-Fi“?“). Naujo teksto nėra.
- **Kaimyniniai skaitymai:** „nesu prie routerio“ buvo skaitoma kaip „galiu prieiti“, o „niekas neveikia“ ir „niekas nepasikeitė“ – kaip „lemputės nedega“. Pataisyta.
- **Pakeisti seni testai** (tik lūkesčiai, kuriuos keičia užduotis): `test_one_way_guard` (vietoj „meistrą ar kartu?“ po neaiškių – laiptai ir peržiūra), `test_dialogue_layer`, `test_t31_answer_kinds`, `test_reach_live_1124`, `test_agrees_to_act`, `test_confirm_not_guess`, `test_answer_reading`, `test_analyst_observes`, `test_case_rule`, `test_client_side`, `test_rejudge`, `test_case_narration`, `test_unclear_result`, `test_assisting`, `test_call_summary`.
- **Eval tik šakoje** (Andrius, 2026-12-30): `develop` dabar neleidžiamas. Eval parodytus trūkumus užrašome: T48 dalį taisome šioje sesijoje, kitus įrašome į [DERINIMO_RADINIAI.md](../demo/DERINIMO_RADINIAI.md) ir taisome vėliau.

### Eval prieš taisymus (`3d9753d`, 2026-12-30)
56/56 scenarijai, 322/322 patikros; `X_dhcp_silent` ×5 – 5/5. Patikros praėjo, bet pokalbiuose matyti:

| Scenarijus | Trūkumas | Kur |
|---|---|---|
| S4 | „Neturiu kito routerio, tik kompiuterį“ → „Sakėte, kad ir kitoje rozetėje lemputės nedega“: primenama tai, ko klientas nesakė | T48, pataisyta |
| S4, S4b, D8b, D8d, A1 | po neaiškaus ar ne į temą atsakymo tas pats klausimas du kartus iš eilės: iki laiptų nenueinama | T48, pataisyta |
| S4 | scenarijui pritrūksta kliento atsakymų ties ②, pokalbis lieka nebaigtas, bet patikra praeina | T48, scenarijaus atsakymai |
| S9c, T3, S4f, X_dhcp, S4e, D8d, C1, S1v, I2, T2 | kiti trūkumai | radiniai #182–#187 |

### Pataisyta po peržiūros
12 `/code-review high` radinių, Andrius pritarė 2026-12-30. Kas pasikeitė elgesyje:

- **„Sakėte, kad…“** sakoma tik tada, kai kliento žodžiai apie tai; kitaip iškart klausiama ②. Todėl keitėsi `test_confirm_not_guess`, `test_answer_reading`, `test_agrees_to_act` ir laiptų testų sakiniai: seni tikrino priminimą to, ko klientas nesakė.
- **Neaiškus atsakymas į pasiūlymą** (kompiuteris, laikinas internetas, nustatymai kartu) nebeveda į peržiūrą: pasiūlymas praleidžiamas, kortelė baigiasi savo priežastimi, o kas neišsiaiškinta, lieka tikete.
- **Paneigtas pasirinkimas** („Ne dabar“, „Ne telefone, o kompiuteryje“) nebelaikomas pasirinktu; „kartais“, „tik Google“ nebėra „veikia“.
- **Ne į temą** pasakyti žodžiai ir pašalinė naujiena kelia laiptelį, tas pats klausimas nebekartojamas.
- **„Dar nesu prie routerio“** – laukiama; „Nesu prie routerio“ – klausiama „dabar ar vėliau?“.
- **Pertraukus** laiptelio sakinį, kurio klientas negirdėjo, laiptai grįžta į ankstesnę būseną.
- **„Vakar vakare“, „Į routerį“** į ③ yra atsakymas: klausimas baigiamas nesakant „nepavyko išsiaiškinti“.

**Rasta, bet čia netaisoma:** pakeitus adresą (`reopen_identification`) senas gedimas lieka: patikrinta, kad kitam adresui pereina `case.fault`, žingsnis ir faktai (`lights=off`, `device_seen=no` ir kt.), nors komentaras kode sako, kad viskas pradedama iš naujo. T48 išvalo tik laiptus ir priminimą.

## Rezultatas
Pirmas PR (0–5 ir 7–9 punktai). Antras – 6 punktas (`TURN_READING` ir seno skaitymo trynimas) po Manto ir Luko skambučių.

**Commit'ai:** `66273c2` užduotis, `5cb429c` vedimo pabaiga ir eval atsakymai, `47e8ef3` laiptai, `f0b219a` skaitymo taisyklės, `57857a1` ir `3d9753d` dokumentai, `095e3ef` pirmo eval rezultatas, `9bd5559` peržiūros radiniai.
Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...claude/clarify-dialogue-t48-2ae6a9

| Kas | Rezultatas | Kodas |
|---|---|---|
| Pilnas eval (gemma) | **56/56**, 322/322 patikros | `9bd5559` |
| Pilnas eval prieš peržiūros pataisymus | 56/56, 322/322 | `3d9753d` |
| `X_dhcp_silent` × 5 | 5/5 (po pataisymų nekartota, tik kartą pilname eval) | `3d9753d` |
| Testai, ruff | 5783 passed, žalias | `9bd5559` |
| `/code-review high` | 12 svarbių radinių, visi ištaisyti | `9bd5559` |

`develop` su atnaujintais scenarijais nematuotas (Andriaus sprendimas); paskutinis matavimas su senais – 53/56.

**Pokalbiuose po pataisymų:** S4, S4b, S4c, S4d, S6, D8, D8b–D8e, R3 ir A1 vietoj pakartoto „Ar galite prieiti?“ klausiama „dabar ar vėliau?“; S4 nebesakoma „Sakėte, kad…“ apie tai, ko klientas nesakė. Gedimo dalyje tas pats sakinys du kartus iš eilės nepasikartojo; A1 po priekaišto klausimas grįžta tais pačiais žodžiais su atsiprašymu.

**Liko:**
- S4 scenarijus baigiasi ties pasirinkimu „greitai, lėtai ar visai neatsidaro?“: trūksta kliento atsakymų (pridėti su antru PR).
- D8e: po „Gerai, pabandom“ laiptai tęsiasi nuo ③ „Dar nesuprantu, ar esate prie routerio“, nors klientas atsakė į kitą klausimą.
- Radiniai #188–#190 ir adreso keitimas (atskira užduotis).
- 2 skambučiai – atlikti 2026-12-30, žr. žemiau.

### Gyvi skambučiai (Mantas ir Lukas, 2026-12-30, kodas `573d972`)
Mantas – išspręsta telefonu, be tiketo. Lukas – meistro tiketas, laikinai internetas per kompiuterį. Laiptai suveikė, per anksti neregistruota. Kiti šių skambučių radiniai priklauso T53.

Luko skambutyje (17:51:32–17:52:06) klausimas apie kitą rozetę kartojosi, nes skaitytuvas nesuprato atpažinto teksto; laiptai veikė taip, kaip numatyta.

### Antras PR: apimtis
Daromas prieš T53 (Andrius, 2026-12-30).
1. 6 punktas: `TURN_READING` ir seno skaitymo trynimas.
2. **Skaitytuvas supranta „nei 1 lemputė“ ir „nedagą“** (Andrius pritarė 2026-12-30). ASR „nei viena“ užrašo skaitmeniu, todėl `detect_lights` grąžina None, nors „nei viena lemputė“ yra „no“. Prieš kodą surašyti ir testais patikrinti, ką taisyklė turi atmesti (pvz., „tik 1 lemputė dega“, „1 lemputė nedega“).
3. **Laikino interneto klausimas visada nuskamba** (Andrius pritarė 2026-12-30). 17:51:49 agentas pasakė „galiu laikinai paleisti internetą tiesiai į jūsų kompiuterį“ be klausimo, `bridge_agreed` pažymėtas kaip paklaustas, o „Turiu.“ užskaitytas kaip sutikimas. Vien „Turiu“ (yra kompiuteris) nėra sutikimas; „Taip“, „Galim“ į tikrai užduotą klausimą – yra. Jei tam reikės keisti prompt'ą ar tekstą klientui, pirma pritaria Andrius.
4. S4 scenarijaus atsakymai; D8e – tik Andriui pritarus.
5. Du nepažymėti kriterijai: 0 klaidingų veiksmų T43 ėjimuose ir testai kiekvienam klausimui.

### Antras PR: sprendimai eigoje
Planą ir pasiūlymo tekstą Andrius patvirtino 2026-12-30.

- **Klausimas, kurio atsakyme trūksta, pridedamas variklio** (`speak/postprocess.py`). Luko skambutyje pasiūlymą nukirto ilgio riba, o klausimas liko pažymėtas kaip užduotas. Klausimas nepridedamas, kol klientas prašo palaukti.
- **Naujas pasiūlymas:** „Routeris greičiausiai sugedęs, gedimą perduosime meistrui. Kol jis atvyks, galiu laikinai paleisti internetą per jūsų kompiuterį. Ar norite?“
- **„Turiu“, „Turiu nešiojamą“** nėra sutikimas: klausiama „Prijungiame kompiuterį laikinai ar laukiate meistro?“. Sutikimas – „Taip“, „Gerai, pabandom“, „Taip, turiu kompiuterį“. Atsisakymas – „Neturiu“, „Nenoriu“, „Turiu, bet nenoriu“. „Neturiu kito routerio, tik kompiuterį“ perklausiama.
- **Lemputės:** „nei 1 lemputė“, „nė 1“, „nedagą“ – nedega. Atmetama: „tik 1 lemputė dega“, „1 lemputė dega“, „nei 1 karto nebandžiau“.
- **Senas skaitymas ištrintas:** bendros funkcijos perkeltos į `perceive/shared.py`; ištrinti `understand()`, `TURN_READING`, 5 promptai, 2 ribos ir seno formato matavimas. Seni įrašai su `current` formatu praleidžiami.
- **Atsisveikinimas nebekelia laiptelio.** Tikrinant išėjimus prie kiekvieno klausimo rasta, kad „Viso gero“ buvo skaičiuojamas kaip neaiškus atsakymas: dingdavo vienas klausimas, o ③ laiptelyje laiptai pasibaigdavo. Pataisyta; testai `tests/diagnosis/test_clarify_exits.py`.
- **S4 scenarijus** tęsiamas iki meistro registracijos; patikra griežtesnė (`disposition: ticket` vietoj `any`).
- **D8e** nekeista.

### Antras PR: eval ir peržiūra
Eval ant `7e952a5` (gemma, 2026-12-30): **55/56**, 321/323 patikros; krinta S4b. T43 pakartojimas: 0 klaidingų veiksmų. Testai: 5833 praėjo; `test_asr_errors.py::test_a_short_wait_is_waited_and_recorded` krito tik esant apkrovai, atskirai 4/4.

`/code-review high` radiniai (visi pakartoti su netikru modeliu):

| Radinys | Kilmė | Būsena |
|---|---|---|
| Klientas pats prijungė kompiuterį, internetas veikia, o agentas vėl siūlo jį laikinai paleisti (S4b) | šis PR | pataisyta: kompiuterį prijungęs pats jau sutiko (`done_means` modulyje `connect_direct`) |
| „Gerai, lauksiu meistro“, „Galim palaukti meistro“ skaitoma kaip sutikimas prijungti kompiuterį | dalis šio PR | pataisyta: meistro laukimas yra „ne“; „Gerai, palauksiu“ be meistro perklausiama |
| Po „Visai neatsidaro“ išvada sako „internetas veikia tik tame kompiuteryje“ (S4) | sena | pataisyta: nei išvadoje, nei tikete nesakoma, kad veikia, jei klientas tai paneigė arba atsakė neaiškiai |

Andrius pritarė taisyti visus tris 2026-12-30. Rasta kartu, netaisyta: #191 [DERINIMO_RADINIAI.md](../demo/DERINIMO_RADINIAI.md).

### Antras PR: rezultatas
| Kas | Rezultatas | Kodas |
|---|---|---|
| Pilnas eval (gemma) | **56/56**, 323/323 patikros | `31c1d7c` |
| T43 pakartojimas | 70 ėjimų, 0 klaidingų veiksmų | `fa547c2` |
| Testai, ruff | visi praėjo (viena dalis pakartota po Python proceso lūžio), žalia | `fa547c2` |
| `/code-review high` | 3 radiniai, visi ištaisyti; po taisymų nekartota | `fa547c2` |

- S4b vėl baigiasi meistro tiketu; S4 po „Visai neatsidaro“ sako „Internetas vis tiek neveikia“.
- Naujas laikino interneto pasiūlymas (`question_first`) šio eval pokalbiuose nenuskambėjo: jį tikrina tik testai.
- `develop` su atnaujintais scenarijais nematuotas (Andriaus sprendimas).
- Liko: radiniai #191 ir #192, D8e, T53 suderinimas (jo pusėje).
