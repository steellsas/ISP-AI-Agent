# T35 – Balso užduotis: ėjimo perdarymas, skilimas ir delsa
Būsena: vykdoma · Šaka: claude/voice-turn-rewind-205562 · Sutarties eilutė: 2.3.5

## Kodėl
Telefono linijoje agentas kartoja jau pasakytą atsakymą (#119: 37 `replaces`; #128: 31), o pavėlavusi antra ASR dalis atkeliauja į jau uždarytą ėjimą (#124). Delsa sumažėjo (p50 1,6 s, p90 3,1 s), bet dar yra ėjimų, kurie trunka ilgiau nei 4 s (maksimaliai 12 s).

## Daroma (du etapai)
1. Diagnozė iš T27 skambučių žurnalų (`isp-customer-service/logs/`, pagrindiniame checkout'e; failų vardai minimi `docs/demo/DERINIMO_RADINIAI.md` eilutėse 119, 124, 128):
   - kada vyksta rewind ir kodėl ankstesnis atsakymas pakartojamas;
   - kas įvyko #124 atveju („Ne, Tomas.“ + „Ne, Tomas, mano vardas.“ su `replaces 0`);
   - kur susidaro ilgesnė nei 4 s delsa (ASR, LLM ar TTS).
   Rezultatą parodyk Andriui kartu su pataisymų planu ir LAUK pritarimo.
2. Pataisymai: po rewind'o nekartoti to, kas jau išgirsta; vėluojančią to paties sakinio dalį sujungti su ankstesne, o ne laikyti nauju ėjimu; delsos priežastis taisyti tik tas, kurios pigios, o kitas užrašyti kaip skolą.

## Nedaroma
Variklio taisyklės ir supratimo sluoksnis (#124 atsakymo rūšis jau sutvarkyta T31), promptai, ASR ar TTS tiekėjo keitimas.

## Atlikta, kai
- [ ] testai: rewind nekartoja atsakymo; vėluojanti dalis sujungiama su ankstesne;
- [ ] delsos ataskaita (p50/p90 ir >4 s priežastys) įrašyta į STATUS.md arba ARCHITECTURE.md;
- [ ] pytest ir ruff žali; `--voice` eval paleidžia Andrius;
- [ ] tikras patikrinimas bus kitame gyvame rate (#119 ir #128 lieka atviri, kol jis neįvyks).

## Sprendimai eigoje
## Rezultatas
