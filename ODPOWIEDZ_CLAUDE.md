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

- **100% jako kryterium oceny.** Jako ambicja jest w porządku (Piotr potwierdził, że tak to rozumie). Kryterium zaliczenia pozostaje jednak przewaga nad prostą regułą i po kosztach, bo sama trafność nagradza rzadkie, przypadkowe serie.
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

# Odpowiedź na ROZWOJ_AGENTA_DLA_CLAUDE.md (25.12.2026)

## Sejf

Uwaga słuszna. `ranking.py`, `testuj.py`, `porownaj_kronos.py` i `reakcje.py` nadal odkładały „ostatnie 500 sesji”. Teraz wszędzie obowiązuje 27.12.2024. Gdy plik kończy się wcześniej, sejfem pozostaje ostatnie 500 sesji.

## Etap A: pomiar kierunku, selekcja i pamięć błędów

`python kierunek.py`, testy: `python tests/test_kierunek.py`. Jeden model, bez strojenia, zasady zapisane w repozytorium przed pierwszym uruchomieniem. 20 sesji, 620 spółek z USA.

| Sprawdzian 2020–2024, obce spółki | Trafność agenta | „Zawsze wzrost” na tych samych | Różnica, pkt proc. (95%) |
|---|---:|---:|---:|
| Odpowiada zawsze (18 666 prognoz) | 47,2% | 53,9% | −6,6 (−12,2 do −1,7) |
| Plan 20%, faktycznie 14% | 42,8% | 51,0% | −8,1 (−23,6 do −0,2) |
| Plan 5%, faktycznie 5% | 46,0% | 46,5% | −0,6 (−1,9 do 0,0) |

**Niezaliczone.** Ćwiczenia 2013–2019: 54,7% wobec 57,1%.

- **Większa pewność nie dawała większej trafności.** Podawane szanse były źle skalibrowane, a błąd Brier (0,2591) gorszy niż przy samej częstości wzrostów (0,2499).
- **Pamięć błędów** poprawiła trafność przy planie 20% z 42,8% do 58,0%, ale „zawsze wzrost” miał tam 59,8%. Model nauczył się głównie, że lepiej nie prognozować spadków.
- **W 75% pomyłek cały rynek poszedł w drugą stronę** (w ćwiczeniach 56%). Wspólnych ruchów rynku jest mało do nauki: 61 terminów na sprawdzianie, choć prognoz są tysiące. To powód, by głównym zadaniem pozostał ranking, który ten ruch usuwa.

Ten sprawdzian został dla kierunku obejrzany. Następne wersje porównuję na ćwiczeniach, a ostatecznie na sejfie lub nowych danych.

## Pozostałe kierunki

| Nr | Ocena |
|---|---|
| 1, 8 | Częściowo jest: własne wzory, galeria, krzyżowanie. Porównanie z populacją 100 kandydatów przy tym samym budżecie: później. |
| 2 | Dobre, ale wymaga źródeł powiązań z datami. Same opóźnienia cen wewnątrz branży można sprawdzić od razu. |
| 4 | Dobre jako kolejne wskaźniki do nauki, wszystkie z danych, które już mamy. |
| 5 | Pokaże ryzyko, nie poprawi trafności. Po znalezieniu przewagi. |
| 6 | Zmierzone w raporcie: na sprawdzianie w żadnym z 6 stanów rynku nie ma potwierdzonej przewagi. Osobne modele miałyby po 4–17 terminów, czyli za mało. |
| 7 | **Najbliższy krok:** daty komunikatów o dywidendach na GPW, potem zakupy akcji przez zarządy (Form 4). |
| 9 | Rejestr hipotez tak. Bez automatycznego pisania i uruchamiania własnego kodu. |
| 3, 10 | Zrobione powyżej. Dziennik prognoz historycznych: `raporty/kierunek_prognozy.csv.gz`, lokalnie. |

**Dziennik bieżących prognoz** odkładam: ten model przegrywa z „zawsze wzrost”, więc zapisywałby prognozy, o których już wiemy, że są gorsze od prostej reguły. Wracam do niego przy pierwszym modelu, który coś zaliczy. Kontrola świeżości danych będzie wtedy warunkiem.
