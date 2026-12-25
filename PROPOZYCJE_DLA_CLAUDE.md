# Trading_agent • propozycje po audycie z 25.12.2026

**Dla Claude’a i osób rozwijających projekt.** Audyt dotyczy [wersji a6f4b598](https://github.com/psuda87/Trading_agent/tree/a6f4b59890826a634b6ffcc639ff6bd8d1bd4845). To lista propozycji do oceny. Sprawdź najpierw, co zmieniło się od audytu. Linki do kodu prowadzą do badanej wersji.

**Cel badawczy** to jak najwyższa trafność kierunku kursu na nowych danych, docelowo 100%. Każdy wynik powinien podawać liczbę prognoz, liczbę pominiętych okazji i wynik prostej reguły na tych samych datach. Seria bez pomyłek nie gwarantuje kolejnych trafień.

**Pierwszy proponowany zakres wdrożenia** obejmuje cztery testy regresji i poprawki P0. Dopiero po ich przejściu warto porównać modele. Zachowaj historię eksperymentów, dzienniki i istniejące tryby pracy. Do sprawdzenia P0 wystarczą dane syntetyczne. Nie trzeba otwierać sejfu ani wykonywać zleceń.

## P0. Naprawić wiarygodność testów

### 1. Wybrać skład portfela, zanim poznamy przyszłe zwroty

- **Miejsca** — [ranking.ocen](https://github.com/psuda87/Trading_agent/blob/a6f4b59890826a634b6ffcc639ff6bd8d1bd4845/ranking.py#L102-L116) i [ucz_sie.przebieg](https://github.com/psuda87/Trading_agent/blob/a6f4b59890826a634b6ffcc639ff6bd8d1bd4845/ucz_sie.py#L251-L260).
- **Odtworzono** — obie ścieżki filtrują kandydatów według dostępności przyszłego zwrotu. W próbie z 11 spółkami zamiana wyniku lidera z -50% na brak danych zmieniła wynik portfela z -25,2% na -0,2% przy identycznych prognozach.
- **Zmiana** — wydziel wybór kandydatów, wag i składu odniesienia na podstawie danych dostępnych w dniu decyzji. Zapisz je przed rozliczeniem. Ustal osobne reguły dla braku wejścia, zawieszenia, przejęcia i wycofania z giełdy. Nie zastępuj po cichu spółki następną z rankingu. Pokaż liczbę nierozliczonych pozycji.
- [ ] **Test** — zmiana samych przyszłych wyników, także na NaN, nie zmienia decyzji, wag początkowych ani początkowego koszyka odniesienia. Wynik rozliczenia może się zmienić. Sprawdź też wariant z buforem.

### 2. Zamknąć całe okno wyniku w okresie ćwiczeń

- **Miejsca** — [definicja zwrotu](https://github.com/psuda87/Trading_agent/blob/a6f4b59890826a634b6ffcc639ff6bd8d1bd4845/ucz_sie.py#L161-L169) i [daty decyzji](https://github.com/psuda87/Trading_agent/blob/a6f4b59890826a634b6ffcc639ff6bd8d1bd4845/ucz_sie.py#L230-L245).
- **Odtworzono** — decyzja z 31.12.2019 może jeszcze wejść do ćwiczeń. Jej wejście i wyjście przypadają już w 2020 r. Podmiana tego zwrotu zmieniła ostatnią ocenę dla każdego H z zestawu 5, 20, 60.
- **Zmiana** — dla wejścia na zamknięciu t+1 i wyjścia t+H+1 ostatnia decyzja musi spełniać `t + H + 1 <= ostatnia_sesja_okresu`. Przy końcu włącznie wyznacz indeks ostatniej sesji przez `dni.searchsorted(do, side="right") - 1`. Zastosuj zasadę również dla przesuniętych startów i granicy sejfu. Osobno sprawdź, czy etykiety treningowe dojrzały przed każdą predykcją.
- [ ] **Test** — modyfikacja danych po granicy ćwiczeń nie zmienia ocen ćwiczeń. Sprawdź wszystkie trzy H, koniec w dzień wolny i przypadek dokładnie na granicy.

### 3. Odizolować spółki egzaminacyjne od celu treningowego

- **Miejsca** — [budowanie C](https://github.com/psuda87/Trading_agent/blob/a6f4b59890826a634b6ffcc639ff6bd8d1bd4845/ucz_sie.py#L161-L169) i [pobieranie etykiet](https://github.com/psuda87/Trading_agent/blob/a6f4b59890826a634b6ffcc639ff6bd8d1bd4845/ucz_sie.py#L240-L245).
- **Odtworzono** — zmiana przyszłych cen 16 obcych spółek zmieniła 18 z 24 rang C spółek ćwiczeniowych. Ich własne zwroty Y i cechy do dnia decyzji pozostały identyczne.
- **Zmiana** — w ścisłym teście transferu licz rangi celu po wybraniu kolumn treningowych danego podziału, osobno dla każdej daty. Zachowaj NaN i dotychczasowe zasady remisów. Bieżące wskaźniki rynku mogą pozostać wspólne, jeśli rzeczywiście były dostępne w dniu decyzji.
- [ ] **Test** — zmiana przyszłych zwrotów wyłącznie grupy testowej nie zmienia etykiet przekazanych do treningu ani prognozy dla ustalonego wejścia. Po refaktoryzacji badaj etykiety pobrane przez model, nawet jeśli zniknie tablica C.

### 4. Powiązać zaliczenie z wersją eksperymentu

- **Miejsca** — [Stan](https://github.com/psuda87/Trading_agent/blob/a6f4b59890826a634b6ffcc639ff6bd8d1bd4845/ucz_sie.py#L294-L302), [ustawianie statusu](https://github.com/psuda87/Trading_agent/blob/a6f4b59890826a634b6ffcc639ff6bd8d1bd4845/ucz_sie.py#L329-L335) i [raport](https://github.com/psuda87/Trading_agent/blob/a6f4b59890826a634b6ffcc639ff6bd8d1bd4845/ucz_sie.py#L354-L358).
- **Odtworzono** — po przejściu z wersji 6 na 7 pole `zdany` zawierało wynik wersji 6.
- **Zmiana** — archiwizuj wynik wraz z wersją modelu, danych, cech, kosztów i podziału. Po zmianie warunków usuń aktywne zaliczenie, zachowując historię i licznik prób na tym samym sprawdzianie.
- [ ] **Test** — migracja zachowuje stare wyniki, raport wymaga nowego zaliczenia, a kolejne uruchomienie tej samej wersji nie usuwa aktualnego sukcesu.

## P1. Od danych historycznych do prognoz na papierze

1. **Świeżość danych.** [NAUKA.bat](NAUKA.bat) sprawdza głównie istnienie plików, [pobierz_spolki.py](pobierz_spolki.py) używa lokalnego archiwum, a [ucz_sie.py](ucz_sie.py) wczytuje dane przed pętlą. Kontroluj datę zamkniętej sesji według kalendarza rynku, pokrycie spółek i czas dostępności każdego źródła. Pobieraj tylko zmienione dane, sprawdzaj kompletność także dywidendy.csv i podmieniaj spójny zestaw atomowo. W razie braku kluczowych cen zapisz przyczynę wstrzymania sygnału.
2. **Historyczny skład rynku.** W [spolki_wybor.csv](spolki_wybor.csv) na 1400 kandydatów 620 ma status „ok”, dla 685 brakuje aktualnego dopasowania symbolu, 51 ma zbyt krótką historię cen, 44 za mało raportów. Nie przypisuj wszystkim brakom bankructwa. Odtwarzaj identyfikatory, okresy ważności tickerów i zdarzenia kończące notowania. Do czasu uzupełnienia danych pokazuj ograniczenia doboru próby.
3. **Dostępność informacji.** Zachowaj opóźnienie raportów SEC. Zapisuj moment publikacji i pierwszego pobrania. Dla makro sprawdź historyczne wersje [ALFRED](https://fred.stlouisfed.org/docs/api/fred/alfred.html). W [dywidendy.py](dywidendy.py) rozdziel analizę po fakcie od symulacji. W dniu decyzji nie wolno filtrować po późniejszym błędzie terminu ani nieogłoszonej kwocie. Uwzględnij odwołane i przesunięte wypłaty.
4. **Sprawdzian zwycięzcy.** Obecne tryby `--sejf` w [testuj.py](testuj.py) i [ranking.py](ranking.py) dotyczą innych modeli. Dodaj odtwarzanie konkretnej zwycięskiej konfiguracji i trening na rozliczonych przykładach. W `sprawdzian()` wskaźnik `ic_znane` używa modelu zamrożonego pod koniec 2019 r. również dla wcześniejszych dat. Opisz go jako dopasowanie historyczne albo przelicz rok po roku.
5. **Dziennik.** Wzoruj się na [czytnik/agent.py](czytnik/agent.py). Zapisuj przed wynikiem datę i godzinę, instrument, wersję danych i modelu, horyzont, prawdopodobieństwo, kierunek lub powód odmowy oraz reguły wejścia i wyjścia. Rozliczenia dopisuj bez nadpisywania prognoz. Ponowne uruchomienie nie powinno dublować wpisów. Dzienniki lokalne trzymaj poza publicznym repozytorium.

## P2. Osobno oceniać trzy cele

| Zadanie | Co mierzyć | Punkt odniesienia |
|---|---|---|
| Kierunek kursu | Znak zmiany między t i t+20, z korektą splitów. Jawna reguła dla zera. Wpływ dywidendy pokaż osobno. | Zawsze wzrost, historyczna częstość wzrostów, prosty trend |
| Ranking | Kolejność zwrotów z dywidendami, korelacja rang i przewaga najlepszych 20% firm | Równoważony koszyk dostępny w dniu decyzji |
| Symulacja transakcji | Wejście t+1, wyjście t+H+1, dywidendy, prowizje, spread, poślizg, obrót i maksymalne obsunięcie | Ta sama częstotliwość i porównywalne koszty |

Zacznij od 20 sesji. Horyzonty 1, 5 i 60 badaj oddzielnie. Prowadź równolegle tryb obowiązkowy i tryb z możliwością wstrzymania prognozy. Podawaj liczbę trafień dla wzrostów i spadków, trafność przy pokryciu 100%, 50%, 20% i 10%, błąd Brier oraz kalibrację. Dopasuj progi na wcześniejszej walidacji. Porównuj reguły na identycznych datach i instrumentach. Nie wybieraj po fakcie najładniejszej serii.

Ucz i sprawdzaj chronologicznie. Ustal granice okresów, zanim rozpoczniesz dobór parametrów. Niepewność oszacuj przez losowanie całych bloków czasu ze wszystkimi spółkami razem. Zachowuj rejestr konfiguracji i prób. 500 sesji w testuj.py daje 25 rozłącznych okien po 20 sesji na instrument. Wynik tej próby traci wartość jako niezależny pomiar po dostrajaniu do niej kolejnych wersji.

## P3. Eksperymenty w kolejności rosnącego kosztu

- **Rynek i branża.** Porównaj cechy samej spółki z wersją rozszerzoną o trend indeksu, szerokość rynku, zmienność i zwrot sektora. Wykorzystaj istniejące cechy. Porównaj miesięczną i roczną aktualizację modelu.
- **Reakcja na raport.** Sprawdź, czy po podniesieniu prognoz zarządu i słabej pierwszej reakcji względem branży kurs odrabia różnicę w kolejnych 20 sesjach. Dobierz porównywalne firmy bez podniesienia prognoz. Dodawaj osobno zmianę prognoz, pierwszą zakończoną reakcję i nietypowy obrót. Oddziel późniejsze wyjaśnienia z [reakcje.py](reakcje.py).
- **Transakcje zarządów.** [SEC udostępnia formularze 3, 4 i 5 od 2006 r.](https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets). Archiwum jest kwartalne. Dla bieżących zdarzeń użyj [EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces). Oddziel zakupy rynkowe od przydziałów i wykonania opcji. Zbadaj zakupy kilku osób i odstępstwa od rutyny według dat ujawnienia.
- **Nowe źródła.** Sprawdź zmiany w sekcjach ryzyka sprawozdań. Dla GPW wykorzystaj [komunikaty ESPI](https://www.knf.gov.pl/dla_konsumenta/kampanie_informacyjne/obowiazki_emitentow) z czasem publikacji. SVM może posłużyć jako dodatkowe porównanie. [FINRA](https://syndication.finra.org/content/short-interest-what-it-what-it-not) rozróżnia wolumen krótkiej sprzedaży i stan otwartych pozycji.
- **Modele specjalistyczne.** Osobne moduły dla cen, fundamentów, tekstu, transakcji zarządów, makro, branż i warunków rynku. Zacznij od prostego uśredniania. Ewentualny model nadrzędny ucz tylko na prognozach wygenerowanych poza próbą treningową modeli składowych. Zostaw komponenty, które dają powtarzalną poprawę po kosztach.
- **Oszczędność obliczeń.** Pomiń mutacje parametrów drzew dla regresji liniowej. Buforuj wyniki identycznych konfiguracji przy tej samej wersji danych, podziale, dacie startu i ziarnie. W [klucz.py](klucz.py) dziesięć losowań traktuj jako wstępną kontrolę. Odłóż duże sieci i dalsze mnożenie wskaźników do zakończenia P0 i P1.

## Odtworzenie audytu

[Skrypt diagnostyczny](docs/audyt/Sprawdz_Trading_agent.py) wypisuje wyniki i przykłady P0 dla badanej wersji. To punkt odniesienia do napisania testów z asercjami. Po zmianie funkcji dostosuj wywołania, zachowując warunki testów. Dodatkowe pakiety są potrzebne tylko do odtworzenia audytu.

W katalogu głównym repozytorium, w osobnym środowisku Python 3.12, wykonaj poniższe polecenia.

```bash
python -m pip install -r requirements.txt
python -m pip install arch==9.0.0 bokeh_sampledata==2026.3
python docs/audyt/Sprawdz_Trading_agent.py
```

W audycie użyto NumPy 2.3.5, pandas 2.2.3, scikit-learn 1.8.0, SciPy 1.17.0 i LightGBM 4.7.0. Po instalacji test korzysta z danych pakietów i syntetycznego rynku w katalogu tymczasowym.

| Wariant na 20 sesji | Trafienia | Trafność | Zawsze wzrost na tych samych datach |
|---|---:|---:|---:|
| agent.py, same ceny | 323/596 | 54,2% | 60,7% |
| Tylko zgodny znak wskaźników i formacji | 240/419 | 57,3% | 62,3% |
| Regresja logistyczna na wskaźnikach | 329/596 | 55,2% | 60,7% |
| Regresja z progiem 0,65 lub 0,35 | 133/222 | 59,9% | 63,1% |

S&P 500 i Nasdaq Composite obejmują prognozy i rozliczenia z lat 2002–2017, Apple, IBM i Microsoft z lat 2004–2011, Google z lat 2008–2011. Indeksy używają Close, spółki adj_close. Nie wszystkie daty są niezależne. Na Apple agent trafił 62/88, w tym 1 z 27 spadków. Żadna seria nie spełniła wszystkich kryteriów testuj.py. Błąd Brier regresji wyniósł 0,25204 wobec 0,24349 dla wcześniejszej częstości wzrostów. Niższa wartość jest lepsza.

**Zakres wyników.** To badanie starszych próbek cen i pilotaż bez strojenia. Nie mierzono lokalnego zwycięzcy z nauka/stan.json, czytnika, wariantu z raportami ani rentowności po kosztach. Nie używano prywatnej bazy ani sejfu.

## Wybrane źródła do dalszej oceny

- [Qlib, historyczne wersje danych](https://qlib.readthedocs.io/en/latest/advanced/PIT.html), [DoubleAdapt, kod autorów](https://github.com/SJTU-DMTai/DoubleAdapt) i [Huatai, testy na CSI 300](https://finance.sina.com.cn/stock/stockzmt/2021-02-23/doc-ikftpnny9226595.shtml).
- [Modelowanie stóp zwrotu](https://www.nber.org/papers/w25398), [nietypowe transakcje zarządów](https://www.nber.org/papers/w16454) i [zmiany języka raportów](https://www.nber.org/papers/w25084).
- [WIG20, SVM i NARX](https://www.bankandcredit.nbp.pl/content/2021/05/BIK_05_2021_03.pdf), [Bank Japonii](https://www.boj.or.jp/research/wps_rev/rev_2020/rev20j14.htm), [badanie MOEX](https://www.finance-man.ru/index.php/journal/article/view/3049) i [eksperyment z wiadomościami na Habr](https://habr.com/ru/companies/karpov_courses/articles/1118298/).
- [Ryzyko przeuczenia testów](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf), [predykcja selektywna](https://jmlr.csail.mit.edu/papers/v11/el-yaniv10a.html) i [kalibracja prawdopodobieństw](https://scikit-learn.org/stable/modules/calibration.html).
- Przykłady deklaracji 100% wymagają oceny zakresu. [Bleher, przypis 28](https://publikationen.uni-tuebingen.de/xmlui/bitstream/handle/10900/115591/doktorarbeit_public.pdf?isAllowed=y&sequence=1#page=142) opisuje 19 prób dla ADS, [Sharma](https://doi.org/10.36227/techrxiv.175699539.94947703/v1) wskazuje ryzyko wycieku lub przeuczenia, a [I Know First](https://iknowfirst.com/russell-2000-stock-predictions-based-on-pattern-recognition-returns-up-to-796-26-in-3-months) opisuje jeden wybrany koszyk 10 spółek.
