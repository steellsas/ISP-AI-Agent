# T49 – Tiketų tipai ir peržiūra
Būsena: retro · Šaka: claude/ticket-review-t49-c5181c · Sprendimai: D-14, D-28 (dalis) · ROADMAP: E8, B9 pradžia

## Tikslas
Meistras gauna tik tuos gedimus, kur aišku, ką daryti vietoje. Kas liko neaišku, eina kolegai peržiūrėti su tikslia priežastimi. Klientas nelieka be pagalbos.

## Kodėl
Šiandien „nesusikalbėjome“ ir „mūsų sistemos neatsako“ dažniausiai tampa meistro tiketu, nors neaišku, ką meistrui daryti.

## Daroma
**1. Kiekviena priežastis turi savo grupę** (meistras, tinklas, peržiūra, skyrius). Jei tipo trūksta, servisas nepasileidžia.

| Priežastis | Dabar | Bus |
|---|---|---|
| nesusikalbėjome (`nesusikalbame`) | pagal gedimą, dažniausiai meistras | **peržiūra** |
| mūsų sistemos neatsako (`sistemos_neatsako`) | dažniausiai meistras | **peržiūra** |
| klientas negali atlikti žingsnių (`klientas_negali`) | pagal gedimą, dažniausiai meistras | **peržiūra** |
| po „išspręsta“ vėl neveikia (`vel_neveikia`) | pagal gedimą, dažniausiai meistras | **peržiūra** |
| linija veikia, klientas sako „ne“ | bendra `nebaigtas` | peržiūra, **sava priežastis** |
| gedimas neaiškus, rezultatas neaiškus (`neaiskus_rezultatas`, jau yra nuo T45), padėjo ragelį nebaigus | peržiūra | peržiūra |
| telefonu nepataisoma, viskas išbandyta, klientas prašo meistro | pagal gedimą, dažniausiai meistras | nesikeičia |

Mūsų tinklo gedimas visada lieka tinklo komandai, kad ir kaip baigėsi pokalbis.

**2. Peržiūros įrašas:** kodėl, kurioje pokalbio vietoje, kas aišku, kas neaišku, ko trūko iš kliento, paskutiniai jo žodžiai, ko kolegai paklausti.

**3. Tie patys laukai kiekvieno atpažinto kliento skambučio santraukoje**, taip pat išspręsto: kuo skundėsi, kas rasta, daryta ir kas padėjo. Taip pradeda kauptis istorija (ROADMAP B9).

**4. Vienas peržiūros sąrašas** dashboard'e: tiketai ir neatpažinti skambučiai su numeriu bei išgirstu adresu. Į jį įtraukiami ir neaiškūs gedimai (`fault_unclear`), kurie šiandien nepažymimi `needs_review`.

**5. Klientui** pasakoma, kas perduodama ir kodėl. Peržiūrai tikslinamas tik numeris, laiko klausiama tik dėl meistro ir skyrių.

**Nedaroma:** patikslinimo dialogas (T48); istorijos naudojimas pokalbyje (B9); naujas klausimas „ar tinka, kad atvyktų meistras?“ (atskira užduotis, nes jam reikia visų atsakymų variantų); tiketų keitimas neatpažintiems (D-14 lieka). Naujų tiketo tipų ir duomenų bazės schemos keitimo nereikia; jei pasirodytų, kad reikia, sustok ir paklausk.

## Atlikta, kai
- [x] kiekviena priežastis turi testą: grupė, tiketo tekstas ir ką girdi klientas;
- [x] tinklo gedimas su „nesusikalbėjome“ lieka tinklo komandai;
- [x] padėtas ragelis kiekvienoje pokalbio vietoje palieka pilną įrašą;
- [x] atviras tiketas dėl tos pačios problemos papildomas, naujas nekuriamas;
- [x] sąraše matomi visi peržiūros atvejai, meistro tiketų jame nėra;
- [x] naujos frazės klientui patvirtintos prieš kodą;
- [x] pilnas eval ne blogesnis nei `develop` (dabar 53/56, krinta T1, T3, S4f); testai, ruff, `/code-review high`;
- [x] D-28 pažymėta, kas įgyvendinta; sutartis (`docs/design/POKALBIO_SUTARTIS.md`) ir `registracija.yaml` atnaujinti.

## Andriaus dalis
Patvirtinti planą ir frazes, paleisti eval (~0,10 USD), dashboard'e peržiūrėti sąrašą.

