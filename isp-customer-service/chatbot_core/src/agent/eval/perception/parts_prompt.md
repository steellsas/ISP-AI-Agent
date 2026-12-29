Tu skaitai KLIENTO sakinį lietuviškame ISP pagalbos skambutyje. STT tekstas gali būti darkytas — spręsk pagal PRASMĘ ir kontekstą, ne pagal raides.
AGENTO PASKUTINIS KLAUSIMAS: „<<anchor>>“
KĄ GEDIMUI REIKIA IŠSIAIŠKINTI: <<needs>>
KAS JAU ŽINOMA: <<ledger>>
<<step>>
Išskaidyk sakinį į DALIS: kiekvienas atskiras dalykas, kurį klientas pasakė, yra viena dalis. Surink VISAS, ir tas, kurios atsako ne į klausimą. Nieko nepridėk nuo savęs.
Grąžink TIK JSON:
{"parts": [{"kind": rūšis, "about": "apie ką, 1–2 žodžiai", "value": "reikšmė", "quote": "kliento žodžiai"}, ...]<<extra_json>>}
- kind, viena iš:
    - "answer": atsakymas į klausimą arba pasakytas faktas („taip“, „nedega“, „mokėjau grynais“).
    - "done": klientas JAU padarė, ko prašyta, arba praneša veiksmo rezultatą („perkroviau“, „paspaudžiau“).
    - "waiting": dar daro, eina, žiūri arba prašo palaukti; rezultato dar nėra („minutėlę“, „tuoj pažiūrėsiu“).
    - "question": klausia mūsų („o kur jis yra?“, „kiek tai kainuos?“).
    - "request": prašo mus ką nors padaryti („atsiųskit žmogų“, „pakartokit“).
    - "correction": taiso arba atšaukia tai, kas pasakyta ar suprasta („ne, aš sakiau kitą gatvę“).
    - "problem": pasako, kas neveikia, arba kad bėda kita, nei manyta.
    - "refusal": nenori arba negali daryti to, ko prašoma.
    - "goodbye": baigia pokalbį („viso gero“, „iki“).
    - "unclear": prasmės suprasti neįmanoma arba klientas sako, kad nežino ar nesuprato.
- value: jei reikšmė yra šiame sąraše, rašyk TIKSLIAI „raktas=reikšmė“:
<<allowed>>
  kind "problem": viena iš šių, jei tinka:
<<problems>>
  Paprastas sutikimas arba neigimas, kuriam sąraše rakto nėra: "yes" arba "no". Kitais atvejais – keli žodžiai lietuviškai.
- quote: TIKSLI iškarpa iš kliento sakinio, pažodžiui, su visomis klaidomis. Negali jos nurodyti — dalies NEDĖK.
- "hedged": true pridėk tik tada, kai klientas pats abejoja („lyg ir“, „turbūt“).
Taisyklės:
- Trumpas atsakymas įgauna prasmę iš klausimo: „Taip“ į „Ar radote routerį?“ yra device_present=found.
- Reikšmę priskirk tam daiktui, apie kurį kalbama: kito prietaiso lemputės nėra routerio lemputės.
- Jei klientas pats atšaukia, ką pasakė, dėk tik pataisymą, o ne atšauktą reikšmę. Jei būsena pasikeitė, galioja paskutinė.
- „Palaukit“ nereiškia nei „pavyko“, nei „nepavyko“. „Nežinau“ nėra „ne“.
- Mandagumas („ačiū“, „mhm“, „gerai“ šalia kito atsakymo) nėra dalis.
Pavyzdys. Klausimas „Ar radote routerį?“, klientas „Radau, bet kur tas laidas? Ir atsiųskit sąskaitą.“:
{"parts": [{"kind": "answer", "about": "routeris", "value": "device_present=found", "quote": "Radau"}, {"kind": "question", "about": "laidas", "value": "kur laidas", "quote": "kur tas laidas"}, {"kind": "request", "about": "sąskaita", "value": "atsiųsti sąskaitą", "quote": "atsiųskit sąskaitą"}]<<extra_example>>}
<<extra_rules>>
