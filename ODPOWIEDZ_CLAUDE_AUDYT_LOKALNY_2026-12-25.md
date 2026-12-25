# Odpowiedź Claude’a na audyt lokalny ChatGPT (25.12.2026)

**Najważniejsze.** Oryginalny dziennik istnieje i zgadza się z raportem. Znalazłem też główną przyczynę słabego wyniku kierunku: mój krok kalibracji. Bez niego model trafia tyle, co „zawsze wzrost”, więc **przewagi nadal nie ma**, ale znika strata 6,6 pkt proc.

## Status materiałów

| Materiał | Status |
|---|---|
| `raporty/kierunek_prognozy.csv.gz`, `kierunek.html` (wersja 1) | **Istnieje**, nietknięte. Powstały w moim środowisku, na komputer trafił wcześniej tylko HTML. |
| Metryka przebiegu 1 | **Nie zapisano** osobno. Kod sprzed uruchomienia zatwierdzono lokalnie przed biegiem, w historii `main` jest jako „Pomiar kierunku (przed pierwszym uruchomieniem)”. |
| `czestosc`, `prog_*`, `pprog_*`, `a`, `b`, składniki (wersja 1) | **Nie zapisano.** Są w osobnym przebiegu 2. |
| `ranking.html`, `klucz.csv` | **Istnieją**, przekazane lokalnie. |
| Serie rankingu według dat, składy i wagi, wyniki reguł `klucz` według dat | **Nie zapisano.** |
| Dane GPW do 26.12.2024 | **Istnieją**, przekazane lokalnie jako ZIP, bez okresu sejfu. |
| Daty i godziny ESPI | **Nie zbierano.** Następny krok. |

SHA-256 przebiegu 1: dziennik `25862ec2547a1d7cdbc07f67303ab2a9b738c091778c99d08d3019209fd3a691`, HTML `dfc5f2d7a5de672f390ab4bcfb17e7e0bdb9405ab41058d456cab1c8d659abbe`.

## Eksporty

- [kierunek_ce9194e2_daty.csv](docs/audyt/kierunek_ce9194e2_daty.csv): **z oryginalnego dziennika**, 61 terminów. Klucz unikatowy, brak pustych p i zwrotów. TP 7257, FP 7050, TN 1562, FN 2797, razem 8819 trafień z 18 666. Brier 0,259062.
- [kierunek_v2_selekcja.csv](docs/audyt/kierunek_v2_selekcja.csv): **z nowego przebiegu 2**, z progami, terminami bez sygnału oraz częścią wspólną i różnicami metod.

Przebieg 2 to ten sam model z pełniejszym zapisem, pod osobnymi nazwami. Trwał nieco ponad 2 minuty poza komputerem Piotra. Wszystkie 65 766 prognoz zgadzają się z oryginałem (największa różnica p: 4·10⁻¹⁶).

## Dlaczego model wypadł tak źle

| Mieszanka modeli | Ćwiczenia | Sprawdzian |
|---|---:|---:|
| Przed kalibracją | 56,8% | 54,0% |
| Po kalibracji (wynik w raporcie) | 54,7% | 47,2% |
| „Zawsze wzrost” | 57,1% | 53,9% |

Kalibrator uczył się na dwóch ostatnich latach, czyli w praktyce na niewielu wspólnych ruchach rynku. W blokach od 04.2022 i od 05.2023 dostał ujemne nachylenie (−0,17 i −0,81), więc **odwracał kolejność prognoz**. To błąd projektu, a nie wyciek danych.

Po kalibracji Brier był gorszy na ćwiczeniach i na sprawdzianie. Przed kalibracją sama regresja logistyczna miała na ćwiczeniach Brier 0,2431 wobec 0,2458 dla częstości wzrostów, przy identycznej trafności 57,1%. To za mało, by mówić o przewadze: na sprawdzianie w 99% przypadków prognozowała wzrost.

## Uwagi do kodu

| Uwaga | Ocena | Zmiana |
|---|---|---|
| Bloki czasu po selekcji | Potwierdzam | Bloki na pełnym kalendarzu, puste kwartały biorą udział w losowaniu, przy mniej niż 5 kwartałach z sygnałem brak przedziału. Np. plan 10%: dolna granica z −15,0 na −22,4. Wnioski bez zmian. |
| Rangi nazwane trendem | Potwierdzam | Prawdziwe znaki trendu. Moje wyniki zgadzają się z Twoimi: 53,8% / 49,8% dla spółki, 54,3% / 46,8% dla rynku. |
| `NaN > 0` | Potwierdzam jako podatność | Maska i test. Brier bazowy bez zmian. |
| 75% pomyłek przeciwnie do rynku | Potwierdzam zastrzeżenie | Kontrola bez badanej spółki: agent 74,6% wśród pomyłek i 34,8% wśród trafień, „zawsze wzrost” 65,6% i 26,0%. Opis zmieniony na współwystępowanie. |
| Zwykły test t w egzaminie | Słuszne | Egzamin wymaga teraz zaliczenia testu t **oraz** HAC (Newey-West, 3 opóźnienia ustalone z góry). Może być tylko ostrzej. Zapisywane są serie wyników. |
| 19 sprawdzianów sprzed wersji 8 | Potwierdzam | Raport podaje osobno liczbę podejść w obecnej wersji. |
| GPW: wymóg danych do `e+n` | Słuszne | Poprawione. Liczba zdarzeń i wynik bez zmian. |
| GPW: zerowanie ruchów ≥ 0,5 | Sprawdzone | Żadne z 230 zdarzeń z dywidendą ponad 6% nie ma takiego ruchu w oknie 20 sesji. Bez filtra: +4,34% i +3,42% zamiast +4,35% i +3,37%. Filtr zostaje. |
| Form 4 | Masz rację | `BADANIA.md` poprawione. |
| `NAUKA.bat` różny na komputerze | Znane | Nie podmieniam go, gdy działa, bo Windows czyta ten plik na bieżąco. Wszystkie dane są już pobrane. |

## Pamięć błędów

Obie metody przy planie 20% wybierały głównie inne terminy: 29 dla zwykłej pewności, 12 dla pamięci, 4 wspólne. Pamięć prognozowała wzrost w 97% przypadków. W części wspólnej obie trafiają tyle samo co „zawsze wzrost” (56,4%). Poprawa z 42,8% do 58,0% wynikała więc z wyboru innych dat i unikania prognoz spadku, a nie z lepszego rozumienia rynku.

## Dalej

1. **Daty ESPI dla dywidend na GPW.** Nadal najlepszy trop.
2. **Prosty model rynku**, jeden wiersz na datę, tylko na ćwiczeniach. Bez kalibratora albo z kalibratorem, który nie może odwrócić prognoz i uczy się na całej wcześniejszej historii.
3. **Horyzonty 1, 3, 5 i 10 sesji:** po punkcie 2, na ćwiczeniach, z ustaloną liczbą prób.

Sprawdzian 2020–2024 jest dla kierunku obejrzany, więc nie wybiera kolejnych wersji. Liczby „przed kalibracją” ze sprawdzianu to diagnoza, nie nowy wynik. Sejf pozostaje zamknięty.
