"""Czy oplaca sie kupic przed dywidenda i sprzedac przed odcieciem?  Uzycie: python dywidendy.py    (offline, ok. minuty)
Wynik: raporty/dywidendy.html. Ostatnie 500 sesji (sejf) nie jest uzywane."""
import base64, io, sys
from pathlib import Path
import numpy as np
import pandas as pd

K = Path(__file__).parent
KOSZT, PRZED, PO = .4, 40, 30


def wczytaj():
    d = {p.stem: pd.read_csv(p, usecols=["date", "close", "adj"]).set_index("date") for p in sorted((K / "dane_usa").glob("*.csv"))}
    c, a = (pd.DataFrame({s: x[k] for s, x in d.items()}) for k in ("close", "adj"))
    dni = c.notna().sum(axis=1) >= len(d) / 2
    return c[dni].iloc[:-500], a[dni].iloc[:-500], pd.read_csv(K / "dywidendy.csv")


def zdarzenia(c, a, D):
    """Zwrot dzien po dniu wokol odciecia, wzgledem sredniej wszystkich spolek. Kurs bez dywidendy i z dywidenda osobno."""
    dni = c.index.to_numpy(); lc, la = np.log(c).diff(), np.log(a).diff(); r = la.sub(la.mean(axis=1), axis=0); rc = lc.sub(la.mean(axis=1), axis=0); W = []
    for s, g in D.groupby("symbol"):
        if s not in c: continue
        x, xc, kurs = r[s].to_numpy(), rc[s].to_numpy(), c[s].to_numpy(); daty = g["date"].to_numpy(); kw = g["kwota"].to_numpy(); t = pd.to_datetime(daty)
        for j in range(4, len(g)):
            i = int(np.searchsorted(dni, daty[j]))
            if i >= len(dni) or dni[i] != daty[j] or i - PRZED - 25 < 0 or i + PO >= len(dni): continue
            okno, oknoc = x[i - PRZED - 25:i + PO + 1], xc[i - PRZED - 25:i + PO + 1]
            if not np.isfinite(okno).all(): continue
            stopa = 100 * kw[j] / kurs[i - PRZED - 25]                # od kursu sprzed badanego okresu, bo spadek kursu sam podnosi stope
            if not 0.05 < stopa < 15: continue
            # Termin przewidywany z dywidendy sprzed roku: tyle wiadomo z wyprzedzeniem, bez zagladania w przyszlosc.
            m = [k for k in range(j) if abs((t[j] - t[k]).days - 364) <= 45]; cel = t[min(m, key=lambda k: abs((t[j] - t[k]).days - 364))] + pd.Timedelta(days=364) if m else pd.NaT
            blad = int(np.searchsorted(dni, str(cel)[:10])) - i if m else np.nan
            W.append(dict(rynek=100 * np.nansum(la[s].to_numpy()[i - 20:i]), symbol=s, data=daty[j], stopa=stopa, blad=blad, okno=okno[25:], oknoc=oknoc[25:], szerokie=okno))
    return pd.DataFrame(W)


def srednia(v, data):
    g = pd.Series(np.asarray(v)).groupby(np.asarray(pd.Series(data).str[:7])).agg(["sum", "count"]).to_numpy(); rng = np.random.default_rng(0); j = rng.integers(0, len(g), (3000, len(g)))
    q = np.quantile(g[j, 0].sum(1) / g[j, 1].sum(1), [.025, .975]); return float(np.mean(v)), float(q[0]), float(q[1])


def strategia(E, n):
    """Kupno na zamknieciu n sesji przed PRZEWIDYWANYM terminem, sprzedaz na ostatniej sesji przed prawdziwym odcieciem (jest juz wtedy ogloszone)."""
    e = E[E["blad"].abs() <= 20]; w = []
    for b, o in zip(e["blad"].astype(int), e["szerokie"]):
        k = 25 + PRZED; start = k + b - n + 1                  # indeks pierwszego dnia zarobku
        w.append(100 * o[max(0, start):k].sum() if start < k else np.nan)
    w = np.array(w); ok = np.isfinite(w); return e[ok], w[ok]


