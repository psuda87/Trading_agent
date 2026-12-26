# Agent rysujący kontynuację wykresu

    pip install -r requirements.txt
    python pobierz_dane.py wig20 aapl    # jedyny skrypt z internetem
    python testuj.py                     # test offline wszystkich plików z katalogu dane

Raporty z wykresami trafiają do katalogu `raporty`.

- `pobierz_dane.py`: WIG20 z GPW Benchmark, spółki z USA z Yahoo i SEC (wbudowane: aapl, msft, ko, jnj;
  inne przez numer CIK, np. `nvda:1045810`), polskie spółki ze Stooq, np. `pko.pl` (serwis może odmówić).
- `agent.py`: rysuje 20 sesji na podstawie wskaźników, podobnych formacji i, dla spółek z USA, danych z raportów.
  Raport jest widoczny dla agenta dopiero od następnej sesji po publikacji.
- `testuj.py`: ucina wykres w maks. 150 miejscach, pokazuje agentowi tylko przeszłość i ocenia wynik.
- `python testuj.py --sejf`: test na odłożonych ostatnich 500 sesjach. Uruchom raz, na końcu;
  każde użycie zapisuje się w `sejf_uzycia.txt`.

## Ranking 100 spółek z USA

    python ranking.py            # test offline na gotowych danych z katalogu dane_usa
    python pobierz_spolki.py     # tylko do odświeżenia danych (pobiera ok. 480 MB)

Co 20 sesji agent ustawia spółki od najlepszej do najgorszej na podstawie kursów i raportów, a test sprawdza,
czy najlepsze 20% pobiło średnią. Lista spółek i powody odrzucenia: `spolki_wybor.csv`.
Źródła: raporty z SEC, kursy ze zbioru defeatbeta/yahoo-finance-data (Hugging Face, licencja ODC-By).

## Porównanie z modelem Kronos (opcjonalnie)

    pip install torch einops huggingface_hub safetensors tqdm
    python pobierz_dane.py kronos
    python porownaj_kronos.py dane/wig20.csv

Zaliczenie testu nie oznacza zysku: prowizje i spread nie są tu jeszcze liczone.

## Czytnik konferencji (uczy się na bieżąco)

- W chmurze: zaplanowane zadanie Claude według `czytnik/INSTRUKCJA.md`, dziennik w `czytnik/dziennik.csv`.
- Na Windowsie, bez limitów Claude: kliknij dwukrotnie `START.bat`. Zainstaluje, czego brakuje, i zapyta o codzienną pracę w tle
  (wyłączysz ją w Harmonogramie zadań, pozycja `Trading_agent`).
- Ręcznie, na dowolnym systemie: zainstaluj Ollamę, potem

      ollama pull qwen3:8b
      pip install duckdb pandas numpy
      python czytnik/lokalnie.py

  Dziennik lokalny: `czytnik/dziennik_lokalny.csv`, raport: `czytnik/raport_lokalny.html`.

Dane (`dane/`, `dane_usa/`) nie są w repozytorium; odtwarzają je skrypty `pobierz_*.py`.

## Reakcje rynku na raporty i wydarzenia

Kliknij `REAKCJE.bat` albo uruchom `python reakcje.py NKE --opisz 10`. Powstaje interaktywny wykres spółki z zaznaczonymi
wynikami i wydarzeniami z SEC oraz reakcją kursu względem średniej. `--opisz` prosi lokalny model o możliwy powód reakcji:
to wyjaśnienie po fakcie, nie prognoza.

## Ciągła nauka na danych historycznych

Kliknij `NAUKA.bat`. Dopóki okno jest otwarte, `ucz_sie.py` wymyśla eksperymenty z danych technicznych i fundamentalnych, sprawdza je
na losowych podziałach spółek, poprawia najlepszy i próbuje dalej. Po ponownym uruchomieniu wznawia pracę. Postęp: `raporty/nauka.html`.
Dobry pomysł podchodzi do sprawdzianu na ślepo: obce spółki, późniejsze lata, ukryte nazwy. Ostatnie 500 sesji zostaje w sejfie.

`pobierz_otoczenie.py` pobiera VIX i rentowności obligacji (FRED) oraz kurs USD/PLN (NBP). Koszty transakcji w nauce rosną razem z VIX.

## Szukanie klucza

`KLUCZ.bat` (`klucz.py`) zamienia fragment wykresu na jeden z 20 kształtów, dokłada stan wskaźników i sprawdza ok. 1,3 mln połączeń z tym,
co działo się potem. Najlepsze sprawdza na innych spółkach i późniejszych latach oraz porównuje z przypadkiem. Wynik: `raporty/klucz.html`.

## Dywidendy

`python dywidendy.py` bada kurs wokół odcięcia dywidendy (USA): `raporty/dywidendy.html`. `pobierz_gpw.py` pobiera dywidendy i kursy z GPW, a `python dywidendy_gpw.py` robi z nich `raporty/dywidendy_gpw.html`.

**Trzej agenci.** `ucz_sie.py` prowadzi na zmianę agenta technicznego, fundamentalnego i wspólnego (połowa czasu). Wspólny przejął całą dotychczasową naukę i korzysta też z pomysłów dwóch pozostałych. Licznik sprawdzianów jest jeden, więc trzech agentów nie zwiększa szansy na przypadkowe zaliczenie. Porównanie: `raporty/nauka.html`, testy: `python tests/test_agenci.py`.

**Agent wykresowy (karta NVIDIA).** `WYKRESY.bat` uruchamia `wykresy.py`: sieć neuronową, która ogląda świece i obroty. Pracuje obok pozostałych, w osobnym pliku `nauka/wykresy.json`, z tymi samymi zasadami i wspólnym licznikiem sprawdzianów. Jej oceny może potem wykorzystać agent wspólny. Testy: `python tests/test_wykresy.py`.

**Radar dywidend.** `RADAR.bat` co 3 godziny sprawdza nowe komunikaty GPW i prowadzi test na papierze według zasad ustalonych z góry. Wynik: `raporty/radar_dywidend.html`.

`WLACZ_AGENTOW.bat` włącza wszystkich, `WYLACZ_KOMPUTER.bat` zapisuje postęp i wyłącza komputer.

`python kierunek.py` osobno mierzy, czy agent umie przewidzieć sam wzrost lub spadek: `raporty/kierunek_v2.html`.

Odpowiedź na audyt: [ODPOWIEDZ_CLAUDE.md](ODPOWIEDZ_CLAUDE.md). Testy: `python tests/test_p0.py` i `python tests/test_kierunek.py`.

Nauka zapamiętuje 20 najlepszych pomysłów (galeria w `nauka/stan.json`), łączy je i wymyśla własne wskaźniki.
