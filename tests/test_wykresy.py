"""Uzycie: python tests/test_wykresy.py   (dane sztuczne, liczy na procesorze)"""
import sys, tempfile, threading
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent)]
import numpy as np, pandas as pd, torch
import ucz_sie as U, wykresy as W
from test_p0 import kursy, swiat
W.DEV = torch.device("cpu"); U.N = W.N = Path(tempfile.mkdtemp())
G = dict(W.losowy(np.random.default_rng(0)), rodzaj="splot", okno=20, H=20, lata=5, szerokosc=16, warstwy=2, rzut=0., krok=3e-3, kara=1e-4, epoki=2, kopie=1, bufor=0)


def rynek(c):
    D = swiat(c); D["spolki"] = np.array(c.columns); r = np.random.default_rng(9); o = pd.DataFrame(np.exp(-.005 * r.random(c.shape)), c.index, c.columns)
    D["P"].update(volume=pd.DataFrame(1e6 * np.exp(r.normal(0, .3, c.shape)), c.index, c.columns), s_o=o, s_h=o * 0 + 1.01, s_l=o * 0 + .985); D["siec"] = W.model_sieci; return D


def test_1_okno_konczy_sie_w_dniu_decyzji():
    K = torch.arange(2 * 1 * 50.).view(2, 1, 50); x = W.okna(K, torch.tensor([10, 30]), torch.tensor([0, 1]), 5); assert x[0, 0].tolist() == [6, 7, 8, 9, 10] and x[1, 0].tolist() == [76, 77, 78, 79, 80]


def test_2_bez_przyszlosci_i_poziomu_cen():
    """Zmiana kursow po dniu T nie zmienia kanalow do T; pomnozenie kursu przez stala nie zmienia niczego."""
    c = kursy(m=20); D = rynek(c); k = W.kanaly(D["P"]); T = 1500; z = c.copy(); z.iloc[T + 1:] *= np.random.default_rng(1).uniform(.5, 2, z.iloc[T + 1:].shape); P = dict(D["P"], adj=z, close=z); assert torch.allclose(k[..., :T + 1], W.kanaly(P)[..., :T + 1])
    P = dict(D["P"], adj=c * 7, close=c * 7); assert torch.allclose(k, W.kanaly(P), atol=1e-4)
    a = {}; b = {}; E = rynek(z); U.przebieg(D, G, D["cw"], D["spr"], pd.Timestamp("2013-01-01"), pd.Timestamp("2014-06-30"), slad=a); Z = D["dni"].get_loc(sorted(a and [D["dni"][j] for j in a])[-1]); y = c.copy(); y.iloc[Z + 1:] *= 3 * np.random.default_rng(2).random(y.iloc[Z + 1:].shape) + .1
    E = rynek(y); E["X"] = D["X"]; U.przebieg(E, G, D["cw"], D["spr"], pd.Timestamp("2013-01-01"), pd.Timestamp("2014-06-30"), slad=b); assert a.keys() == b.keys() and all(np.allclose(a[j]["ocena"], b[j]["ocena"], atol=1e-4) for j in a), "prognoza zalezy od przyszlosci"


def test_3_uczy_sie_prawdziwej_zaleznosci():
    """Rynek, na ktorym spolki rosnace ostatnio rosna dalej: siec musi to znalezc; na czystym losie nie moze."""
    r = np.random.default_rng(3); n, m = 2600, 60; e = r.normal(0, .015, (n, m)); x = e.copy()
    for i in range(20, n): x[i] += .12 * x[i - 20:i].mean(0) * 5
    d = pd.bdate_range("2010-01-04", periods=n); wyn = []
    for q in (x, e): D = rynek(pd.DataFrame(50 * np.exp(q.cumsum(0)), d, [f"S{i}" for i in range(m)])); wyn.append(U.przebieg(D, dict(G, H=5, epoki=4), D["cw"], D["spr"], pd.Timestamp("2013-01-01"), pd.Timestamp("2016-12-31"))[0].mean())
    print("   trafnosc: z zaleznoscia", round(wyn[0], 3), "czysty los", round(wyn[1], 3)); assert wyn[0] > .08 and abs(wyn[1]) < .06


def test_4_rodzaje_runda_i_cecha():
    D = rynek(kursy(m=40)); los = W.losowy; W.losowy = lambda r: W.opisz(dict(G, rodzaj=str(r.choice(list(W.RODZAJE))))); zm = W.zmien; W.zmien = lambda g, r: W.opisz(dict(g, rodzaj=str(r.choice(list(W.RODZAJE)))))
    try:
        d = W.wczytaj_stan(); W.runda(D, d); W.zapisz(d); assert W.wczytaj_stan() == d and len(d["ostatnie"]) == 2
    finally: W.losowy, W.zmien = los, zm
    C = W.cecha(D, dict(G, epoki=1)); assert np.isfinite(C).any(0).all() and C.shape == D["jest"].shape
    for i in range(200): assert set(W.zmien(W.losowy(np.random.default_rng(i)), np.random.default_rng(i))) == set(W.opisz(dict(G)))


def test_5_numery_sprawdzianow_bez_powtorek():
    k = Path(tempfile.mkdtemp()); w = []; T = [threading.Thread(target=lambda: w.extend(U.nastepny_numer(k, 19) for _ in range(5))) for _ in range(6)]; [t.start() for t in T]; [t.join() for t in T]; assert sorted(w) == list(range(20, 50))


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"): f(); print("OK  ", n)
