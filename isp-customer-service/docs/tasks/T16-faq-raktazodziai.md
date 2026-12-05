# T16 — FAQ raktažodžiai neatpažįsta „nesu technikė“

**Būsena:** retro · **Šaka:** `fix/faq-keyword-match` · **ROADMAP:** P2

## Tikslas
FAQ atsakymas suveikia tik kai klientas klausia apie temą, ne kai tik pamini žodį.

## Kodėl
T12 (`docs/tasks/T12-i4-i5-c2-priezastys.md`, skyrius C2): `faq.match` (`chatbot_core/src/agent/faq.py:33`) ieško poeilutės (`k in low`), o `faq_keywords_technician` (`locales/lt/vocabulary.yaml:1543`) turi „technik“ – „Nežinau, aš nesu technikė“ gauna `side_topic.answer` („Meistrą registruoju tik jei…“). Eval C2 krenta su vėliava.

## Svarbu planuojant
„Tikrinti pagal žodį“ neužtenka: „technikė“ prasideda „technik“, žodžio pradžios tikrinimas jį vis tiek pagautų. Variantai Andriui su rekomendacija: (a) konkrečios formos vietoj stiebo („technikas“, „techniką“, „technikų“…), (b) FAQ neatsakomas, kai sakinys apibūdina kalbantįjį („esu/nesu …“), (c) abu. Tas pats stiebas yra `technician_choice_tech` (`vocabulary.yaml:448`) – patikrink, ar ten ta pati rizika.

## Apimtis
- Daroma: pasirinktas variantas; `faq.match` pagal žodį; kitų `faq_keywords_*` patikra dėl tos pačios rizikos.
- Nedaroma: perception prompt'as, FAQ atsakymų tekstai.

## Atlikta, kai
- [x] testai: „nesu technikė“ FAQ nesukelia; „ar atvažiuos technikas?“ sukelia; + kitas ėjimas
- [x] testai žali (`uv run pytest`), ruff švarus
- [ ] eval `C2` `--runs 3` su vėliava ir be jos praeina (leidžia Andrius)
- [x] STATUS.md atnaujinta

## Sprendimai eigoje
- 2026-12-04: planas patvirtintas, variantas (c) susiaurintas. `faq.match` tikrina nuo žodžio
  pradžios; „technik“ keičiamas konkrečiomis formomis; praleidžiamas tik tas žodis, kuriuo klientas
  vadina save („nesu technikė“, „aš ne technikas“), ir tik meistro temoje. Tas pats patikrinimas –
  `technician_choice`: „Aš ne technikė“ ten buvo skaitoma kaip meistro pasirinkimas (registracija).
- Atmesta: (a) vien formos – nepadeda „nesu technikas“; platus (b) – dingtų „Kiek aš esu skolingas?“.
- Nedaroma: „jau ilgai neveikia“ (duration) ir „sumokėjau“ (price) yra paminėjimas, ne klausimas –
  žodžio taisyklė to neišsprendžia (T12 variantas B, `classify_side_topic`).
- Savęs apibūdinimo žodžiai – `vocabulary.yaml::self_description_*`; temoje įjungia
  `faq.yaml::skip_self_description` (naujas `FaqEntry` laukas). Skyrybos ženklas nutraukia ryšį:
  „aš nesu namie, kada atvažiuos meistras?“ lieka klausimas.
- 2026-12-05, po `/code-review high` (patvirtinta taisyti 1–5): pridėtos priešdėlinės klausimų
  formos („sukainuos“, „užmokėti“, „neskolingas“, „užsiskolinau“, „neilgai“); „technikė“,
  „technikams“ grąžintos, „techniką“ pasirinkime tikrinama tik su diakritiku
  (`technician_choice_tech_exact`); savęs apibūdinimas – tik asmens žodžiui
  (`self_description_nouns`), tarp žodžių leidžiami įterpiniai; vietoj „esu“ – „aš esu“
  (sąmoningai: „Esu technikas“ be „aš“ nebėra savęs apibūdinimas, kad „namie esu meistras gali
  ateiti“ liktų paminėjimas apie meistrą).
- 2026-12-05: Andrius – eval `C2` šioje sesijoje neleisti (nepaleistas nė karto).

## Rezultatas
- Commit'ai: `0138e7a` užduoties failas, `c08b212` taisymas, `a75e657` peržiūros radiniai,
  `9f5698e` įlietas `develop` (T13), vėliau – ir su T14: 2866 testai žali, ruff švarus.
- Liko: eval `C2` `--runs 3` su vėliava ir be jos nepaleistas – C2 žalumas nepatvirtintas
  (patikrinti prieš M3 eval arba kartu su juo).
- PR #172 sujungtas į `develop` (`0f2ebd5`).
- Liko ir paminėjimas be klausimo („jau ilgai neveikia“, T12 variantas B) – tik jei pasirodys eval
  ar gyvame skambutyje.
- Retro: pamoka `docs/lessons.md`, taisyklė `CLAUDE.md` („Design rules“).
