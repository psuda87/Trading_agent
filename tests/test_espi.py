"""Uzycie: python tests/test_espi.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np, pandas as pd
import dywidendy_espi as E

if __name__ == "__main__":
    for t, k in (("wypłatę dywidendy w kwocie 12.000.000 zł, tj. 1,50 zł na jedną akcję", 1.5), ("Dywidenda na jedną akcję wyniesie 0,35 PLN brutto", .35), ("w wysokości 25 groszy na akcję", .25), ("2 zł (dwa złote) na akcję", 2.), ("akcje o wartości nominalnej 1 zł za akcję", np.nan), ("zysk 5 mln zł na kapitał zapasowy", np.nan), ("kwotę 0,80 zł _osiemdziesiąt groszy_ na 1 akcję", .8)):
        v = E.kwota(t); assert v == k or np.isnan(v) and np.isnan(k), (t, v)
    print("OK   kwoty")
    # Przyszle zmiany kursu nie wplywaja na wybor ani na stope, a brak dywidendy konczy sie po 120 sesjach.
    d = [f"{x:%Y-%m-%d}" for x in pd.bdate_range("2015-01-01", periods=500)]; r = np.random.default_rng(0); c = pd.DataFrame(np.exp(r.normal(0, .01, (500, 14)).cumsum(0)) * 20, d, [f"S{i}" for i in range(13)] + [E.G.WIG]); ob = c * 0 + 1e6
    S = pd.DataFrame([("S0", "A", d[200], d[200] + " 18:00:00", 2., d[260], 2., ""), ("S1", "B", d[210], d[210] + " 09:00:00", 1., None, np.nan, "")], columns=["symbol", "nazwa", "dzien", "czas", "zl", "ex", "zl_potem", "tytul"])
    a = E.licz(c, c, ob, S); z = c.copy(); z.iloc[202:] *= 1.5; b = E.licz(z, z, ob, S); assert a["data"].tolist() == [d[201], d[211]] and a["sesji"].tolist() == [58, 120] and np.allclose(a["stopa"][0], b["stopa"][0]); print("OK   zdarzenia")
