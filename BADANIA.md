# Co wiemy z badań i od innych twórców (stan na 25.12.2026)

**Co przewiduje kursy**
- Modele uczone na dużych danych z USA wskazują te same najsilniejsze sygnały: trend, płynność i zmienność.
  Najlepiej wypadają drzewa i sieci neuronowe. (Gu, Kelly, Xiu 2020, https://www.nber.org/papers/w25398)
- Zyski z sygnałów opisanych w badaniach spadają po publikacji średnio o 58%. (McLean, Pontiff 2016)
- Po kosztach typowy sygnał zostawia ok. 0,04% miesięcznie, najsilniejsze ok. 0,1%. (Chen, Velikov 2022)
- Koszty zmniejsza rzadsza wymiana spółek, np. sprzedaż dopiero po wyraźnym spadku w rankingu. (Novy-Marx, Velikov)

**Agenci oparci na modelach językowych**
- Fin-Analyst (https://arxiv.org/pdf/2607.12233): wiadomości, 8-K, 10-Q, 10-K, prognozy analityków, wskaźniki, media społecznościowe.
  Wygrał test na żywo na Tesli, ale trwał on 33 sesje, a autorzy nie badali istotności statystycznej.
- Powtórzenia (https://www.alphaxiv.org/abs/2605.16895, StockBench https://arxiv.org/pdf/2510.02209): większość agentów
  nie bije zwykłego trzymania akcji, a wyniki słabną po dacie, na której kończy się wiedza modelu.

**Co z tego wzięliśmy**
- Nowe parametry: branża, płynność, wielkość, wartość księgowa, wzrost aktywów, marża, dług, skup akcji, dywidenda, inwestycje,
  badania, emisje, sezonowość, ropa, spread kredytowy, szerokość rynku.
- Ostrożna wymiana spółek (`bufor`) i koszty rosnące razem z VIX.
- Sprawdzian na obcych spółkach i późniejszych latach oraz odłożony sejf.

**Czego nie mamy**: prognoz analityków, krótkiej sprzedaży, danych z opcji (płatne lub bez darmowej historii),
wiadomości prasowych oraz spółek przejętych i zbankrutowanych.

**Dopisane 25.12, wieczór**
- Kurs przed dywidendą: spółki rosną ponad rynek w okresie przed odcięciem i oddają to później. (Hartzmark, Solomon 2013, The Dividend Month Premium)
- Treść raportów: spółki, które zmieniają język raportów, wypadają potem gorzej. (Cohen, Malloy, Nguyen 2020, Lazy Prices, https://www.nber.org/papers/w25084)
- Wymyślanie wskaźników przez komputer: AlphaGen (https://arxiv.org/abs/2306.12964). U nas prostsza wersja: działania na dwóch informacjach.
- Zakupy akcji przez zarząd (formularz 4): SEC udostępnia darmowe zbiory kwartalne od 2006 r. Liczyć od dnia ujawnienia, tylko zakupy rynkowe.
- Krótka sprzedaż: na razie bez wygodnego darmowego źródła wstecz do 2013 r.

## Kupno po ogłoszeniu dywidendy na GPW (26.12.2026)

`pobierz_espi.py` pobiera komunikaty ESPI z gpw.pl, `dywidendy_espi.py` liczy wynik. Reguły zapisano przed obejrzeniem wyniku. Podgląd na około połowie spółek nie zmienił reguł.

| Dywidenda ponad 6% | Lata | Ile | Zysk względem rynku (95%) |
|---|---|---:|---:|
| Kupno dzień po ogłoszeniu | 2005–2015 | 37 | −1,8% (−6,6 do +2,8) |
| Kupno dzień po ogłoszeniu | 2016–2024 | 121 | +3,6% (+1,3 do +5,8) |
| Kupno 10 sesji przed odcięciem | 2005–2015 | 31 | −0,2% (−2,5 do +1,8) |
| Kupno 10 sesji przed odcięciem | 2016–2024 | 112 | +1,0% (−0,6 do +3,4) |

Przed kosztami 0,8%. Wniosek: część wcześniejszego wyniku (+4,4% i +3,4% przy 20 sesjach) brała się ze znajomości przyszłości. W latach 2016–2024 sam skok przy ogłoszeniu dawał +3,2% i kupujący już go nie dostaje. Przewaga po ogłoszeniu jest widoczna tylko w nowszych latach, więc to hipoteza do sprawdzenia na nowych dywidendach, a nie potwierdzona reguła.

Ograniczenia: brak 106 spółek, głównie wycofanych z giełdy (578 z 3274 dywidend); kwota odczytywana automatycznie, zgodna z wypłaconą w 88% przypadków; 12 grup w tabeli, więc jedna dodatnia może być przypadkiem.

### Test na żywo

`radar_dywidend.py` zapisuje sygnały od 27.12.2026 według zasad z nagłówka pliku (stopa co najmniej 6%, kupno nazajutrz, sprzedaż przed odcięciem, porównanie z WIG). Ocena po 30 zakończonych transakcjach. Ogłoszenia od października do 26.12.2026 są tylko podglądem: ich wyniki zostały obejrzane, leżą w okresie sejfu GPW i nie liczą się do testu. Zasady ustalono przed ich obejrzeniem i nie zmieniono.

Ogłoszenia kwot w latach 2016–2024: marzec 16%, kwiecień 23%, maj 30%, czerwiec 13%, styczeń 1%.
