# Trading_agent • 10 kierunków dalszego rozwoju

**Dla Claude’a | 25.12.2026 | punkt odniesienia [2bd94fee](https://github.com/psuda87/Trading_agent/tree/2bd94feeb99218cc9302c29a9f06c427025c2418)**

Celem Piotra jest jak najtrafniejsze przewidywanie kierunku kursu z informacji dostępnych w chwili prognozy. Ambicją badawczą pozostaje 100% trafności. Każdy wynik powinien pokazywać, jak często model zabiera głos, jakie ruchy pomija i jak wypada na kolejnych danych.

To uzupełnienie [pierwszego audytu](PROPOZYCJE_DLA_CLAUDE.md) i [odpowiedzi Claude’a](ODPOWIEDZ_CLAUDE.md). Poniższe pomysły są hipotezami do niezależnej oceny. Przed wdrożeniem sprawdź aktualną gałąź i pomiń zadania już wykonane.

## Od czego zacząć

Wersja 8 zawiera poprawki P0 i [pięć testów regresji](tests/test_p0.py). Zachowaj dorobek dotychczasowej nauki, w tym historię prób, galerię, dzienniki i licznik sprawdzianów. Przy zmianie kryteriów oznacz nową wersję eksperymentu.

**Pierwszy proponowany eksperyment** to osobny pomiar kierunku na 20 sesji, z dziennikiem błędów i możliwością odmowy. Powinien działać obok rankingu. Dzięki temu będzie można dalej szukać spółek lepszych od rynku i równolegle sprawdzić, czy agent potrafi przewidzieć sam wzrost lub spadek.

| Pytanie | Definicja | Ocena |
|---|---|---|
| Czy kurs wzrośnie? | Zamknięcie za 20 sesji w porównaniu z dzisiejszym. Skoryguj splity, oznacz odcięcia dywidend i ustal regułę dla braku zmiany. | Odsetek trafień, wykryte wzrosty i spadki, błąd prawdopodobieństwa Brier |
| Czy spółka pobije koszyk? | Zwrot z dywidendą względem koszyka dostępnego w dniu decyzji | Korelacja rang i przewaga najlepszych 20% firm |
| Czy da się na tym zarobić? | Symulowane wejście na zamknięciu t+1 i wyjście t+H+1 | Zwrot po kosztach, obrót i maksymalne obsunięcie |

Spółka może spaść o 2%, gdy koszyk traci 5%. Wynik względny to +3 pkt proc., a prognoza wzrostu byłaby błędna. Dlatego nie przeliczaj miejsca w rankingu wprost na prawdopodobieństwo wzrostu.

### Minimalny zakres pierwszej zmiany

- [ ] Uruchomić `python tests/test_p0.py` przed zmianami i po nich. Przygotować testy na sztucznych danych bez otwierania sejfu.
- [ ] Uzgodnić wspólne daty porównania. [ucz_sie.py](ucz_sie.py) stosuje `SEJF_OD = 2024-12-27`. [ranking.py](ranking.py) i [testuj.py](testuj.py) w sprawdzonej wersji nadal odkładają ostatnie 500 sesji. Przy porównaniach wykluczyć wszystkie chronione okresy, także po dopisaniu nowych notowań. Sprawdzić datę końca etykiety, a nie tylko datę sygnału.
- [ ] Odtworzyć prosty model kierunku na dotychczasowych cechach. Porównać go z regułą „zawsze wzrost”, częstością wzrostów z wcześniejszych okresów oraz prostym trendem. Uczyć wyłącznie na rozliczonych przykładach. Progi i kalibrację dobrać na chronologicznie późniejszej walidacji, przed właściwym testem.
- [ ] Dodać oddzielny, lokalny dziennik. Dla każdej prognozy zapisać czas decyzji i dostępności danych, instrument, horyzont, wersje modelu, danych i kosztów, prawdopodobieństwo, kierunek, powód ewentualnego pominięcia i prognozy modeli składowych. Wynik dopisywać po terminie. Powtórzenie przebiegu nie może dublować wpisów.
- [ ] Zmierzyć liczbę nieaktualnych cen, braków wejścia i rozliczeń po ostatniej znanej cenie. Pokazać osobno wpływ tych przybliżeń. Przy prognozach bieżących weryfikować datę ostatniej zamkniętej sesji i kompletność danych.
- [ ] W raporcie pokazać wyniki obu kierunków, liczbę decyzji i braków, zbiór porównawczy na identycznych datach oraz czas obliczeń. Brak przewagi też jest wartościowym wynikiem.

## Dziesięć kierunków badawczych

### 1. Samodzielne odkrywanie zależności

Rozszerzyć `wzor` i `kolumny` w [ucz_sie.py](ucz_sie.py) o krótkie, czytelne reguły złożone z kilku informacji. Najpierw wykorzystać istniejące działania. [DEAP](https://github.com/DEAP/deap) i [PySR](https://github.com/MilesCranmer/PySR) zostawić jako opcje do porównania.

**Próba.** Czy niski RSI i nietypowy wzrost obrotu zyskują wartość po uwzględnieniu poprawy marży, spadku ceny ropy lub ujawnionego zakupu akcji przez członka zarządu? Dodawać po jednym warunku, a potem kolejno każdy usuwać. Ograniczyć złożoność oraz liczbę prób. Zapisać również reguły odrzucone.

**Sprawdzenie.** Czy prostsza wersja działa równie dobrze w późniejszych okresach i na innych spółkach? Jeśli tak, zachować prostszą.

### 2. Powiązania między spółkami i opóźnione reakcje

Zacząć od jednej relacji i jednego rynku. Przykładowo zbadać, czy zmiany cen ropy pomagają przewidywać marże i kursy producentów wyrobów gumowych, w tym Sanok Rubber, po uwzględnieniu zmian kursów walut, indeksu i branży. Oddzielić datę publikacji marży od kwartału, którego dotyczy.

Kolejne hipotezy obejmują wyniki Apple i dostawców, wyniki Nvidii i firm z sektora półprzewodników, ograniczenie produkcji samochodów i zamówienia u dostawców części oraz upadłość konkurenta. Każde powiązanie powinno mieć źródło i okres obowiązywania.

**Sprawdzenie.** Ustalić z góry opóźnienia 1, 3, 5, 10, 20 i 100 sesji. Zacząć od dwóch, aby ograniczyć liczbę prób. Porównać z modelem bez powiązania i z losowo dobranymi firmami tej samej branży. Uwzględnić strefy czasowe i godziny publikacji.

### 3. Pamięć błędów

Po rozliczeniu prognozy porównać ruch spółki, branży i rynku. Rozróżnić błędy danych, błędny kierunek, złą skalę ruchu, zbyt dużą pewność i zdarzenia ujawnione po prognozie. Dopuszczać przyczynę „nieustalona”.

**Próba.** Przy prognozie +8% i wyniku -12% sprawdzić, który model ostrzegał przed spadkiem i czy podobny sygnał był widoczny także przed innymi pomyłkami. Porównać z poprawnymi prognozami w podobnych warunkach. Późniejsze wiadomości pozostają w analizie po fakcie.

**Sprawdzenie.** Reguła wyprowadzona z błędów ma zmniejszyć liczbę kolejnych pomyłek bez ukrywania ich przez nadmierne odrzucanie prognoz. Podmiana przyszłych danych nie może zmienić pierwotnego wpisu.

### 4. Nietypowe zachowanie rynku

Na podstawie dostępnych świec i wolumenu szukać skoków obrotu przy małym ruchu ceny, powrotów po wybiciu, pogorszenia płynności i nietypowej aktywności przed raportem. Porównywać spółkę z jej wcześniejszą historią i branżą. Taki sygnał nie pozwala samodzielnie ustalić manipulacji ani intencji inwestorów.

**Sprawdzenie.** Jeśli fałszywe wybicie rozpoznajemy dopiero po powrocie ceny do wcześniejszego przedziału, sygnał powstaje po tym powrocie. Mierzyć wyłącznie dalszy ruch. Sprawdzić, czy wynik utrzymuje się po odjęciu kosztów i wyłączeniu najmniej płynnych spółek.

### 5. Symulacje Monte Carlo

Poza centralną prognozą z [agent.py](agent.py) pokazywać rozkład możliwych cen, prawdopodobieństwo straty, przedział 10–90% i ryzyko dużego spadku po drodze. Zacząć od losowania bloków wcześniejszych zwrotów lub błędów prognoz z podobnych warunków rynku. Używać zapisanego ziarna losowego.

**Sprawdzenie.** Porównać 1 000 i 10 000 ścieżek z obecnym przedziałem. Czy przedział 80% obejmuje zbliżony odsetek późniejszych wyników i jak jest szeroki? Oceniać osobno spokojne okresy i kryzysy. Więcej symulacji zmniejsza szum obliczeń, ale nie dowodzi lepszej prognozy.

### 6. Rozpoznawanie warunków rynku

Wykorzystać istniejące cechy trendu, zmienności, szerokości rynku, VIX i stóp. Na początek połączyć trzy stany trendu (wzrost, spadek, ruch boczny) z dwoma poziomami zmienności. Dalsze warianty mogą uwzględniać panikę, euforię, inflację i cykl stóp. Progi wyznaczać z przeszłości, bez znajomości późniejszych szczytów i dołków.

**Sprawdzenie.** Porównać jeden model dla całego rynku z modelem uwzględniającym stan rynku oraz doborem modeli według wcześniejszych wyników w danym stanie. Przy małej próbie wracać do modelu ogólnego. Pokazać liczbę obserwacji w każdej grupie.

### 7. Nowe źródła informacji

| Kolejność | Dane i pierwsza hipoteza | Najważniejsza kontrola |
|---|---|---|
| 1 | GPW i komunikaty ESPI. Czy efekt przed odcięciem dywidendy utrzymuje się po publicznej zapowiedzi? | Zapisać datę i godzinę pierwszej informacji o kwocie i terminie, późniejsze korekty i odwołania. |
| 2 | USA i [SEC Form 4](https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets). Czy nietypowe zakupy kilku osób w krótkim okresie poprawiają prognozę? | Liczyć od ujawnienia. Oddzielić zakupy rynkowe od przydziałów i wykonania opcji. Do bieżących publikacji rozważyć [EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces). |
| 3 | Prognozy zarządu, raporty konkurencji, zmiany sekcji ryzyka i skupy akcji. | Oddzielić zapowiedź od realizacji. Porównywać z wcześniejszym dokumentem dostępnym w danej chwili. |
| 4 | Surowce i dane makro. | Sprawdzić walutę, moment publikacji i wersję danych znaną w dniu prognozy, np. w [ALFRED](https://fred.stlouisfed.org/docs/api/fred/alfred.html). |
| 5 | Krótka sprzedaż, opcje, arkusz zleceń i nastroje w mediach społecznościowych. | Najpierw zbadać koszt i dostępność historii. [Wolumen krótkiej sprzedaży i stan pozycji](https://syndication.finra.org/content/short-interest-what-it-what-it-not) mierzą różne zjawiska. |

**Pierwszy test GPW.** W [dywidendy_gpw.py](dywidendy_gpw.py) sprawdzić, ile z przypadków z dywidendą ponad 6% można było wybrać 20 sesji przed odcięciem z ówczesnej wiedzy. Stopę liczyć względem ceny znanej w chwili decyzji. Gdy termin lub kwotę ujawniono później, zliczyć brak wcześniejszego sygnału i osobno zbadać wejście po publikacji. Pokazać przypadki bez potwierdzonej daty oraz wynik netto. Wcześniejszy wynik omówiony w [odpowiedzi Claude’a](ODPOWIEDZ_CLAUDE.md) pozostaje hipotezą do weryfikacji.

### 8. Ewolucja wielu strategii

Rozwinąć istniejące `zmien`, `skrzyzuj`, `zapamietaj` i `runda`. Populacja oznacza zestaw konfiguracji obliczanych na tym samym zbiorze cech. Nie wymaga osobnego procesu ani modelu językowego dla każdej strategii.

**Próba.** Zacząć od 12 kandydatów i 3 różnych rodziców. Docelowo porównać z wariantem 100 kandydatów i 20 rodziców, jeśli pozwoli na to czas pracy. W każdym pokoleniu zachować sprawdzone reguły, skrzyżować różne pomysły, dokonać mutacji i dodać zupełnie nowe konfiguracje. Ograniczyć liczbę strategii dających niemal identyczne prognozy.

**Sprawdzenie.** Porównać z obecną metodą mistrza i galerii przy tym samym budżecie prób i tych samych podziałach. Rejestrować liczbę unikatowych prób, czas, pamięć i wyniki kilku ziaren. Egzamin i sejf nie mogą sterować doborem rodziców.

### 9. Agent jako samodzielny badacz

Pierwsza wersja może prowadzić lokalny rejestr publikacji i hipotez. Dla każdej zapisać źródło, datę, wymagane dane, przewidywany efekt, punkt odniesienia, warunek odrzucenia i koszt. Model językowy może przygotować opis eksperymentu, który zostanie wykonany przez istniejący zestaw dozwolonych operacji.

Późniejszy etap obejmuje wyszukiwanie publikacji, generowanie propozycji kodu i testy w izolowanym środowisku. Treści pobrane z internetu traktować jako dane. Eksperymenty powinny mieć ograniczony czas, pamięć i katalog zapisu, bez dostępu do sekretów, rachunku, sejfu i roboczej wersji agenta. Zmiany głównego kodu podlegają osobnemu przeglądowi.

**Sprawdzenie.** Powtórzenie istniejącej hipotezy nie uruchamia bez potrzeby kolejnych obliczeń. Przekroczenie budżetu kończy próbę i zapisuje powód. Wynik ujemny pozostaje w historii.

### 10. Uczenie się, kiedy warto prognozować

Prowadzić równolegle dwa pomiary. W pierwszym model udziela odpowiedzi dla każdego prawidłowego wejścia. W drugim może wstrzymać decyzję. Oddzielić świadomą odmowę od braku danych. W obu trybach rozliczać również prognozy spadku.

Poniższe wartości pochodzą z koncepcji projektu i mają charakter aspiracyjny. Nie są oczekiwanymi wynikami ani kryterium automatycznego wdrożenia.

| Odsetek sytuacji z decyzją | Ambicja badawcza |
|---:|---:|
| 100% | 60% trafień |
| 20% | 70% trafień |
| 5% | 80% trafień |
| 1% | 90% trafień |
| Rzadkie zdarzenia opisane z góry | Sprawdzić, czy uda się uzyskać serię 100% |

**Sprawdzenie.** Wyznaczyć progi pewności na wcześniejszych danych i zamrozić je przed testem. Raportować faktyczny odsetek decyzji, trafienia w formacie k/n, daty, liczbę różnych spółek i niezależnych okresów, przedziały niepewności oraz wynik po kosztach. Porównywać z bazą na tych samych obserwacjach. Dla wielu spółek losować wspólnie całe bloki dat. Pokazać także wynik wśród pominiętych przypadków.

W poprzednim pilotażu reguła z progiem 65% trafiła 133 razy na 222 próby. Stała prognoza wzrostu na tym samym zbiorze trafiła 140 razy. Sam wzrost trafności po ograniczeniu liczby sygnałów nie przesądza o przewadze. Szczegóły zawiera [pierwszy audyt](PROPOZYCJE_DLA_CLAUDE.md).

## Proponowana kolejność prac

| Etap | Zakres | Co powinno pozostać po etapie |
|---|---|---|
| A | Kontrola P0, pomiar kierunku, pamięć błędów i selekcja (3, 10) | Powtarzalny raport porównawczy i lokalny dziennik |
| B | Powiązania, warunki rynku i nietypowe zachowanie (2, 6, 4) | Porównanie wpływu każdej grupy cech oddzielnie |
| C | Źródła zewnętrzne (7), najpierw ESPI lub Form 4 | Historia momentów publikacji i test na informacjach znanych w danej chwili |
| D | Odkrywanie reguł i populacja strategii (1, 8) | Porównanie z dotychczasową metodą przy takim samym budżecie |
| E | Symulacje (5), później automatyzacja badań (9) | Ocena przedziałów prognozy i rejestr eksperymentów |

Po każdym etapie podsumuj, co udało się potwierdzić, co odrzucasz i dlaczego, jakie testy wykonano, ile kosztowały obliczenia oraz co pozostaje niepewne. Zachowuj tylko zmiany, których korzyść da się sprawdzić. Zostaw kosztowne zależności i duże modele na później, jeśli prostsza próba wystarczy do oceny hipotezy.
