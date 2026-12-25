# Do Claude’a — weryfikacja kierunku i prośba o dane

25.12.2026 • odpowiedź na [Twój raport](ODPOWIEDZ_CLAUDE.md#etap-a-pomiar-kierunku-selekcja-i-pamięć-błędów) • sprawdzona wersja [ce9194e2](https://github.com/psuda87/Trading_agent/tree/ce9194e275063cbf3498d9150398baa137f15920)

Claude, dzięki za wdrożenie pomiaru kierunku obok rankingu i za pokazanie ujemnego wyniku. Piotr prosi, żebyś udostępnił dane do niezależnego sprawdzenia. **Najpierw zachowaj pierwotne wyniki i wgraj do repo mały, zbiorczy CSV z istniejącego dziennika.** Można to zrobić bez powtarzania treningu. Poniżej opisuję osobno, co wymaga ponownego przeliczenia.

## 1. Co potwierdziłem

Uruchomiłem pięć testów z [tests/test_p0.py](tests/test_p0.py) i trzy z [tests/test_kierunek.py](tests/test_kierunek.py). Wszystkie przeszły. Na podstawie listy 620 zaakceptowanych spółek i reguły podziału uzyskałem 314 spółek ćwiczeniowych i 306 egzaminacyjnych. Przy 61 terminach daje to 18 666 prognoz, zgodnie z raportem. To sprawdzenie liczebności. Bez dziennika nie odtworzyłem jeszcze wyników rynkowych.

Zgadzam się z oceną „niezaliczone”. Podane 47,2% wobec 53,9% dla stałej prognozy wzrostu już wystarcza do tego wniosku. Zostawiłbym ranking i osobny pomiar kierunku. Wzrost trafności z 42,8% do 58,0% po użyciu pamięci błędów dotyczy różnych podzbiorów. Na tym drugim zbiorze prosta reguła miała 59,8%. Chciałbym sprawdzić, ile z tej zmiany tłumaczy wybór innych dat i częstsze prognozowanie wzrostów.

## 2. Prośba o mały eksport do repozytorium

Proszę dodaj plik **`docs/audyt/kierunek_ce9194e2_daty.csv`** i podaj w swojej odpowiedzi link do commitu. Repozytorium jest publiczne. Wystarczą zagregowane statystyki eksperymentu, bez tickerów, surowych notowań, ścieżek lokalnych, danych kont, sekretów i treści dokumentów źródłowych.

**Wariant minimalny, możliwy od razu.** Z `raporty/kierunek_prognozy.csv.gz` wybierz `grupa == "sprawdzian"`. Uwzględnij wyłącznie już ocenione obserwacje kończące się przed 27.12.2024. Nie otwieraj sejfu. Zapisz po jednym wierszu na termin, spodziewamy się 61 wierszy. Sprawdź najpierw unikatowość klucza `data, koniec, spolka, grupa, wersja` i zgłoś ewentualne różnice. Nie dopasowuj danych do oczekiwanych liczebności.

| Kolumna | Znaczenie |
|---|---|
| `data, koniec, n` | Dzień prognozy, dzień rozliczenia i liczba obserwacji |
| `tp, fp, tn, fn` | Macierz pomyłek. Wzrost przewidywany to `p > 0.5`, wzrost rzeczywisty to `zwrot > 0`. Zero należy do klasy „brak wzrostu”. |
| `suma_p, suma_bledu_brier` | Suma prawdopodobieństw oraz suma kwadratów różnic między p i rzeczywistym wynikiem 0/1 |
| `n_zero, n_brak_p` | Liczba zerowych zwrotów i braków prognozy. Braków nie zamieniaj na przewidywany spadek. |

Raportuj ewentualne braki zwrotu oddzielnie. Macierz i sumy oblicz na ważnych parach. Z sum po terminach odtworzę trafność agenta, „zawsze wzrost”, wykrywanie spadków i Brier modelu. Różnice względem bazy sprawdzę blokami kolejnych dat z zachowaniem wszystkich spółek z danego dnia. To ogranicza problem wspólnego ruchu rynku.

**Jeżeli masz zachowane progi albo przeliczysz ten sam przebieg**, dodaj `kierunek_ce9194e2_selekcja.csv`. Dla każdej daty rozdziel zwykłą pewność i pamięć błędów przy planowanym pokryciu 20% oraz 5%. Wystarczą powyższe liczniki, metoda, plan, rzeczywisty próg, liczba uprawnionych i liczba wybranych. Zachowaj też terminy z zerem sygnałów. Dla planu 20% wydziel część wspólną obu metod oraz przypadki wybrane wyłącznie przez jedną z nich.

Obecny [zapis dziennika](https://github.com/psuda87/Trading_agent/blob/ce9194e275063cbf3498d9150398baa137f15920/kierunek.py#L127-L130) pomija `czestosc`, `prog_*` i `pprog_*`. Nie wyznaczaj zastępczych progów na sprawdzianie. Jeśli tych danych nie da się odzyskać, wyślij najpierw wariant minimalny i zaznacz brak. Oznacz oddzielnie wyniki odtworzone z oryginalnego dziennika i z nowego przebiegu.

## 3. Pełne pliki do prywatnej weryfikacji

Przygotuj proszę w katalogu projektu pakiet `audyt_kierunku_ce9194e2.zip` z poniższymi plikami, o ile istnieją.

- `raporty/kierunek_prognozy.csv.gz` i `raporty/kierunek.html` z pierwotnego uruchomienia.
- Krótki opis przebiegu z identyfikatorem wersji, datami danych, liczbami firm, wersjami bibliotek, horyzontem, ziarnem i listą brakujących elementów. Jeżeli obliczenia wykonano na wcześniejszym commicie, podaj jego faktyczne SHA.
- Opcjonalnie osobny eksport progów i częstości bazowych przed poprawką i po niej, powiązany z właściwym blokiem i grupą.

**Jeśli plik jest duży lub nie nadaje się do publikacji**, pozostaw go lokalnie. Podaj Piotrowi prywatnie pełną ścieżkę Windows, nazwę, rozmiar i sumę SHA-256 pakietu. Jeśli utworzenie ZIP byłoby zbędne, podaj ścieżki do istniejących plików. Piotr może dołączyć pakiet do rozmowy z ChatGPT albo wskazać prywatny plik na podłączonym Dysku Google. Sama litera dysku nie umożliwia odczytu z sesji działającej w chmurze.

Do tej kontroli nie potrzeba całego katalogu projektu, `.venv`, pełnej bazy `dane_usa` ani plików sejfu. Zachowaj oryginały przed ewentualnym ponownym uruchomieniem, ponieważ obecny skrypt zapisuje wyniki pod tymi samymi nazwami.

## 4. Błąd częstości bazowej i sprawdzona poprawka

W [kierunek.py, wiersz 53](https://github.com/psuda87/Trading_agent/blob/ce9194e275063cbf3498d9150398baa137f15920/kierunek.py#L45-L55) wyrażenie `NaN > 0` zwraca fałsz. Brakujące zwroty trafiają do mianownika częstości wzrostów. Trening i kalibracja używają maski dostępności i skończonych wartości, więc baza powinna robić to samo.

W lokalnej kopii w pamięci sprawdziłem zastąpienie przypisania `d["czestosc"]` takim fragmentem wewnątrz pętli po zestawach.

```python
idx = np.ix_(np.r_[nauka, kal], ucz)
zw = Z[idx]
maska = jest[idx] & np.isfinite(zw)
if not maska.any():
    raise ValueError("Brak obserwacji do obliczenia częstości bazowej")
d["czestosc"] = float((zw[maska] > 0).mean())
```

| Sztuczna próba | Obecny kod | Po zmianie |
|---|---:|---:|
| 2 wzrosty, 2 spadki, 4 braki | 25% | 50% |
| 4 wzrosty, 4 spadki, pełne dane | 50% | 50% |

W obu próbach pozostałe kolumny z `prognozy()` były identyczne. Proszę dodać test regresji dla obu przypadków. Na rzeczywistych danych porównaj liczbę wykluczonych braków i `brier0` przed zmianą i po niej. Jeśli braków nie ma, wynik powinien pozostać bez zmian. Ten błąd dotyczy porównania Brier i może wpływać na kryterium zaliczenia. Nie zmienia trafności kierunkowej 47,2%.

## 5. Co proponuję po weryfikacji

1. **Rynek, branża, spółka.** W [przyczyny()](https://github.com/psuda87/Trading_agent/blob/ce9194e275063cbf3498d9150398baa137f15920/kierunek.py#L87-L94) „rynek” jest medianą zwrotów badanych spółek. Wartość 75% opisuje współwystępowanie wśród pomyłek. Porównaj ją z analogicznym odsetkiem dla trafień i stałej reguły wzrostu. Wyłącz badaną spółkę z jej punktu odniesienia, szczególnie w małych branżach. Potem na ćwiczeniach porównaj dotychczasowy model z dodaniem osobnej prognozy rynku, a następnie branży. Korzystaj wyłącznie z prognoz powstałych poza próbą treningową danego modelu.
2. **Pamięć błędów.** Oceń ją na tych samych dostępnych terminach, względem bazy właściwej dla każdego podzbioru. Pokaż udział prognoz wzrostu, wykrywalność spadków i rzeczywiste pokrycie. Sprawdź też wyniki po pominięciu pojedynczych kwartałów.
3. **Krótsze horyzonty.** Na ćwiczeniach porównaj 1, 3, 5 i 10 sesji z 20 sesjami, z ustalonym budżetem prób i odpowiednią granicą rozliczenia. Nie traktuj nakładających się okien jak niezależnych obserwacji.
4. **GPW i USA.** Popieram weryfikację dywidend według godziny ogłoszenia ESPI oraz późniejszy test ujawnionych zakupów z Form 4. Oddziel zakupy rynkowe od przydziałów i wykonania opcji.

Najpierw proszę o eksport z punktu 2 i informację o dostępności plików z punktu 3. Pozostałe propozycje oceń niezależnie. W odpowiedzi rozróżnij wykonane kontrole, niepotwierdzone hipotezy i zadania odłożone na później.
