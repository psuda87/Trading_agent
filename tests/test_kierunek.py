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


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"): f(); print("OK  ", n)
