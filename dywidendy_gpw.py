"""Kurs przed dywidenda na GPW.  Uzycie: python dywidendy_gpw.py   (offline, po pobierz_gpw.py)   Wynik: raporty/dywidendy_gpw.html"""
import base64, io, re, sys
from pathlib import Path
import numpy as np
import pandas as pd
from dywidendy import SEJF_OD, srednia, symulacja

K = Path(__file__).parent; KOSZT, WIG, OBROT = .8, "PL9999999995", 100_000      # 0,39% prowizji w kazda strone; mediana obrotu w zl


def kwota(t):
    m = re.search(r"\(\s*([\d.,]+)\s*zł", str(t)) or re.search(r"([\d.,]+)\s*zł", str(t)); return float(m[1].replace(",", ".")) if m else np.nan


def wczytaj():
    D = pd.read_csv(K / "dane_gpw" / "dywidendy.csv"); D["zl"] = D["kwota"].map(kwota); D = D[D["zl"] > 0].groupby(["isin", "dzien_dywidendy"], as_index=False).agg(zl=("zl", "sum"), spolka=("spolka", "last"))
    P = pd.concat([pd.read_csv(p).assign(s=p.name[:12]) for p in (K / "dane_gpw" / "kursy").glob("*.csv.gz")]).drop_duplicates(["s", "date"]); P = P[P["date"] < SEJF_OD]
    c, v = P.pivot(index="date", columns="s", values="c"), P.pivot(index="date", columns="s", values="v").astype(float); dni = c.index[c[WIG].notna()]; c, v = c.loc[dni].where(lambda x: x > 0), v.loc[dni]
    # Odciecie: sesja przed dniem dywidendy, a przed 6.10.2014 dwie sesje (rozliczenie T+3). Sprawdzone na spadkach kursu.
    d = dni.to_numpy(); i = np.searchsorted(d, D["dzien_dywidendy"].to_numpy()) - np.where(D["dzien_dywidendy"] < "2014-10-08", 2, 1); D = D[(i > 0) & (i < len(d) - 1)].assign(date=lambda x: d[i[(i > 0) & (i < len(d) - 1)]])
    D = D.rename(columns={"isin": "symbol", "zl": "kwota"}).groupby(["symbol", "date"], as_index=False).agg(kwota=("kwota", "sum"), spolka=("spolka", "last"))
    f = c.ffill(); r = np.log(f).diff(); r = r.where(r.abs() < .5, 0.)               # skok ponad 50% to zwykle podzial akcji
    for s, x, zl in D[["symbol", "date", "kwota"]].itertuples(index=False):
        if s in f:
            j = dni.get_loc(x); p = f[s].iloc[j - 1]
            if p > zl > 0: r.loc[x, s] += np.log(1 + zl / (p - zl)) if np.isfinite(r.loc[x, s]) else 0.
    a = np.exp(r.fillna(0).cumsum()).where(f.notna()); ob = (c * v).rolling(60, min_periods=20).median()
    return c, a, D, ob


def znane(c, a, D, ob, n):
    """Kupno n sesji przed prawdziwym odcieciem: termin i kwota sa tu znane z gory, takze gdy nie bylo jeszcze zapowiedzi."""
    d = c.index.to_numpy(); L = np.log(a.ffill()).to_numpy(); jest = c.notna().to_numpy() & (ob.to_numpy() >= OBROT); nr = {s: i for i, s in enumerate(c.columns)}; jest[:, nr[WIG]] = False; W = []
    for s, x, zl, nz in D[["symbol", "date", "kwota", "spolka"]].itertuples(index=False):
        if s not in nr: continue
        e = int(np.searchsorted(d, x)); k, q = e - 1 - n, nr[s]
        if k - 46 < 0 or e >= len(d) or not jest[k, q]: continue
        def nad(p, y, kol=None): m = jest[p]; return 100 * (np.expm1(L[y, q] - L[p, q]) - np.expm1(L[y][m] - L[p][m]).mean())
        W.append((s, nz, d[k], 100 * zl / c.iat[k, q], nad(k, e - 1), nad(k - 45, e - 46) if jest[k - 45, q] else np.nan, nad(e, e + n) if e + n < len(d) else np.nan, 100 * np.expm1(L[e - 1, q] - L[k, q]), 100 * np.expm1(L[e - 1, nr[WIG]] - L[k, nr[WIG]])))
    return pd.DataFrame(W, columns=["symbol", "nazwa", "data", "stopa", "wynik", "kontrola", "po", "surowy", "wig"])


