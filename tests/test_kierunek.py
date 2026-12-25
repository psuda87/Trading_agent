"""Uzycie: python tests/test_kierunek.py   (dane sztuczne)"""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent)]
import numpy as np
import pandas as pd
import kierunek as Q, ranking as R, testuj as T, ucz_sie as U
from test_p0 import kursy, swiat


def test_1_prognoza_bez_przyszlosci():
    """Zmiana kursow po dniu T nie zmienia zadnej prognozy ani progu z dnia T i wczesniejszych, takze z pamiecia bledow."""
    c = kursy(do="2019-12-31", m=150); D = swiat(c); a = Q.pamiec_bledow(D, Q.prognozy(D, Q.cel(D["P"]))); T0 = np.unique(a["t"])[70]
    z = c.copy(); z.iloc[T0 + 1:] *= np.random.default_rng(3).uniform(.5, 2, z.iloc[T0 + 1:].shape); E = swiat(z); E["X"] = D["X"]; b = Q.pamiec_bledow(E, Q.prognozy(E, Q.cel(E["P"])))
    k = ["t", "s", "p", "ufnosc", "czestosc"] + [x for x in a if "prog_" in x]; f = lambda w: w[w["t"] <= T0][k].to_numpy(float); assert a["ufnosc"].notna().any() and np.allclose(f(a), f(b), equal_nan=True) and not np.allclose(a["zwrot"], b["zwrot"])


def test_2_sprawdzian_nie_wplywa_na_cwiczenia():
    c = kursy(); D = swiat(c); z = c.copy(); z.iloc[:, D["spr"]] = z.iloc[:, D["spr"]].to_numpy()[::-1]; E = swiat(z); E["X"] = D["X"]
    a, b = (Q.prognozy(x, Q.cel(x["P"])) for x in (D, E)); assert np.allclose(a["p"], b["p"]), "wyniki obcych spolek zmienily prognozy"


def test_3_sejf_nie_przesuwa_sie():
    a, b = (pd.bdate_range("2008-01-02", x) for x in ("2026-12-24", "2028-06-30")); assert R.sejf_od(a) <= R.sejf_od(b) and b[R.sejf_od(b)] == a[R.sejf_od(a)] if len(a) - 500 >= a.searchsorted(R.SEJF_OD) else True
    assert b[R.sejf_od(b)] == R.SEJF_OD and b[T.uciecia(b, False)[-1] + T.HORYZONT] < R.SEJF_OD



def test_4_brak_wyniku_to_nie_spadek():
    n = np.nan; assert Q.czestosc(np.array([1, 1, -1, -1, n, n, n, n]), np.ones(8, bool)) == .5 and Q.czestosc(np.array([1.] * 4 + [-1.] * 4), np.ones(8, bool)) == .5


def test_5_bloki_na_pelnym_kalendarzu():
    k = np.arange(0, 401, 20); assert Q.bloki(np.array([0, 20, 400]), k).tolist() == [0, 0, 6]
    r = np.random.default_rng(0).normal(0, 1, 21); a = Q.przedzial(r, k, k); assert a[0] < r.mean() < a[1] and np.isnan(Q.przedzial(np.ones(3), np.array([0, 20, 400]), k)).all()


def test_6_hac_ostrzejszy_przy_podobnych_okresach():
    r = np.random.default_rng(1); e = r.normal(0, 1, 4000); x = np.zeros(4000)
    for i in range(1, 4000): x[i] = .6 * x[i - 1] + e[i]
    zwykly, hac = (np.mean([f(x[i:i + 60]) < .05 for i in range(0, 3900, 10)]) for f in (lambda v: U.stats.ttest_1samp(v, 0, alternative="greater").pvalue, U.p_hac)); assert hac < zwykly


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"): f(); print("OK  ", n)
