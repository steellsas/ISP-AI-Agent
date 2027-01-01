# Lėtas internetas: pradžia būsimam etapui

**Būsena:** juodraštis, nepatvirtinta. Kodo nėra. Iki šio etapo agentas lėtą internetą perduoda kolegai (T46).

## Mintis
Lėtas internetas nėra vienas gedimas. Pirma surandama, kurioje vietoje dingsta greitis, tada aišku, kas taiso.

```
Tiekėjo tinklas ──► linija ──► routeris ──► Wi-Fi ──► įrenginys ──► programa ar svetainė
   taiso tiekėjas               gali taisyti klientas              ne interneto gedimas
```

## Kaip siaurinti
1. **Be kliento:** patikrinama linija, plano greitis lyginamas su prievado greičiu.
2. **Viskas ar vienas dalykas?** Lėta viena programa, svetainė ar įrenginys – linija mažai tikėtina priežastis.
3. **Visada ar tik vakarais?** Vakarais labiau tikėtina tinklo apkrova, tik viename kambaryje – Wi-Fi.
4. **Matavimas:** prie routerio, geriausia kompiuteriu per laidą. Prieš tai sustabdomi siuntimai ir išjungiamas VPN.

## Ką rodo matavimas

| Per laidą | Per Wi-Fi | Išvada | Kas sprendžia |
|---|---|---|---|
| lėta | lėta | linija, routeris arba tinklas | tiekėjas: peržiūra ar meistras |
| gerai | lėta | Wi-Fi | klientas: routerio vieta, 5 GHz, perkrovimas |
| gerai | gerai, bet „stringa“ | įrenginys, VPN, programa ar svetainė | klientas, tiketo nereikia |
| atitinka planą, bet per mažai | – | planas per lėtas | planų klausimas, ne gedimas |
| nėra kompiuterio | lėta prie routerio | priežastis neaiški | kolega; gedimu nevadinama |

## Įrankiai

| Įrankis | Simuliatoriuje |
|---|---|
| Plano greitis (`service_plans.speed_mbps`), prievado greitis, duplex, CRC klaidos (`ports`) | duomenys yra |
| Ping ir paketų praradimas (`ping_test`, `get_packet_loss_summary`) | yra |
| Greičio matavimų istorija (`bandwidth_logs`, yra `speedtest` tipas) | lentelė yra, duomenų mažai |
| Dabartinis srautas: ar liniją užima pats klientas | reikia kurti |
| Mazgo apkrova, ar lėta ir kaimynams | reikia kurti |

Iš tiekėjo pusės matoma linijos būklė ir dabartinis srautas. Tikram greičiui išmatuoti kitame linijos gale kas nors
turi atsakyti: kliento įrenginys arba testą palaikantis routeris.

Jei klientas matuoja tiekėjo puslapyje, agentas rezultatą gali pamatyti pats. Svetimo puslapio skaičių klientas
pasako balsu, todėl jį reikia pakartoti ir pasitikslinti.

## Galimos kortelės
Linija ar tinklas; Wi-Fi; įrenginys ar programa; planas.

## Atviri klausimai
- Matuoti tiekėjo puslapyje ar viešoje svetainėje? (Siūlyta: tiekėjo.)
- Nuo kada „lėta“? (Siūlyta pradžiai: per laidą mažiau nei 70 % plano. Tai spėjimas, ne standartas.)
- Ar agentas siūlo greitesnį planą, ar tik pasako, kad planas pasiektas? (Siūlyta: tik pasako.)
