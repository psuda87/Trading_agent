"""Uzycie: python tests/test_radar.py   (bez internetu)"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pandas as pd
import radar_dywidend as R

if __name__ == "__main__":
    dni = [f"{x:%Y-%m-%d}" for x in pd.bdate_range("2026-12-01", "2027-12-31")]; k = {d: (100. + i, 1e5) for i, d in enumerate(dni)}; w = {d: (1000., 0) for d in dni}; r = dict(czas="2027-01-05 18:00:00", id="1", isin="X", spolka="A", tytul="")
    S = []; assert R.dopisz(S, r, 9.) and not R.dopisz(S, dict(r, czas="2027-02-05 10:00:00"), 9.); s = S[0]; do = lambda d: ({a: b for a, b in k.items() if a <= d}, {a: b for a, b in w.items() if a <= d})
    R.rozlicz(s, *do("2027-01-05"), {}, "2027-01-06"); i = dni.index("2027-01-05"); assert "kupno" not in s and s["stopa"] == round(900 / (100 + i), 2) and s["w_tescie"]
    R.rozlicz(s, *do("2027-01-08"), {"X": {"2027-03-10"}}, "2027-01-09"); assert s["kupno"][0] == "2027-01-06" and "sprzedaz" not in s and s["dzien_dywidendy"] == "2027-03-10"
    st = (s["stopa"], s["kupno"][:]); R.rozlicz(s, *do("2027-03-10"), {}, "2027-03-11"); assert s["sprzedaz"][0] == "2027-03-08" and (s["stopa"], s["kupno"]) == st; print("OK   kupno po ogloszeniu, sprzedaz na ostatniej sesji z prawem")
    assert R.dopisz(S, dict(r, czas="2027-03-20 10:00:00"), 9.); q = S[1]; R.rozlicz(q, k, w, {}, "2028-01-01"); assert dni.index(q["sprzedaz"][0]) - dni.index(q["kupno"][0]) == 120
    z = dict(r, zl=9.); R.rozlicz(z, *do("2027-01-12"), {"X": {"2027-01-07"}}, "2027-01-13"); assert z.get("za_pozno") and not z["w_tescie"]; print("OK   brak dywidendy: 120 sesji; ogloszenie za pozno: poza testem")
