"""Czy oplaca sie kupic przed dywidenda i sprzedac przed odcieciem?  Uzycie: python dywidendy.py    (offline, ok. minuty)
Wynik: raporty/dywidendy.html. Ostatnie 500 sesji (sejf) nie jest uzywane."""
import base64, io, sys
from pathlib import Path
import numpy as np
import pandas as pd

K = Path(__file__).parent
KOSZT, PRZED, PO = .4, 40, 30; SEJF_OD = "2024-12-27"


def wczytaj():
    d = {p.stem: pd.read_csv(p, usecols=["date", "close", "adj"]).set_index("date") for p in sorted((K / "dane_usa").glob("*.csv"))}
    c, a = (pd.DataFrame({s: x[k] for s, x in d.items()}) for k in ("close", "adj"))
    dni = c.notna().sum(axis=1) >= len(d) / 2
    return (x := c[dni])[x.index < SEJF_OD], (y := a[dni])[y.index < SEJF_OD], pd.read_csv(K / "dywidendy.csv")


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


def symulacja(c, a, D, n, rynek=None):
    """Tylko wiedza z dnia zakupu: termin = data sprzed roku + 364 dni, wysokosc = dywidenda sprzed roku do kursu z dnia zakupu.
    Kupno na zamknieciu n sesji przed przewidywanym terminem. Sprzedaz na zamknieciu ostatniej sesji przed prawdziwym odcieciem
    (jest wtedy ogloszone), a gdy dywidendy nie ma lub sie spoznia: 20 sesji po przewidywanym terminie, ze strata czy bez."""
    dni = c.index.to_numpy(); la = np.log(a.ffill()).diff(); W = []
    M = np.cumsum(np.nan_to_num(la.to_numpy()), 0) if rynek is None else np.cumsum(np.nan_to_num(rynek))[:, None]; jest = c.notna().to_numpy() if rynek is None else np.ones(M.shape, bool)
    # Odniesienie: zwykla srednia zwrotow wszystkich spolek (albo indeks) od tego samego zakupu do tej samej sprzedazy.
    def nad(cs, x, y): q = jest[x]; return 100 * (np.expm1(cs[y] - cs[x]) - np.expm1(M[y][q] - M[x][q]).mean())
    for s, g in D.groupby("symbol"):
        if s not in c: continue
        cs = np.nancumsum(la[s].to_numpy()); k = c[s].to_numpy(); ex = np.searchsorted(dni, g["date"].to_numpy()); kw = g["kwota"].to_numpy(); t = pd.to_datetime(g["date"]).to_numpy()
        for j in range(len(g)):
            p = int(np.searchsorted(dni, str(t[j] + np.timedelta64(364, "D"))[:10])); kup = p - n
            if kup < 0 or p + 20 >= len(dni) or not np.isfinite(k[kup]) or kup <= ex[j]: continue
            dalej = [i for i, x in zip(ex, t) if abs((x - t[j]) / np.timedelta64(1, "D") - 364) <= 45]
            if dalej and dalej[0] <= kup: continue                # odciecie juz bylo: o tym w dniu zakupu wiemy
            byla = bool(dalej) and dalej[0] <= p + 20; sprz = dalej[0] - 1 if byla else p + 20
            if sprz <= kup: continue
            W.append((s, dni[kup], 100 * kw[j] / k[kup], byla, nad(cs, kup, sprz), nad(cs, kup - 45, sprz - 45) if kup >= 45 and np.isfinite(k[kup - 45]) else np.nan, sprz - kup))
    return pd.DataFrame(W, columns=["symbol", "data", "stopa", "byla", "wynik", "kontrola", "sesji"])


