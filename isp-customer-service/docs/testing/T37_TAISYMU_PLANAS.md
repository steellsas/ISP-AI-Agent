# T37 taisymų planas – ką radome ir ką darome

> Būsena: **patvirtinta** (Andrius, 2026-12-21, S1–S5). Radiniai P1–P27 su skambučių ID ir priežastimis –
> [GYVI_SKAMBUCIAI_DEMO.md](GYVI_SKAMBUCIAI_DEMO.md). Užduotys: `docs/tasks/T38`–`T41`;
> bendrame sąraše P1–P27 = #133–#159.

## 1. Kur esame

7 skambučiai per 3 etapus (12-18, 12-21 rytas, 12-21 Vilma).

| Fazė | Veikia | Taisytina |
|---|---|---|
| Supratimas | priežastis suprasta visuose skambučiuose | sumos ir datos; „dar darau“ laikoma „padariau“ |
| Identifikacija | adresas ir vardas gauti visuose, ir be žinomo numerio | per daug pasitikslinimų; „25, 45“ → 2545. **Gatvės – atskirai vėliau** |
| Analizė | teisinga diagnozė, kur ji pasiekta (6 iš 7) | rezultatas ne visada pasakomas |
| Sprendimas | du gedimai išspręsti telefonu, tiketas pilnas | skuba, kartoja, nelaukia, nepatikrina |
| Uždarymas | suvestinė ir atsisveikinimas | „Ar dar kuo?“ du kartus |
| Balsas | mediana 2–3 s | šuoliai iki 16 s; pasibaigus limitui – tyla |

**Išvada:** agentas dažniausiai *žino*, kas negerai; silpniausia vieta – *kaip veda* klientą taisant.

## 2. Užduotys

### T38 Balsas: atpažinimas be limito ir be tylos (P3, P14, P27)
- **Kodėl pirma:** limitas stabdo bandymus, o delsa trukdo vertinti kitus pataisymus.
- **Ką:** mokamas Groq planas (Andrius); ASR klaidos ir kartojimai žurnale; dingus atpažinimui klientas išgirsta
  „Atsiprašau, blogai girdžiu“; sujungto ėjimo tekstas nedubliuojamas.
- **Atlikta, kai:** visas skambutis be ASR laukimo > 2 s; dirbtinai sukelta 429 klaida duoda balsu pasakytą atsakymą.

### T39 Žingsnio ciklas: agentas laukia, mato ir tikrina (P7, P12, P18, P19, P20, P22, P23)
- **Kodėl:** čia daugiausia svarbių klaidų. Sutarties 6.4 ciklas aprašytas, bet kode laikomasi ne visada.
- **Ką:**

```
nurodymas ─► klientas „dar darau“ ─► „Gerai, palauksiu.“  (faktas nerašomas, nurodymas nekartojamas)
          ─► linija pasikeitė ─────► „Matau, kad prijungėte kompiuterį.“  (nelaukiant „pavyko“)
          ─► „padariau“ ───────────► patikra ─► „Ar jau veikia?“ ─► tik tada kitas žingsnis
agento veiksmas („sekundėlę“) ─────► agentas pats tęsia, kai baigia
```
- **Atlikta, kai:** Giedriaus ir Aldonos skambučių eiga atkartota testuose be šių klaidų.

### T40 Vedimas mažais žingsneliais ir aiški išvada (P6, P13, P15, P16, P17, P21)
- **Kodėl:** Andriaus pastebėjimas – klientas nespėja ir negirdi, ką radome.
- **Ką:** vienas veiksmas ir vienas klausimas per ėjimą; po patikros pirma „ką patikrinau + ką manau“, tada
  klausimas apie įrenginį; svarbiausius sakinius duoda variklis, ne modelis.
- **Atlikta, kai:** nė vienas nurodymas neturi dviejų veiksmų; „telefone neveikia“ eina pagal dialogą iš radinių dokumento.

### T41 Pokalbio smulkmenos ir skola (P1, P2, P4, P5, P8–P11, P26)
- **Ką:** skolos ginče po vieną klausimą, data ir suma patenka į tiketą; trumpesnė skolos žinia; mažiau pasitikslinimų;
  „25, 45“ → „Ar 25 namas, 45 butas?“; vienas „Ar dar kuo?“; atsakyta į prašymą atsiųsti meistrą; modelio kalbos klaidos.
- **Atlikta, kai:** Tomo ginčo tikete yra data, suma ir būdas; įprasta identifikacija bent ėjimu trumpesnė.

### Vėliau
- **Gatvės:** atskiras identifikacijos ratas. Vilmos skambučio identifikacijai kol kas užtenka (Andrius, 2026-12-21).
- **Pertraukimai ir tarpai (P24):** po T40, nes trumpesni ėjimai patys sumažins poreikį pertraukti.
- **Laukimo garsas (P25):** daug vėliau, kai žinosime delsą po T38.
- **Kabelio kelias (Vilma):** šiame rate gyvai neišbandytas; įtraukti į kitą ratą.

## 3. Eilė

```
T38 balsas ─► T39 žingsnio ciklas ─► T40 vedimas ─► T41 smulkmenos ─► gyvas ratas ─► fazių rėmas ─► N3 ─► N4b
```

T39 ir T40 liečia tas pačias vietas, todėl daromi paeiliui. T41 galima daryti lygiagrečiai su T38.
ROADMAP eilė „fazių rėmas → N3 → N4b“ lieka, tik prieš ją įterpiami šie pataisymai: jie girdimi demo metu.
T39 iš dalies paliečia N3 (Case žingsniai) – planuojant užduotį nubrėžti ribą, kad darbas nebūtų daromas du kartus.

## 4. Sprendimai (Andrius patvirtino visus, 2026-12-21; sutartyje K8–K12)

| # | Klausimas | Rekomendacija | Kodėl klausiama |
|---|---|---|---|
| S1 | Eilė T38 → T41? | taip | – |
| S2 | Vardas sutampa su sutarties savininku – nebeklausti „Ar teisingai?“ | taip | keičia ankstesnį sprendimą (#78) |
| S3 | Agentas pats prabyla, kai linijoje mato kliento veiksmą | taip, tik žingsnio metu | naujas elgesys (sutartis 6.4) |
| S4 | „Ar kitame įrenginyje veikia?“ klausti iškart, ne pabaigoje | taip | keičia sutarties 6.5 |
| S5 | Skolos žinia trumpa: ribota dėl 2 neapmokėtų mėnesių; suma – tik paklausus | taip | keičia pasakomą informaciją |

## 5. Groq kaina

Groq skaičiuoja už **garso trukmę**, ne už tokenus: `whisper-large-v3` 0,111 USD už valandą, trumpesnė užklausa
skaičiuojama kaip 10 s ([kainos](https://groq.com/pricing), [dokumentacija](https://console.groq.com/docs/speech-to-text)).

| | Užklausų | Apmokama | Kaina |
|---|---|---|---|
| Vienas skambutis | 16–44 | 160–447 s | ~0,005–0,014 USD |
| Visi 7 rato skambučiai | 202 | 2066 s | ~0,06 USD |

Mokamo plano limitai šiam modeliui nepatikrinti – jie matomi Groq konsolėje.
