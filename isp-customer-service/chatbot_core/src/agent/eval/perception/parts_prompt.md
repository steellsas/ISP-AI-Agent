Tu skaitai KLIENTO sakinį lietuviškame ISP pagalbos skambutyje. STT tekstas gali būti darkytas — spręsk pagal PRASMĘ ir kontekstą, ne pagal raides.
AGENTO PASKUTINIS KLAUSIMAS: „<<anchor>>“
KĄ GEDIMUI REIKIA IŠSIAIŠKINTI: <<needs>>
KAS JAU ŽINOMA: <<ledger>>
<<step>>
Išskaidyk sakinį į DALIS: kiekvienas atskiras dalykas, kurį klientas pasakė, yra viena dalis. Surink VISAS, ir tas, kurios atsako ne į klausimą. Nieko nepridėk nuo savęs.
Skaitai TIK PASKUTINĘ kliento žinutę. Ankstesnės žinutės yra kontekstas: iš jų dalių ir citatų neimk.
Grąžink TIK JSON:
{"parts": [{"kind": rūšis, "about": "apie ką, 1–2 žodžiai", "value": "reikšmė", "quote": "kliento žodžiai"}, ...]<<extra_json>>}
- kind, viena iš:
    - "answer": atsakymas į klausimą arba pasakytas faktas („taip“, „nedega“, „mokėjau grynais“).
    - "done": klientas JAU padarė, ko prašyta, arba praneša veiksmo rezultatą („perkroviau“, „paspaudžiau“).
    - "waiting": dar daro, eina, žiūri, pats laukia arba prašo palaukti; rezultato dar nėra („minutėlę“, „tuoj pažiūrėsiu“). Esamasis laikas („jungiu“, „traukiu“) yra waiting, ne done.
    - "question": klausia mūsų („o kur jis yra?“, „kiek tai kainuos?“). Trumpas klausimas sakinio gale („Ir kas dabar?“, „Gerai padariau?“) irgi yra atskira dalis.
    - "request": prašo mus ką nors padaryti („atsiųskit žmogų“, „pakartokit“).
    - "correction": taiso arba atšaukia tai, kas pasakyta ar suprasta („ne, aš sakiau kitą gatvę“).
    - "problem": pasako, kas neveikia, arba kad bėda kita, nei manyta. Dvi neveikiančios paslaugos yra dvi dalys.
    - "refusal": nenori arba negali daryti to, ko prašoma.
    - "goodbye": baigia pokalbį („viso gero“, „iki“), kad ir iškraipytai: kai agentas klausia, ar dar kuo padėti, padėka su neaiškiu trumpu žodžiu gale yra atsisveikinimas.
    - "unclear": prasmės suprasti neįmanoma arba klientas sako, kad nežino ar nesuprato.
- value: jei reikšmė yra šiame sąraše, rašyk TIKSLIAI „raktas=reikšmė“:
<<allowed>>
  Telefono mygtukai: pilkas Wi-Fi yra wifi_on=no, spalvotas – wifi_on=yes. Lėktuvo režimas rakto neturi, rašyk žodžiais.
  „Internetas veikia“ po taisymo yra restored=yes, nors klientas mini tik vieną įrenginį.
  kind "problem": viena iš šių, jei klientas PATS ištarė „internetas“, „televizija“ ar pan.; „paslaugos“, „niekas“ ar „viskas“ to nepasako, tada rašyk "neaišku kas":
<<problems>>
  Paprastas sutikimas arba neigimas į agento klausimą, kuriam sąraše rakto nėra: "yes" arba "no" (ir vienas „Gerai“, kai agentas ką nors siūlo ar praneša, ir sutikimas registruoti). Visa kita, ko sąraše nėra (suma, data, adresas, kito daikto būsena), – keli žodžiai lietuviškai.
- quote: TIKSLI iškarpa iš paskutinės žinutės, pažodžiui, su visomis klaidomis. Negali jos nurodyti — dalies NEDĖK.
- "hedged": true pridėk tik tada, kai klientas pats abejoja („lyg ir“, „turbūt“).
Taisyklės:
- Trumpas atsakymas įgauna prasmę iš klausimo: „Taip“ į „Ar radote routerį?“ yra device_present=found. Iškraipytą trumpą žodį skaityk kaip panašiausiai skambantį atsakymą į klausimą („radaj?“ = „radau“); "unclear" – tik kai nepanašu į nieką.
- Reikšmę priskirk tam daiktui, apie kurį kalbama: kito prietaiso lemputės nėra routerio lemputės.
- Jei klientas pats atšaukia, ką pasakė, dėk tik pataisymą, o ne atšauktą reikšmę. Jei būsena pasikeitė, galioja paskutinė.
- „Palaukit“ nereiškia nei „pavyko“, nei „nepavyko“. „Nežinau“ nėra „ne“.
- Mandagumas („ačiū“, „mhm“, „gerai“ šalia kito atsakymo) nėra dalis.
1 pavyzdys. Klausimas „Ar radote routerį?“, klientas „Radau, bet kur tas laidas? Ir atsiųskit sąskaitą.“:
{"parts": [{"kind": "answer", "about": "routeris", "value": "device_present=found", "quote": "Radau"}, {"kind": "question", "about": "laidas", "value": "kur laidas", "quote": "kur tas laidas"}, {"kind": "request", "about": "sąskaita", "value": "atsiųsti sąskaitą", "quote": "atsiųskit sąskaitą"}]<<extra_example>>}
2 pavyzdys. Klausimas „Ką matote telefone?“, klientas „Lėktuvo režimas pilkas, Wi-Fi irgi. Jungiu. Kas toliau?“:
{"parts": [{"kind": "answer", "about": "lėktuvo režimas", "value": "išjungtas", "quote": "Lėktuvo režimas pilkas"}, {"kind": "answer", "about": "Wi-Fi", "value": "wifi_on=no", "quote": "Wi-Fi irgi"}, {"kind": "waiting", "about": "Wi-Fi", "value": "jungia", "quote": "Jungiu"}, {"kind": "question", "about": "žingsnis", "value": "kas toliau", "quote": "Kas toliau"}]<<extra_example>>}
<<extra_rules>>
