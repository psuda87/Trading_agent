"""Agent rysujacy kontynuacje wykresu. Dostaje WYLACZNIE dane do momentu uciecia."""
import numpy as np
import pandas as pd

HORYZONT = 20     # ile sesji rysujemy
OKNO = 60         # dlugosc ksztaltu porownywanego z historia
SASIEDZI = 50     # ile podobnych ksztaltow bierzemy
MIN_HISTORIA = 1000


def wskazniki(df):
    """Wskazniki techniczne; kazdy wiersz korzysta tylko z biezacej i wczesniejszych sesji."""
    c = np.log(df["close"])
    r = c.diff()
    vol = r.ewm(span=40, min_periods=40).std().clip(lower=1e-4)
    f = pd.DataFrame(index=df.index)
    for n in (5, 20, 60):
        f[f"zmiana_{n}"] = (c - c.shift(n)) / (vol * np.sqrt(n))
    for n in (50, 200):
        f[f"od_sredniej_{n}"] = (c - c.rolling(n).mean()) / (vol * np.sqrt(n))
    wzrost = r.clip(lower=0).ewm(alpha=1 / 14).mean()
    spadek = (-r.clip(upper=0)).ewm(alpha=1 / 14).mean()
    f["rsi_14"] = wzrost / (wzrost + spadek + 1e-12) - 0.5
    macd = c.ewm(span=12).mean() - c.ewm(span=26).mean()
    f["macd"] = (macd - macd.ewm(span=9).mean()) / vol
    f["zmiennosc"] = np.log(vol / vol.rolling(250).mean())
    return f.clip(-6, 6), vol


def prognozuj(historia):
    """Zwraca {metoda: (srodek, dol, gora)}: log-zmiany od ostatniego kursu, 80% zakres."""
    if len(historia) < MIN_HISTORIA:
        raise ValueError(f"Potrzeba co najmniej {MIN_HISTORIA} sesji historii.")
    f, vol = wskazniki(historia)
    c, v = np.log(historia["close"].to_numpy()), vol.to_numpy()
    T = len(c) - 1
    # Przyklady do nauki: ich 20-sesyjna kontynuacja konczy sie najpozniej w dniu uciecia.
    t = np.arange(250, T - HORYZONT + 1)
    t = t[np.isfinite(f.to_numpy()[t]).all(axis=1) & np.isfinite(v[t])]
    Y = (c[t[:, None] + np.arange(1, HORYZONT + 1)] - c[t][:, None]) / v[t][:, None]
    wynik = {}

    def dodaj(nazwa, srodek, dol, gora):
        wynik[nazwa] = tuple(np.asarray(a) * v[T] for a in (srodek, dol, gora))

    def regresja(nazwa, X):
        """Regresja grzbietowa, mocno hamowana, zeby nie wykula historii na pamiec."""
        m, s = X[t].mean(0), X[t].std(0) + 1e-9
        Z = (X[t] - m) / s
        ym = Y.mean(0)
        B = np.linalg.solve(Z.T @ Z + 0.1 * len(t) * np.eye(Z.shape[1]), Z.T @ (Y - ym))
        p = ym + np.clip((X[T] - m) / s, -4, 4) @ B
        dodaj(nazwa, p, *(p + np.quantile(Y - ym - Z @ B, [0.1, 0.9], axis=0)))

    dodaj("Bez zmian", np.zeros(HORYZONT), *np.quantile(Y, [0.1, 0.9], axis=0))

    # 1) Wskazniki, a dla spolek takze dane z raportow (kolumny f_*).
    regresja("Wskaźniki", f.to_numpy())
    glowna = "Wskaźniki"
    raporty = [k for k in historia.columns if k.startswith("f_")]
    if raporty:
        glowna = "Wskaźniki + raporty"
        regresja(glowna, np.c_[f.to_numpy(), historia[raporty].to_numpy()])

    # 2) Formacje: najbardziej podobne ksztalty z przeszlosci i to, co bylo po nich.
    okna = np.lib.stride_tricks.sliding_window_view(c, OKNO)
    def ksztalt(o):
        o = o - o.mean(-1, keepdims=True)
        return o / (o.std(-1, keepdims=True) + 1e-9)
    d = ((ksztalt(okna[t - OKNO + 1]) - ksztalt(okna[T - OKNO + 1])) ** 2).sum(1)
    wybrane = []
    for i in np.argsort(d):       # sasiednie dni to prawie ten sam wzor, wiec odstep >= 5
        if all(abs(t[i] - t[j]) >= 5 for j in wybrane):
            wybrane.append(i)
            if len(wybrane) == SASIEDZI:
                break
    N = Y[wybrane]
    dodaj("Formacje", N.mean(0), *np.quantile(N, [0.1, 0.9], axis=0))

    a, b = wynik[glowna], wynik["Formacje"]
    wynik["Agent (razem)"] = tuple((x + y) / 2 for x, y in zip(a, b))
    return wynik
