"""Powtórzenie audytu Trading_agent, commit a6f4b59890826a634b6ffcc639ff6bd8d1bd4845.

W aktywnym środowisku Pythona 3.12 w katalogu repozytorium wykonaj
    python -m pip install -r requirements.txt
    python -m pip install arch==9.0.0 bokeh_sampledata==2026.3
    python docs/audyt/Sprawdz_Trading_agent.py

Można też podać ścieżkę do repozytorium jako pierwszy argument.
Program nie pobiera kursów z sieci, nie odczytuje prywatnych katalogów danych,
nie wywołuje trybu --sejf ani nie modyfikuje zapisanych modeli. Korzysta z próbek
z paczek Pythona i sztucznego rynku w katalogu tymczasowym. Użyj kopii wskazanej
wersji repozytorium z zaufanego źródła. Wyniki na nowszej wersji mogą się zmienić.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import numpy as np
import pandas as pd
from arch.data import nasdaq, sp500
from bokeh_sampledata import stocks


def probki():
    for nazwa, modul in (("S&P 500", sp500), ("Nasdaq Composite", nasdaq)):
        yield nazwa, modul.load()[["Close"]].rename(columns={"Close": "close"})
    for symbol, grupa in stocks.data.groupby("ticker"):
        yield symbol, grupa.set_index("date")[["adj_close"]].rename(
            columns={"adj_close": "close"}
        ).sort_index()


def pilot(agent, historia):
    """Próba bez strojenia. Tylko zamknięte, rozłączne okna po 20 sesji.
    Pojedynczy eksperyment umożliwia porównanie celu uczenia, bez obietnicy zysku.
    """
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline

    h = agent.HORYZONT
    t = len(historia) - 1
    wartosci = historia["close"].to_numpy()
    X = agent.wskazniki(historia)[0].to_numpy()
    i = np.arange(t - h, 249, -h)[::-1]
    i = i[np.isfinite(X[i]).all(axis=1)]
    y = (wartosci[i + h] > wartosci[i]).astype(int)
    if not len(i) or not np.isfinite(X[t]).all():
        raise ValueError("Brak pełnych wskaźników w pilotażu")
    baza = float(y.mean())
    if len(np.unique(y)) == 1:
        return baza, baza
    model = make_pipeline(StandardScaler(), LogisticRegression(C=1., max_iter=500))
    model.fit(X[i], y)
    return float(model.predict_proba(X[[t]])[0, 1]), baza


def kierunek(testuj):
    """Oryginalny test. Porównanie z regułą wzrostu na dokładnie tych samych datach."""
    import agent as modul_agenta

    suma = np.zeros(6, dtype=int)
    wszystkie = []
    for symbol, df in probki():
        if len(df) < testuj.MIN_HISTORIA + testuj.SEJF + testuj.HORYZONT:
            print(symbol, "pominięty, za krótka historia", len(df))
            continue
        if not df.index.is_unique or not df.index.is_monotonic_increasing:
            raise ValueError(f"{symbol} ma błędny kalendarz")
        tab, proby, _, zdany = testuj.testuj(df, sejf=False)
        fakty = np.sign([r[-1] for _, _, r in proby])

        def znaki(metoda):
            return np.sign([p[metoda][0][-1] for _, p, _ in proby])

        kierunki = znaki(testuj.GLOWNA)
        tech, form = znaki("Wskaźniki"), znaki("Formacje")
        zgodne = (tech == form) & (tech != 0)
        traf = kierunki == fakty
        baza = fakty > 0
        w = np.array([len(traf), traf.sum(), baza.sum(), zgodne.sum(),
                      (traf & zgodne).sum(), (baza & zgodne).sum()])
        suma += w
        n, a, b, m, c, d = w
        print(f"\n{symbol}   {df.index[proby[0][0]].date()} do "
              f"{df.index[proby[-1][0] + testuj.HORYZONT].date()}")
        print(f"Agent {a}/{n} ({100*a/n:.2f}%), zawsze wzrost {b}/{n}, "
              f"prognoz wzrostu {(kierunki>0).sum()}, trafione spadki "
              f"{(traf & (fakty<0)).sum()}/{(fakty<0).sum()}")
        print(f"Zgoda metod {m}/{n}, agent {c}/{m}, zawsze wzrost {d}/{m}")
        print(f"Zmiana błędu na korzyść agenta {tab.loc[testuj.GLOWNA, 'poprawa']:+.3f}%, "
              f"zaliczony wg testuj.py = {zdany}")
        pred = [pilot(modul_agenta, df.iloc[:t+1]) for t, _, _ in proby]
        prawd, czestosc = np.array(pred).T
        wybor = (prawd >= .65) | (prawd <= .35)
        traf_pilot = np.where(prawd >= .5, 1, -1) == fakty
        wyniki = np.column_stack((traf_pilot, baza, wybor, (prawd - baza)**2,
                                  (czestosc - baza)**2))
        wszystkie.append(wyniki)
        print(f"Regresja logistyczna {traf_pilot.sum()}/{n}, "
              f"z filtrem {traf_pilot[wybor].sum()}/{wybor.sum()}, "
              f"zawsze wzrost na filtrze {baza[wybor].sum()}/{wybor.sum()}")
    n, a, b, m, c, d = suma
    print(f"\nŁącznie, opisowo, bez założenia niezależności serii "
          f"{a}/{n} wobec {b}/{n}. Zgoda metod {c}/{m} wobec {d}/{m}.")

    wyniki = np.vstack(wszystkie)
    wybrane = wyniki[wyniki[:, 2] == 1]
    print(f"Pilotaż razem {wyniki[:,0].sum():.0f}/{n}, "
          f"Brier {wyniki[:,3].mean():.5f} wobec częstości historycznej "
          f"{wyniki[:,4].mean():.5f}. Z filtrem {wybrane[:,0].sum():.0f}/{len(wybrane)} "
          f"wobec {wybrane[:,1].sum():.0f}/{len(wybrane)} dla wzrostu.")


def sztuczny_rynek(podzial):
    """Dane o znanym pochodzeniu. Każdy dzień od poniedziałku do piątku to sesja."""
    rng = np.random.default_rng(42)
    daty = pd.bdate_range("2010-01-01", "2021-06-30")
    tickery = list(podzial.loc[podzial.grupa == "cwiczenia", "symbol"].head(24))
    tickery += list(podzial.loc[podzial.grupa == "sprawdzian", "symbol"].head(16))
    if len(tickery) != 40:
        raise ValueError("Oczekiwano 24 spółek do ćwiczeń i 16 do sprawdzianu.")
    wymiar = (len(daty), len(tickery))

    def panel(x):
        return pd.DataFrame(x, index=daty, columns=tickery)

    kursy = panel(100 * np.exp(rng.normal(0, .01, wymiar).cumsum(axis=0)))
    rynek = dict(close=kursy, adj=kursy.copy(),
                 volume=panel(rng.integers(10, 100, wymiar) * 10000))
    daty_rap = daty[::63].repeat(63)[:len(daty)].to_numpy()[:, None]
    rynek["publikacja"] = panel(np.tile(daty_rap, (1, len(tickery))))
    rynek["branza"] = pd.DataFrame([np.arange(len(tickery)) % 4],
                                    index=daty[:1], columns=tickery)
    for k, x in zip("ohl", [1., 1.02, .98]):
        rynek["s_" + k] = panel(x)
    return rynek, rng


def diagnostyka(u, repo, tmp):
    """Odtworzenie trzech zależności oraz kontroli wersji. Brak zapisu w katalogu projektu."""
    shutil.copyfile(repo / "podzial.csv", tmp / "podzial.csv")
    dane, rng = sztuczny_rynek(pd.read_csv(tmp / "podzial.csv"))
    dni = dane["close"].index
    pola = ("zysk_akcja gotowka_akcja wzrost_przychodow wzrost_zysku zmiana_marzy "
            "akcje ksiega_akcja wzrost_aktywow zwrot_z_aktywow marza_brutto dlug "
            "skup_akcja dywidenda_akcja inwestycje badania_akcja zmiana_akcji "
            "zaskoczenie_akcja dyw_kwota_akcja").split()
    pola += [k for k in u.OPIS if k.startswith(("t_", "dyw_")) and k != "dyw_stopa"]
    for k in pola:
        dane[k] = pd.DataFrame(rng.random(dane["adj"].shape), index=dni,
                               columns=dane["adj"].columns)
    pd.DataFrame(dict(date=dni, vix=20, r10=5, r2=3, ropa=100, kredyt=2, usdpln=4)
                 ).to_csv(tmp / "otoczenie.csv", index=False)
    D = u.zbuduj(dane)
    print("\nSztuczny rynek. Wymiary danych", D["X"].shape)
    g = dict(cechy=["miesiac", "rok", "zmiennosc"], model="liniowy",
             lata=3, hamulec=.1, bufor=1)
    koniec, start = dni.searchsorted(u.CW_DO), dni.searchsorted(u.CW_OD)
    for h in (5, 20, 60):
        g["H"] = h
        przesuniecie = (koniec - start) % h

        def licz():
            return u.przebieg(D, g, D["cw"][:12], D["cw"][12:], u.CW_OD,
                              u.CW_DO, przesun=przesuniecie)[1]

        przed = licz()
        stare = D["Y"][h][koniec].copy()
        # Dla decyzji 31.12.2019 wejście i wyjście wypadają już w 2020 r.
        D["Y"][h][koniec, 12:24] = np.arange(12) * .1
        po = licz()
        D["Y"][h][koniec] = stare
        print(f"H={h}, liczba zmienionych ocen ćwiczeń po zmianie zwrotu "
              f"za 2020 r. = {np.count_nonzero(~np.isclose(przed, po, equal_nan=True))}")
    inne = {k: v.copy() for k, v in dane.items()}
    for k in ("close", "adj"):
        inne[k].iloc[koniec + 21, 24:] *= 3
    T = u.zbuduj(inne)
    print("Cechy do końca 2019 bez zmian", np.array_equal(
        D["X"][:koniec+1], T["X"][:koniec+1], equal_nan=True))
    for k in ("Y", "C"):
        zmiany = (D[k][20][koniec, :24] != T[k][20][koniec, :24]).sum()
        print(f"Po zmianie tylko kursów obcej grupy liczba zmian {k} w ćwiczeniach = {zmiany}")
    # Identyczne oceny i daty. Najwyższa ocena należy do ostatniej spółki.
    oceny = np.arange(11, dtype=float)
    W = {"Agent": {0: oceny, 1: oceny}}
    for z in (-.5, np.nan):
        Y = pd.DataFrame([[0.] * 10 + [z]] * 2)
        wynik = u.R.ocen([0, 1], W, Y)[1]["Agent"][0]
        print(f"Zwrot lidera {z}, zwrot portfela w pierwszym okresie {wynik:.2%}")
    stan = u.Stan(tmp / "stan_testowy")
    stan.d.update(zdany={"wersja": u.WERSJA-1}, wersja=u.WERSJA-1)
    stan.zapisz()
    print("Poprzedni status po zmianie wersji", u.Stan(stan.kat).d.get("zdany"))


def main():
    repo = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    for nazwa in ("testuj.py", "agent.py", "ranking.py", "ucz_sie.py", "podzial.csv"):
        if not (repo / nazwa).is_file():
            raise SystemExit(f"Brak {nazwa}. Podaj ścieżkę do katalogu Trading_agent.")
    sys.path.insert(0, str(repo))
    with tempfile.TemporaryDirectory() as kat:
        tmp = Path(kat)
        os.environ["MPLCONFIGDIR"] = str(tmp / "mpl")
        import testuj
        import ucz_sie as u
        kierunek(testuj)
        poprzedni = u.K
        try:
            u.K = tmp
            diagnostyka(u, repo, tmp)
        finally:
            u.K = poprzedni


if __name__ == "__main__":
    main()