if __name__ == "__main__":
    c, a, D = wczytaj(); E = zdarzenia(c, a, D); print("Dywidend:", len(E), "spolek:", E["symbol"].nunique(), "blad terminu, mediana sesji:", E["blad"].abs().median())
    gr = [("wszystkie", E), ("stopa do 0,5%", E[E["stopa"] < .5]), ("stopa 0,5-1%", E[E["stopa"].between(.5, 1)]), ("stopa powyżej 1%", E[E["stopa"] > 1])]
    T = []
    for n, e in gr:
        O = np.stack(e["okno"]) * 100; Oc = np.stack(e["oknoc"]) * 100; f = lambda x, y: O[:, PRZED + x:PRZED + y + 1].sum(1)
        T.append((n, len(e), srednia(f(-20, -1), e["data"]), srednia(f(-5, -1), e["data"]), float(e["stopa"].mean()), float(Oc[:, PRZED].mean()), srednia(f(0, 0), e["data"]), srednia(f(1, 20), e["data"])))
        print(n, len(e), *[np.round(x, 2) for x in T[-1][2:]])
    RY = float(E["rynek"].mean()); UD = 100 * float((E["rynek"] > 0).mean()); print("bez odejmowania rynku, 20 sesji przed:", round(RY, 2), "wzrosty", round(UD))
    S, Q20 = [], None
    for n in (10, 20, 30):
        Q = symulacja(c, a, D, n); Q = Q[Q["stopa"].between(.05, 15)]; Q20 = Q if n == 20 else Q20
        for okres, m in (("2008-2016", Q["data"] < "2017"), ("2017-2024", Q["data"] >= "2017")):
            for nazwa, q in (("wszystkie", Q["stopa"] > 0), ("powyżej 1%", Q["stopa"] > 1), ("powyżej 1,5%", Q["stopa"] > 1.5)):
                e = Q[m & q]; S.append((n, okres, nazwa, len(e), srednia(e["wynik"], e["data"]), 100 * float((e["wynik"] > KOSZT).mean()), float(e["kontrola"].mean()))); print(S[-1][:4], np.round(S[-1][4], 2), "kontrola", round(S[-1][6], 2), "udane", round(S[-1][5]), "bez dywidendy", round(100 * float((~e["byla"]).mean()), 1), "%")
    # czy sa spolki, na ktorych to sie powtarza: pierwsza polowa kontra druga
    A, B_ = Q20[Q20["data"] < "2017"].groupby("symbol")["wynik"].agg(["mean", "count"]), Q20[Q20["data"] >= "2017"].groupby("symbol")["wynik"].agg(["mean", "count"])
    Z = A.add_suffix("1").join(B_.add_suffix("2")).query("count1>=12 and count2>=12"); top = Z[Z["mean1"] >= Z["mean1"].quantile(.8)]; POW = (len(Z), float(Z["mean1"].corr(Z["mean2"], method="spearman")), len(top), float(top["mean1"].mean()), float(top["mean2"].mean()), float(Z["mean2"].mean())); print("powtarzalnosc", np.round(POW, 3))
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(11, 4.2)); x = np.arange(-PRZED, PO + 1)
    for (n, e), k in zip(gr[1:], ("#9ec5f4", "#2a78d6", "#104281")): y = (np.stack(e["okno"]) * 100).mean(0).cumsum(); ax.plot(x, y - y[0], color=k, lw=2, label=f"{n} ({len(e)})")
    ax.axvline(0, color="#d9552b", lw=1); ax.axhline(0, color="#999", lw=.7); ax.set_xlabel("Sesje względem odcięcia dywidendy (0)"); ax.set_ylabel("Zwrot względem średniej, %"); ax.legend(frameon=False); ax.spines[["top", "right"]].set_visible(False); ax.grid(alpha=.2); fig.tight_layout()
    f = io.BytesIO(); fig.savefig(f, dpi=110); plt.close(fig); pl = lambda v, k=2: f"{v:+.{k}f}%".replace(".", ",").replace("-", "−"); prz = lambda t: f"{pl(t[0])} <small>({pl(t[1])} do {pl(t[2])})</small>"
    w1 = "".join(f"<tr><td>{n}<td>{m}<td>{prz(p)}<td>{prz(q)}<td>{pl(oc)} przy dywidendzie {pl(st)[1:]}<td>{prz(po)}</tr>" for n, m, p, q, st, oc, od, po in T)
    w2 = "".join(f"<tr><td>{n} sesji przed<td>{o}<td>{g}<td>{m}<td>{prz(s)}<td>{pl(s[0] - KOSZT)}<td>{h:.0f}%<td>{pl(kt)}</tr>" for n, o, g, m, s, h, kt in S)
    (K / "raporty").mkdir(exist_ok=True); p = K / "raporty" / "dywidendy.html"
    p.write_text(f"""<!DOCTYPE html><html lang=pl><head><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Kurs wokół dywidendy</title><style>body{{font:16px/1.5 system-ui;max-width:1100px;margin:24px auto;padding:0 16px;color:#222;background:#fff}}div{{overflow-x:auto}}table{{border-collapse:collapse;font-size:15px}}td,th{{padding:8px 16px 8px 0;border-bottom:1px solid #ddd;text-align:left;white-space:nowrap}}small{{color:#666}}img{{width:100%}}</style></head><body>
<h1>Kurs wokół dywidendy</h1><p>{len(E)} dywidend, {E['symbol'].nunique()} spółek z USA, od {E['data'].min()[:4]} do {E['data'].max()[:4]} r. Wszystko względem średniej rynku; w nawiasie przedział 95%.</p>
<img alt="Średni kurs wokół odcięcia" src="data:image/png;base64,{base64.b64encode(f.getvalue()).decode()}"><p>Linia zawiera wypłaconą dywidendę.</p>
<h2>Co dzieje się z kursem (opis po fakcie)</h2><div><table><tr><th>Dywidenda<th>Ile<th>20 sesji przed<th>5 sesji przed<th>Kurs w dniu odcięcia<th>20 sesji po</tr>{w1}</table></div>
<p>Bez porównania z rynkiem kurs w ciągu 20 sesji przed dywidendą rósł w {UD:.0f}% przypadków, średnio o {pl(RY)}. Tyle samo rosły jednak w tym czasie inne spółki.</p>
<h2>Kupno przed, sprzedaż dzień przed odcięciem</h2><p>Symulacja używa tylko tego, co wiadomo w dniu zakupu: termin i wysokość z dywidendy sprzed roku. Gdy dywidendy nie ma, sprzedaż następuje 20 sesji po spodziewanym terminie. Koszt kupna i sprzedaży: {str(KOSZT).replace('.', ',')}%.</p><div><table><tr><th>Kupno<th>Lata<th>Dywidenda<th>Ile<th>Zysk względem rynku<th>Po kosztach<th>Udane po kosztach<th>Te same spółki 45 sesji wcześniej</tr>{w2}</table></div>
<h2>Czy to działa stale na tych samych spółkach?</h2><p>Wziąłem {POW[2]} spółek, na których kupno 20 sesji przed działało najlepiej do 2016 r.: średnio {pl(POW[3])}. Od 2017 r. te same spółki dały {pl(POW[4])}, a wszystkie razem {pl(POW[5])}.</p>
<p><small>Brakuje spółek przejętych i zbankrutowanych. Bez podatków. To nie porada inwestycyjna.</small></p></body></html>""", encoding="utf-8"); print("Raport:", p)
    if "--otworz" in sys.argv:
        import webbrowser; webbrowser.open(p.as_uri())