if __name__ == "__main__":
    c, a, D, ob = wczytaj(); print("dywidend", len(D), "spolek", D["symbol"].nunique(), c.index[0], c.index[-1]); T = []
    for n in (10, 20, 30):
        E = znane(c, a, D, ob, n); E = E[E["stopa"].between(.3, 30)]
        for okres, m in (("2005-2015", E["data"] < "2016"), ("2016-2024", E["data"] >= "2016")):
            for nz, q in (("wszystkie", E["stopa"] > 0), ("do 3%", E["stopa"] < 3), ("3-6%", E["stopa"].between(3, 6)), ("powyżej 6%", E["stopa"] > 6)):
                e = E[m & q]; k = e["kontrola"].dropna(); T.append((n, okres, nz, len(e), srednia(e["wynik"], e["data"]), float(k.mean()), 100 * float((e["wynik"] > KOSZT).mean()), float(e["surowy"].mean()), 100 * float((e["surowy"] > 0).mean()), srednia(e["po"].dropna(), e["data"][e["po"].notna()]), float(e["wynik"].median())))
                x = T[-1]; print(x[:4], np.round(x[4], 2), "kontrola", round(x[5], 2), "udane", round(x[6]), "| surowy", round(x[7], 2), round(x[8]), "% wzrostow | po", np.round(x[9], 2), "| mediana", round(x[10], 2))
    E = znane(c, a, D, ob, 20); g = E.groupby("nazwa")["wynik"].agg(["mean", "count"]).query("count>=8").sort_values("mean"); print(g.tail(8).round(2).to_string()); A, B = E[E["data"] < "2016"].groupby("symbol")["wynik"].agg(["mean", "count"]), E[E["data"] >= "2016"].groupby("symbol")["wynik"].agg(["mean", "count"])
    Z = A.add_suffix("1").join(B.add_suffix("2")).query("count1>=4 and count2>=4"); print("powtarzalnosc spolek", len(Z), round(Z["mean1"].corr(Z["mean2"], method="spearman"), 2))
    pl = lambda v, k=1: f"{v:+.{k}f}%".replace(".", ",").replace("-", "−"); w = "".join(f"<tr><td>{n} sesji<td>{o}<td>{z}<td>{m}<td>{pl(s[0])} <small>({pl(s[1])} do {pl(s[2])})</small><td>{pl(s[0] - KOSZT)}<td>{u:.0f}%<td>{pl(k)}<td>{pl(sr)}, rósł w {ww:.0f}%<td>{pl(po[0])}</tr>" for n, o, z, m, s, k, u, sr, ww, po, md in T)
    (K / "raporty").mkdir(exist_ok=True); p = K / "raporty" / "dywidendy_gpw.html"
    p.write_text(f"""<!DOCTYPE html><html lang=pl><head><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Dywidendy na GPW</title><style>body{{font:16px/1.5 system-ui;max-width:1200px;margin:24px auto;padding:0 16px;color:#222;background:#fff}}div{{overflow-x:auto}}table{{border-collapse:collapse;font-size:15px}}td,th{{padding:8px 16px 8px 0;border-bottom:1px solid #ddd;text-align:left;white-space:nowrap}}small{{color:#666}}</style></head><body>
<h1>Kupno przed dywidendą na GPW</h1><p>Spółki z dywidendą od 2005 r., także wycofane z giełdy, o typowym obrocie co najmniej 100 tys. zł dziennie. Sprzedaż na ostatniej sesji przed odcięciem, więc bez dywidendy. Wynik względem średniej tych spółek; w nawiasie przedział 95%.</p>
<div><table><tr><th>Kupno przed<th>Lata<th>Dywidenda<th>Ile<th>Zysk względem rynku<th>Po kosztach {str(KOSZT).replace('.', ',')}%<th>Udane po kosztach<th>Te same spółki 45 sesji wcześniej<th>Sam kurs<th>Tyle samo sesji po odcięciu</tr>{w}</table></div>
<p>Uwaga: badanie zna z góry prawdziwy termin i kwotę. Przy 20 i 30 sesjach dywidenda mogła nie być jeszcze ogłoszona, więc część zysku może być reakcją na samą zapowiedź. Najbliżej rzeczywistości jest 10 sesji. Ostatnie dwa lata są odłożone na test końcowy. Bez podatków. To nie porada inwestycyjna.</p></body></html>""", encoding="utf-8"); print("Raport:", p)
    if "--otworz" in sys.argv:
        import webbrowser; webbrowser.open(p.as_uri())
