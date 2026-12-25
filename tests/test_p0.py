"""Testy regresji bledow P0 z audytu ChatGPT (25.12.2026). Uzycie: python tests/test_p0.py   (dane sztuczne, bez internetu)"""
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
import pandas as pd
import ranking as R
import ucz_sie as U

G = dict(cechy=["rok", "miesiac"], H=20, model="liniowy", lata=99, hamulec=.1, liscie=4, drzewa=20, bufor=0)


def swiat(ceny, spr=12):
    """Najmniejsze dane, jakich potrzebuje przebieg(): cechy z przeszlosci, wyniki z cen."""
    n, m = ceny.shape; r = np.random.default_rng(5); dni = pd.DatetimeIndex(ceny.index); X = r.uniform(-.5, .5, (n, m, len(U.OPIS))).astype(np.float32)
    P = {"adj": ceny, "close": ceny}
    D = dict(dni=dni, X=X, nazwy=list(U.OPIS), cw=np.arange(spr, m), spr=np.arange(spr), koszt=np.full(n, .002), P=P)
    if hasattr(U, "wyniki"): D.update(U.wyniki(P))
    else:
        a = ceny.ffill(limit=5); D["Y"] = {h: (a.shift(-h - 1) / a.shift(-1) - 1).to_numpy() for h in (5, 20, 60)}
        D["C"] = {h: (pd.DataFrame(y).rank(axis=1, pct=True) - .5).to_numpy(np.float32) for h, y in D["Y"].items()}
    return D


def kursy(od="2010-01-04", do="2021-06-30", m=36):
    d = pd.bdate_range(od, do); r = np.random.default_rng(1); return pd.DataFrame(50 * np.exp(np.cumsum(r.normal(0, .015, (len(d), m)), 0)), d, [f"S{i:02d}" for i in range(m)])


def test_1_sklad_przed_wynikiem():
    """Zniknieciu lidera po decyzji nie wolno zmienic skladu portfela ani koszyka odniesienia."""
    c = kursy(); D = swiat(c)
    for bufor in (0, 1):
        g = dict(G, bufor=bufor); a, b = {}, {}
        U.przebieg(D, g, D["cw"], D["spr"], U.CW_OD, U.CW_DO, slad=a)
        t = sorted(a)[10]; lider = a[t]["sklad"][0]; z = c.copy(); z.iloc[t + 3:, lider] = np.nan        # notowania urywaja sie po zakupie
        E = swiat(z); E["X"] = D["X"]; U.przebieg(E, g, D["cw"], D["spr"], U.CW_OD, U.CW_DO, slad=b)
        assert np.array_equal(a[t]["sklad"], b[t]["sklad"]) and np.array_equal(a[t]["koszyk"], b[t]["koszyk"]), "sklad zalezy od przyszlosci"
    w = np.array([[.9, .8, .7, .6, .5, .4, .3, .2, .1, .05, .01]]); y = np.zeros((1, 11)); y2 = y.copy(); y[0, 0] = -.5; y2[0, 0] = np.nan      # przyklad z audytu, ranking.py
    f = lambda v: R.ocen([0], {"Agent": {0: w[0]}}, pd.DataFrame(v))[1]["Agent"][0]
    assert abs(f(y)) > .2 and f(y2) > -.1, "przyklad sam w sobie"; s = []; R.ocen([0], {"Agent": {0: w[0]}}, pd.DataFrame(y2), slad=s); assert list(s[0]) == [0, 1], "lider zastapiony po cichu"


def test_2_okno_w_cwiczeniach():
    """Kursy po koncu cwiczen nie moga zmieniac ocen cwiczen."""
    c = kursy(); z = c.copy(); k = c.index.searchsorted(U.CW_DO, side="right"); z.iloc[k:] *= np.random.default_rng(2).uniform(.3, 3, z.iloc[k:].shape); D, E = swiat(c), swiat(z)
    for H in (5, 20, 60):
        for p in (0, 1, H - 1):
            g = dict(G, H=H); a, b = (U.przebieg(x, g, D["cw"], D["spr"], U.CW_OD, U.CW_DO, przesun=p) for x in (D, E)); assert all(np.allclose(x, y) for x, y in zip(a, b)), f"wyciek zza granicy, H={H}"


def test_3_cel_bez_obcych_spolek():
    """Przyszlosc spolek egzaminacyjnych nie moze zmieniac nauki."""
    c = kursy(); z = c.copy(); z.iloc[:, :12] *= np.exp(np.cumsum(np.random.default_rng(3).normal(0, .05, (len(c), 12)), 0)); D, E = swiat(c), swiat(z); a, b = {}, {}
    U.przebieg(D, G, D["cw"], D["spr"], U.CW_OD, U.CW_DO, slad=a); U.przebieg(E, G, D["cw"], D["spr"], U.CW_OD, U.CW_DO, slad=b)
    assert all(np.allclose(a[t]["ocena"], b[t]["ocena"]) for t in a), "prognoza zalezy od przyszlosci spolek egzaminacyjnych"


def test_4_zaliczenie_i_wersja():
    k = Path(tempfile.mkdtemp()); st = dict(runda=9, proby=70, sekundy=1, wersja=U.WERSJA - 1, mistrz=dict(g=G, oceny=[1.] * 9, od=1, sprawdzony=True), historia=[[9, 1., 0]], ostatnie=[], cechy={}, zdany=dict(ktory=2, wersja=U.WERSJA - 1),
              sprawdziany=[dict(ktory=1), dict(ktory=2)], galeria=[dict(g=G, ocena=1., prob=9, runda=1, wersja=U.WERSJA - 1)]); (k / "stan.json").write_text(json.dumps(st))
    S = U.Stan(k); assert S.d["zdany"] is None, "stare zaliczenie nadal aktywne"; assert len(S.d["sprawdziany"]) == 2 and S.d["historia"] == st["historia"] and S.d["proby"] == 70 and len(S.d["galeria"]) == 1, "utracona historia"
    S.d["zdany"] = dict(ktory=3, wersja=U.WERSJA); S.zapisz(); assert U.Stan(k).d["zdany"]["ktory"] == 3, "zgubione aktualne zaliczenie"


def test_5_sejf_ma_stala_date():
    """Nowe notowania nie moga przesuwac sejfu do danych do nauki."""
    assert str(U.SEJF_OD)[:10] == "2024-12-27"


if __name__ == "__main__":
    zle = 0
    for n, f in sorted((n, f) for n, f in globals().items() if n.startswith("test_")):
        try: f(); print("OK  ", n)
        except Exception as e: zle += 1; print("BLAD", n, type(e).__name__, str(e)[:110])
    sys.exit(bool(zle))
