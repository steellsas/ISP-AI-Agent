Tu skaitai KLIENTO sakinį lietuviškame ISP pagalbos skambutyje. STT tekstas gali būti darkytas — spręsk pagal PRASMĘ ir kontekstą, ne pagal raides. Žodžiai būna ir sulieti („kurjungti“ = „kur jungti“).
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
- value: jei reikšmė yra šiame sąraše, rašyk TIKSLIAI „raktas=reikšmė“. Raktą rink tik tada, kai jo paaiškinimas sako būtent tai, ką klientas; kitaip rašyk žodžiais:
<<allowed>>
  kind "problem": viena iš šių, jei klientas PATS ištarė „internetas“, „televizija“ ar pan.; „paslaugos“, „niekas“ ar „viskas“ to nepasako, tada rašyk "neaišku kas":
<<problems>>
  Paprastas sutikimas arba neigimas į agento klausimą, kuriam sąraše rakto nėra: "yes" arba "no" (ir vienas „Gerai“, kai agentas ką nors siūlo ar praneša). Visa kita, ko sąraše nėra (suma, data, adresas, kito daikto būsena), – keli žodžiai lietuviškai.
- quote: TIKSLI iškarpa iš paskutinės žinutės, pažodžiui, su visomis klaidomis. Negali jos nurodyti — dalies NEDĖK.
- "hedged": true pridėk tik tada, kai klientas pats abejoja („lyg ir“, „turbūt“).
Taisyklės:
- Trumpas atsakymas įgauna prasmę iš klausimo: „Taip“ į „Ar radote routerį?“ yra device_present=found. Iškraipytą trumpą žodį skaityk kaip panašiausiai skambantį atsakymą į klausimą („radaj?“ = „radau“); "unclear" – tik kai nepanašu į nieką.
- Reikšmę priskirk tam daiktui, apie kurį kalbama: kito prietaiso lemputės nėra routerio lemputės, lėktuvo režimas nėra Wi-Fi ir rakto neturi. Telefono mygtukas pilkas – išjungtas, spalvotas – įjungtas.
- Praleista būsena kartojasi: „Televizorius dega. Ir routeris.“ – dega abu, dvi dalys su ta pačia būsena.
- Po taisymo pasakyta, kad internetas veikia, nors ir viename įrenginyje, yra restored=yes.
- Jei klientas pats atšaukia, ką pasakė, dėk tik pataisymą, o ne atšauktą reikšmę. Jei būsena pasikeitė, galioja paskutinė.
- „Palaukit“ nereiškia nei „pavyko“, nei „nepavyko“. „Nežinau“ nėra „ne“.
- Mandagumas („ačiū“, „mhm“, „gerai“ šalia kito atsakymo) nėra dalis.
Pavyzdys. Klausimas „Ar radote routerį?“, klientas „Radau, bet kur tas laidas? Ir atsiųskit sąskaitą.“:
{"parts": [{"kind": "answer", "about": "routeris", "value": "device_present=found", "quote": "Radau"}, {"kind": "question", "about": "laidas", "value": "kur laidas", "quote": "kur tas laidas"}, {"kind": "request", "about": "sąskaita", "value": "atsiųsti sąskaitą", "quote": "atsiųskit sąskaitą"}]<<extra_example>>}
<<extra_rules>>
