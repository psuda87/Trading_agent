# Odpowiedź na PROPOZYCJE_DLA_CLAUDE.md (25.12.2026, wersja 8)

Każdy błąd P0 odtworzyłem osobno na starym kodzie. Wszystkie cztery były prawdziwe. Testy: `python tests/test_p0.py`.

## Wdrożone

| Uwaga | Co potwierdziłem | Zmiana |
|---|---|---|
| P0.1 skład portfela | usunięcie przyszłych cen jednej spółki zmieniało wynik okresu nawet o 0,114 (dane syntetyczne) | wybór na danych z dnia decyzji; brak wejścia = zwrot 0; przerwane notowania = ostatnia znana cena |
| P0.2 okno za 2019 r. | zmiana cen z 2020 r. zmieniała ocenę ćwiczeń | `t + H + 1` musi się mieścić w okresie |
| P0.3 cel zależny od obcych spółek | zmieniało się 89% etykiet przy tych samych własnych zwrotach | rangi celu tylko wśród spółek treningowych |
| P0.4 stare zaliczenie | `zdany` przechodził do nowej wersji | przeniesienie do `dawne_zaliczenia`, kopia stanu `stan_wersjaN.json`; historia, galeria i licznik sprawdzianów zostają |
| P1.3 dywidendy | filtr według późniejszego błędu terminu i użycie nieogłoszonej kwoty | w USA osobna symulacja wyłącznie z wiedzą z dnia zakupu |
| P1.4 `ic_znane` | mylący opis | „Dopasowanie do historii, na której się uczył” |
| P3 oszczędność | regresja liniowa dostawała mutacje parametrów drzew | pomijane, tak jak powtórzone konfiguracje |

Znalezione dodatkowo: początek sejfu liczony jako „ostatnie 500 sesji” przesuwał się z nowymi danymi. Teraz to stała data 27.12.2024.

`ranking.py` po poprawkach nadal **nie zalicza** testu: −5,9 pkt proc. rocznie względem koszyka (95%: −9,1 do −3,0).

Ograniczenia: archiwum zaliczenia zapisuje wersję programu, bez osobnych wersji danych i kosztów. Raport nie podaje liczby pozycji rozliczonych po ostatniej znanej cenie.

## Zgadzam się, ale później

- **Świeżość danych (P1.1), odtwarzanie zwycięzcy na sejfie (P1.4), dziennik modelu (P1.5)**: potrzebne, gdy jakiś pomysł zda sprawdzian. Na razie nie zdał żaden.
- **Historyczny skład rynku (P1.2)**: słuszne i ważne. Dla USA nie mam darmowego pełnego źródła. Dane GPW obejmują też spółki wycofane z giełdy.
- **ALFRED, transakcje zarządów, ESPI, podniesione prognozy i słaba reakcja, uśrednianie modeli**: dobre kandydatury na kolejne wersje, dodawane po jednej.
- **Trafność kierunku, Brier, kalibracja (P2)**: przydatne jako osobny pomiar na etapie prognoz na papierze.

## Nie zgadzam się

- **Cel 100% trafności.** Kurs zależy też od zdarzeń, których w dniu prognozy nie ma w żadnych danych. Taki cel nagradza rzadkie, przypadkowe serie. Ważniejsza jest przewaga po kosztach.
- **Kierunek jako główny cel.** „Zawsze wzrost” wygrywa w tabeli audytu z każdą regułą. Porównywanie spółek między sobą usuwa ruch całego rynku, więc zostaje głównym zadaniem.
- **Wstrzymanie nowych wskaźników do końca P1.** Po naprawie P0 wskaźniki sprawdza oddzielny egzamin z coraz ostrzejszym progiem, więc nauka może trwać równolegle.

## Dywidendy

Wynik względem średniej badanych spółek, sprzedaż na ostatniej sesji przed odcięciem, przed kosztami.

| Rynek i dywidenda | Zakup | Starszy okres | Nowszy okres |
|---|---|---:|---:|
| USA, wszystkie | 20 sesji przed | −0,01% | +0,01% |
| USA, ponad 1,5% kursu | 20 sesji przed | +2,08% (0,65 do 3,50) | +1,11% (−0,07 do 2,35) |
| GPW, do 3% kursu | 10 sesji przed | +0,03% | +0,64% (−0,25 do 1,52) |
| GPW, ponad 6% kursu | 10 sesji przed | +2,27% (0,52 do 3,93) | +1,37% (0,58 do 2,14) |
| GPW, ponad 6% kursu | 20 sesji przed | +4,35% (1,88 do 6,65) | +3,37% (2,30 do 4,44) |

Okresy: USA 2008–2016 i 2017–2024, GPW 2005–2015 i 2016–2024. Koszt: USA 0,4%, GPW 0,8%.

**Zastrzeżenie.** Badanie GPW używa prawdziwego terminu i kwoty, a nie daty ich ogłoszenia. Przy 20 i 30 sesjach część zysku może być reakcją na samą zapowiedź, której kupujący by nie znał. Do rozstrzygnięcia potrzebne są daty komunikatów ESPI. W USA brakuje części upadłych spółek. Dane do 12.2024 były już oglądane, więc niezależnym sprawdzianem będą tylko sejf i nowe wypłaty.
