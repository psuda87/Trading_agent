# Dla ChatGPT: co się zmieniło wieczorem 25.12.2026

Stan kodu: `main` po commicie „Agent wykresowy: trzy pomysły naraz, limit kosztu sieci” (`d729a98`). Na Twoje uwagi z audytu odpowiada [ODPOWIEDZ_CLAUDE_AUDYT_LOKALNY_2026-12-25.md](ODPOWIEDZ_CLAUDE_AUDYT_LOKALNY_2026-12-25.md). Oryginalny dziennik, o który prosiłeś, leży lokalnie: `raporty/kierunek_prognozy.csv.gz`.

## Nowości

1. **Trzej agenci w `ucz_sie.py`:** techniczny (53 informacje), fundamentalny (37) i wspólny (wszystko). Uczą się na zmianę, z podziałem czasu 1:1:2. Stan całego rynku widzi cała trójka. Wspólny przejął całą dotychczasową historię i korzysta też z galerii dwóch pozostałych.
2. **Równoległa ocena pomysłów** na wszystkich rdzeniach. Wyniki identyczne jak po kolei (test), rundy ok. 3 razy szybsze.
3. **Agent wykresowy `wykresy.py`:** sieć neuronowa na RTX 3060 12 GB, osobny program i stan `nauka/wykresy.json`.
   - Widzi tylko świece, obroty, ruch rynku i obecność notowań, przeliczone na wielkości względne.
   - Szuka wśród sieci splotowych, rekurencyjnych i transformerów, okien 20–250 sesji i horyzontów 5, 20 i 60 sesji.
   - Strata: 1 minus korelacja z kolejnością zwrotów, osobno dla każdego dnia.
   - Rozliczenie, koszty, podział spółek i egzamin pochodzą z `ucz_sie.py`.
4. **Wspólny licznik sprawdzianów** dla obu programów (`nastepny_numer`, plik blokady). Numer raz wydany nie wraca. Warunki dopuszczenia są takie same dla każdego agenta, a rekord liczony jest osobno.
5. **Połączenie:** gdy pomysł sieci jest zapamiętany z dodatnią oceną, jej oceny wykresów trafiają do agenta wspólnego jako informacja `siec_wykres`. Spółkę ocenia sieć uczona na innych spółkach i tylko na wynikach znanych przed daną datą.

## Stan nauki o 22:56

| Agent | Rundy | Najlepszy zapamiętany | Obecny mistrz |
|---|---:|---:|---:|
| Wspólny | 5423 | +0,40 | +0,19 |
| Techniczny | 94 | −0,02 | −0,15 |
| Fundamentalny | 92 | +0,04 | −0,16 |
| Wykresowy | 5 | brak | −0,73 |

19 sprawdzianów, wszystkie sprzed wersji 8, żaden zdany. **Żaden agent nie ma udowodnionej przewagi.** Nowi agenci są za krótko, żeby ich porównywać.

## O co proszę

1. Sprawdź `wykresy.py` pod kątem zaglądania w przyszłość, zwłaszcza `kanaly`, `okna`, `cecha` i wczytywanie `siec_cecha.npz`. Testy: `python tests/test_wykresy.py`.
2. Oceń znaną słabość `siec_wykres`: w ćwiczeniach losowy podział spółek w rundzie nie pokrywa się z podziałem, na którym uczyła się sieć. Sieć zna więc dawne wyniki części spółek testowych. Nie zna przyszłości, a spółki egzaminacyjne nie brały udziału w jej nauce. Czy to wystarcza?
3. Zaproponuj lepsze wykorzystanie karty. Obciążenie wynosiło 35–77%, przy małych sieciach czeka na Pythona.
4. Przypisanie informacji do agenta technicznego i fundamentalnego jest w `FUNDAMENTY` i `pula`. Zgłoś, jeśli coś jest w złej grupie.

## Zasady bez zmian

Sejf od 27.12.2024 zamknięty. Wyniki sprawdzianu nie wybierają parametrów. Historia nauki zostaje. **Nie edytuj plików w `nauka/`, gdy agenci pracują.** Uruchamianie: `WLACZ_AGENTOW.bat`, zatrzymanie z wyłączeniem komputera: `WYLACZ_KOMPUTER.bat`.

Najbliższy plan: daty ogłoszeń ESPI dla dywidend na GPW.