## Sprendimai eigoje
(Andrius patvirtino planą ir frazes, 2026-12-30)
- **S1.** Klientas ne namie, prašo meistro ir į „Ar vis tiek registruoti meistrą?“ atsako „taip“ → `klientas_praso` (tipas pagal gedimą). `klientas_negali` lieka, kai meistro neprašė.
- **S2.** Grupė ir tipas gyvena prie priežasties `registracija.yaml`; `by_reason` iš `ticket_types.yaml` išimtas. Kiekvienas tiketo tipas turi savo grupę.
- **S3.** „Linija veikia, klientas sako ne“ – nauja priežastis `linija_veikia`; `nebaigtas` lieka tik nutrūkusiems pokalbiams.
- **S4.** D-28 siūlytas tipas `fault_review` nekuriamas: tinka esami `call_unfinished` ir `fault_unclear`.
- **S5.** `fault_unclear` baigtis lieka `ticket`, tik su `needs_review`; kitų peržiūrų baigtis – `unfinished`.
- **S6.** `review_reason` yra priežasties raktas, ne bendras `unfinished`.
- **S7.** Jei skambutyje buvo techninė klaida, bet užregistruotas ne peržiūros tiketas, baigtis lieka `error`, o į peržiūros sąrašą neįtraukiama.
- **S8.** Dashboard'e skirtukas „Peržiūra“; Archyvo varnelė „tik peržiūrai“ išimta, kad sąrašas būtų vienas.
- **S9.** Užstrigus (`system.stuck_register`) naujoji frazė sakoma tik peržiūrai. Jei meistras ar skyrius jau buvo nuspręstas, lieka ankstesnis tekstas (`system.stuck_register_decided`), nes kolegos peržiūra būtų netiesa.
- **S10.** Reikia meistro, o ta pati problema turi atvirą peržiūros tiketą → naujas meistro tiketas, o į peržiūros tiketą įrašoma pastaba su jo numeriu. Kitais atvejais atviras tiketas papildomas (Andrius, 2026-12-30).

## Radiniai kitoms sesijoms
(Andrius, 2026-12-30: čia tik surašoma, taisoma atskirai)

| Radinys | Kur | Kas nutinka | Siūloma |
|---|---|---|---|
| **Vedime sugalvotas žingsnis** | `decide/rules/case_rule.py` (`case.guide`), kortelė `dhcp_silent` | Dokumento žingsniai baigėsi, klientas sako „Ne, vis tiek neveikia“, o variklis lieka ties vedimu. Eval ant `9bdc1b1` ir viename iš 5 pakartojimų ant `1cf332f` agentas pasiūlė „Factory Defaults“ – routeris vėl prarastų nustatymus. Eval patikra to nepagauna | Neigiamas rezultatas veda į patikrą arba meistro registraciją; nurodymai tik iš dokumento |
| **Tiketas nesukurtas, o sakoma „Užregistravau“** | `execute/ticket.py` (`finish_ticket_dialogue`) | `create_ticket` nepavyksta, klientas girdi, kad kolega paskambins, bet tiketo nėra, baigtis `declined`; į peržiūros sąrašą gali nepatekti. Buvo ir prieš T49 | Be `ticket_id` sakyti `tools.unavailable_ticket` ir įtraukti į peržiūros sąrašą |
| Dingus atpažinimui nepasakoma apie pastabą | `call_record/finalizer.py` (`close_on_lost_hearing`) | Pastaba į atvirą tiketą įrašyta, o klientui sakoma tik „paskambinkite vėliau“. Rasta skaitant, nepakartota | Žiūrėti ir `appended_ticket_id` |
| Peržiūros sąrašas nutrūksta ties 200 | `app/static/js/review.js` | Senesni skambučiai dingsta be įspėjimo; pažymėti „sutvarkyta“ negalima | Įspėjimas arba puslapiai; būsena „sutvarkyta“ |
| Datos komentaruose | `case_rule.py` ~3926, `outcome.py` ~55, `execute/ticket.py` ~55, `ticket_types.yaml` ~29 | Prieštarauja `CLAUDE.md` | Palikti priežastį, išimti vardus ir datas |
| Kortelės frazė „adreso iš mūsų neprašo“ | `phrases.yaml` (`verdict.dhcp_silent`) | Modelis ją persako kaip „neprašo adreso“, o tai `X_dhcp_silent` draudžia; pats variklis klientui sako beveik tą patį. Scenarijus nestabilus: `develop` praeina 1/5, T49 šaka 3/5 | Suvienodinti frazę ir patikrą |
| Eval T1, S4f, T3 | `logs/eval` | Krinta ir ant `develop`, ir ant šios šakos | Atskirai kiekvienam |

## Rezultatas
**Commit'ai:** `8e5fc86` užduotis, `386aaa6` priežastys, tipai ir įrašas, `b31ffa5` sąrašas, `41278d5` dokumentai,
`9bdc1b1` kodo peržiūros radiniai, `1cf332f` išvados promptas.
Compare: https://github.com/steellsas/ISP-AI-Agent/compare/develop...claude/ticket-review-t49-c5181c

Sujungta: PR #241 (`af7742f`).

**Matavimai (gemma)**

| Kas | Rezultatas | Kodas |
|---|---|---|
| Pilnas eval | **53/56**, 313/321 patikrų; krito T1, T3, S4f, tie patys kaip `develop` (53/56, 316/321) | `1cf332f` |
| Pilnas eval prieš prompto pataisą | 52/56; krito dar `X_dhcp_silent` | `9bdc1b1` |
| `X_dhcp_silent` × 5, šaka | 3/5 | `1cf332f` |
| `X_dhcp_silent` × 5, `develop` | 1/5, taigi krinta ne dėl T49 | `2d9133e` |

Trimis patikromis mažiau dėl T3: agentas įstringa ties klausimu apie kitą rozetę ir iki numerio neprieina.

Testai: 5613 passed. Ruff žalias. `/code-review high`: 4 svarbūs radiniai ištaisyti, likę surašyti aukščiau.

**Nepatikrinta**
- Balsu neskambinta.
- Andrius dar neperžiūrėjo skirtuko „Peržiūra“ su tikrais skambučiais.