if __name__ == "__main__":
    c, a, D = wczytaj(); E = zdarzenia(c, a, D); print("Dywidend:", len(E), "spolek:", E["symbol"].nunique(), "blad terminu, mediana sesji:", E["blad"].abs().median())
    gr = [("wszystkie", E), ("stopa do 0,5%", E[E["stopa"] < .5]), ("stopa 0,5-1%", E[E["stopa"].between(.5, 1)]), ("stopa powyżej 1%", E[E["stopa"] > 1])]
    T = []
    for n, e in gr:
        O = np.stack(e["okno"]) * 100; Oc = np.stack(e["oknoc"]) * 100; f = lambda x, y: O[:, PRZED + x:PRZED + y + 1].sum(1)
        T.append((n, len(e), srednia(f(-20, -1), e["data"]), srednia(f(-5, -1), e["data"]), float(e["stopa"].mean()), float(Oc[:, PRZED].mean()), srednia(f(0, 0), e["data"]), srednia(f(1, 20), e["data"])))
        print(n, len(e), *[np.round(x, 2) for x in T[-1][2:]])
    RY = float(E["rynek"].mean()); UD = 100 * float((E["rynek"] > 0).mean()); print("bez odejmowania rynku, 20 sesji przed:", round(RY, 2), "wzrosty", round(UD))
    S = []
    for n in (10, 20, 30):
        for okres, m in (("2010-2016", E["data"] < "2017"), ("2017-2024", E["data"] >= "2017")):
            for nazwa, q in (("wszystkie", E["stopa"] > 0), ("powyżej 1%", E["stopa"] > 1), ("powyżej 1,5%", E["stopa"] > 1.5)):
                e, w = strategia(E[m & q], n); S.append((n, okres, nazwa, len(w), srednia(w, e["data"]), 100 * float((w > KOSZT).mean()))); print(S[-1][:4], np.round(S[-1][4], 2), round(S[-1][5]))
    # losowe terminy: ile z tego to zwykla przewaga spolek dywidendowych, a nie sama dywidenda
    rng = np.random.default_rng(1); O = np.stack(E["szerokie"]) * 100; print("te same spolki, 20 sesji konczacych sie 45 sesji przed:", np.round(srednia(O[:, :20].sum(1), E["data"]), 3))
    # czy sa spolki, na ktorych to sie powtarza: pierwsza polowa kontra druga
    e, w = strategia(E, 20); q = pd.DataFrame(dict(s=e["symbol"].to_numpy(), d=e["data"].to_numpy(), w=w)); A, B_ = q[q["d"] < "2017"].groupby("s")["w"].agg(["mean", "count"]), q[q["d"] >= "2017"].groupby("s")["w"].agg(["mean", "count"])
    Z = A.add_suffix("1").join(B_.add_suffix("2")).query("count1>=12 and count2>=12"); top = Z[Z["mean1"] >= Z["mean1"].quantile(.8)]; POW = (len(Z), float(Z["mean1"].corr(Z["mean2"], method="spearman")), len(top), float(top["mean1"].mean()), float(top["mean2"].mean()), float(Z["mean2"].mean())); print("powtarzalnosc", np.round(POW, 3))
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(11, 4.2)); x = np.arange(-PRZED, PO + 1)
    for (n, e), k in zip(gr[1:], ("#9ec5f4", "#2a78d6", "#104281")): y = (np.stack(e["okno"]) * 100).mean(0).cumsum(); ax.plot(x, y - y[0], color=k, lw=2, label=f"{n} ({len(e)})")
    ax.axvline(0, color="#d9552b", lw=1); ax.axhline(0, color="#999", lw=.7); ax.set_xlabel("Sesje względem odcięcia dywidendy (0)"); ax.set_ylabel("Zwrot względem średniej, %"); ax.legend(frameon=False); ax.spines[["top", "right"]].set_visible(False); ax.grid(alpha=.2); fig.tight_layout()
    f = io.BytesIO(); fig.savefig(f, dpi=110); plt.close(fig); pl = lambda v, k=2: f"{v:+.{k}f}%".replace(".", ",").replace("-", "−"); prz = lambda t: f"{pl(t[0])} <small>({pl(t[1])} do {pl(t[2])})</small>"
    w1 = "".join(f"<tr><td>{n}<td>{m}<td>{prz(p)}<td>{prz(q)}<td>{pl(oc)} przy dywidendzie {pl(st)[1:]}<td>{prz(po)}</tr>" for n, m, p, q, st, oc, od, po in T)
    w2 = "".join(f"<tr><td>{n} sesji przed<td>{o}<td>{g}<td>{m}<td>{prz(s)}<td>{pl(s[0] - KOSZT)}<td>{h:.0f}%</tr>" for n, o, g, m, s, h in S)
    (K / "raporty").mkdir(exist_ok=True); p = K / "raporty" / "dywidendy.html"
    p.write_text(f"""<!DOCTYPE html><html lang=pl><head><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Kurs wokół dywidendy</title><style>body{{font:16px/1.5 system-ui;max-width:1100px;margin:24px auto;padding:0 16px;color:#222;background:#fff}}div{{overflow-x:auto}}table{{border-collapse:collapse;font-size:15px}}td,th{{padding:8px 16px 8px 0;border-bottom:1px solid #ddd;text-align:left;white-space:nowrap}}small{{color:#666}}img{{width:100%}}</style></head><body>
<h1>Kurs wokół dywidendy</h1><p>{len(E)} dywidend, {E['symbol'].nunique()} spółek z USA, od {E['data'].min()[:4]} do {E['data'].max()[:4]} r. Wszystko względem średniej rynku; w nawiasie przedział 95%.</p>
<img alt="Średni kurs wokół odcięcia" src="data:image/png;base64,{base64.b64encode(f.getvalue()).decode()}"><p>Linia zawiera wypłaconą dywidendę.</p>
<h2>Co dzieje się z kursem</h2><div><table><tr><th>Dywidenda<th>Ile<th>20 sesji przed<th>5 sesji przed<th>Kurs w dniu odcięcia<th>20 sesji po</tr>{w1}</table></div>
<p>Bez porównania z rynkiem kurs w ciągu 20 sesji przed dywidendą rósł w {UD:.0f}% przypadków, średnio o {pl(RY)}. Tyle samo rosły jednak w tym czasie inne spółki.</p>
<h2>Kupno przed, sprzedaż dzień przed odcięciem</h2><p>Termin kupna liczony od daty sprzed roku, bo dokładnej daty zwykle jeszcze nie znamy. Koszt kupna i sprzedaży: {str(KOSZT).replace('.', ',')}%.</p><div><table><tr><th>Kupno<th>Lata<th>Dywidenda<th>Ile<th>Zysk względem rynku<th>Po kosztach<th>Udane po kosztach</tr>{w2}</table></div>
<h2>Czy to działa stale na tych samych spółkach?</h2><p>Wziąłem {POW[2]} spółek, na których kupno 20 sesji przed działało najlepiej do 2016 r.: średnio {pl(POW[3])}. Od 2017 r. te same spółki dały {pl(POW[4])}, a wszystkie razem {pl(POW[5])}.</p>
<p><small>Brakuje spółek przejętych i zbankrutowanych. Bez podatków. To nie porada inwestycyjna.</small></p></body></html>""", encoding="utf-8"); print("Raport:", p)
    if "--otworz" in sys.argv:
        import webbrowser; webbrowser.open(p.as_uri())
