"""Ktore spolki wypadna lepiej od sredniej?  Uzycie: python ranking.py [--sejf]
Co 20 sesji model ustawia spolki w kolejnosci; uczy sie wylacznie na przeszlosci (nowy trening co rok)."""
import argparse, base64, datetime, io, socket, sys, warnings
from pathlib import Path

def _brak_sieci(*a, **k):
    raise RuntimeError("Agent dziala offline: polaczenia sieciowe sa zablokowane.")
socket.socket.connect = _brak_sieci
socket.create_connection = _brak_sieci

import lightgbm as lgb
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore", category=RuntimeWarning)
KATALOG = Path(__file__).parent
H, SEJF, KROK_NAUKI = 20, 500, 5
SEJF_OD = pd.Timestamp("2024-12-27")    # stala data: nowe notowania nie odslaniaja sejfu
START_NAUKI, START_TESTU = pd.Timestamp("2010-07-01"), pd.Timestamp("2013-01-01")
KOSZT = 0.002                          # 0,2% od kazdej kupionej i sprzedanej kwoty
PROG_IC = 0.02                         # progi ustalone przed testem
RAPORTY = ["zysk_do_ceny", "gotowka_do_ceny", "wzrost_przychodow", "wzrost_zysku", "zmiana_marzy", "reakcja_na_raport", "dni_od_raportu"]


def sejf_od(dni):
    """Numer pierwszej sesji w sejfie. Gdy dane koncza sie wczesniej, sejfem jest ostatnie 500 sesji."""
    return min(len(dni) - SEJF, int(pd.DatetimeIndex(dni).searchsorted(SEJF_OD)))


def wczytaj(kat=KATALOG / "dane_usa"):
    d = {p.stem: pd.read_csv(p, parse_dates=["date", "publikacja"]).set_index("date") for p in sorted(Path(kat).glob("*.csv"))}
    if len(d) < 20:
        sys.exit("Za malo spolek w dane_usa. Uruchom najpierw: python pobierz_spolki.py")
    kol = ["close", "adj", "volume", "publikacja", "wzrost_przychodow", "wzrost_zysku", "zmiana_marzy", "zysk_akcja", "gotowka_akcja"]
    P = {k: pd.DataFrame({s: x[k] for s, x in d.items()}) for k in kol}
    dni = P["close"].notna().sum(axis=1) >= len(d) / 2
    return {k: v[dni] for k, v in P.items()}


def cechy(P):
    """Kazda cecha na dzien t korzysta tylko z danych do t."""
    c = np.log(P["adj"])
    r = c.diff()
    vol = r.rolling(60).std()
    F = {"miesiac": c - c.shift(20), "polrocze": c.shift(20) - c.shift(126), "rok": c.shift(20) - c.shift(252),
         "tydzien": c - c.shift(5), "zmiennosc": vol, "od_szczytu": c - c.rolling(252).max(),
         "od_sredniej_200": c - c.rolling(200).mean(),
         "obrot": np.log(P["volume"].rolling(20).mean() / P["volume"].rolling(250).mean())}
    w, s = r.clip(lower=0).ewm(alpha=1 / 14).mean(), (-r.clip(upper=0)).ewm(alpha=1 / 14).mean()
    F["rsi_14"] = w / (w + s)
    F["zysk_do_ceny"] = P["zysk_akcja"] / P["close"]
    F["gotowka_do_ceny"] = P["gotowka_akcja"] / P["close"]
    for k in ("wzrost_przychodow", "wzrost_zysku", "zmiana_marzy"):
        F[k] = P[k]
    pub = P["publikacja"]
    F["dni_od_raportu"] = pub.apply(lambda k: (k.index - k).dt.days.clip(upper=120))
    # Ruch wzgledem rynku z trzech pierwszych sesji po raporcie, znany od trzeciej sesji.
    nowy = (pub != pub.shift()) & pub.notna() & pub.shift().notna()
    wzgl = r.sub(r.mean(axis=1), axis=0).rolling(3).sum()
    F["reakcja_na_raport"] = wzgl.where(nowy.shift(2, fill_value=False)).ffill(limit=80)
    jest = P["close"].notna()
    return {k: (v.round(10).where(jest).rank(axis=1, pct=True) - 0.5) for k, v in F.items()}      # miejsce wsrod spolek tego dnia


def wynik_przyszly(P):
    a = P["adj"]                                        # kupno na nastepnej sesji; gdy notowania sie urywaja, ostatni znany kurs
    return a.ffill().shift(-H - 1) / a.shift(-1) - 1


def naucz_i_ocen(X, y, Xt):
    """X, y: przeszlosc; Xt: spolki do oceny. Srednia modelu liniowego i drzew."""
    X0, Xt0 = np.nan_to_num(X), np.nan_to_num(Xt)
    b = np.linalg.solve(X0.T @ X0 + 0.02 * len(X0) * np.eye(X0.shape[1]), X0.T @ y)
    m = lgb.LGBMRegressor(n_estimators=150, learning_rate=0.03, num_leaves=8, min_child_samples=300, subsample=0.7,
                          subsample_freq=1, colsample_bytree=0.7, reg_lambda=10, random_state=0, n_jobs=2, verbose=-1).fit(X, y)
    p1, p2, s1, s2 = Xt0 @ b, m.predict(Xt), (X0 @ b).std(), m.predict(X).std()
    return p1 / (s1 + 1e-12) + p2 / (s2 + 1e-12)


def oceny(P, sejf=False, etap=None):
    F, Y = cechy(P), wynik_przyszly(P)
    dni, n = Y.index, len(Y)
    cel = Y.rank(axis=1, pct=True) - 0.5
    od, do = (sejf_od(dni), n - H - 2) if sejf else (dni.searchsorted(START_TESTU), sejf_od(dni) - H - 2)
    testy = np.arange(od, do + 1, H)
    nauka = np.arange(dni.searchsorted(START_NAUKI), n, KROK_NAUKI)
    nazwy = list(F)
    A, C = np.stack([F[k].to_numpy() for k in nazwy], -1), cel.to_numpy()
    bez = [i for i, k in enumerate(nazwy) if k not in RAPORTY]
    W = {"Agent": {}, "Agent bez raportów": {}}
    for i in range(0, len(testy), 13):                     # nowy trening mniej wiecej co rok
        blok = testy[i:i + 13]
        t = nauka[nauka + H + 1 <= blok[0]]                # wynik kazdego przykladu juz znany
        ok = np.isfinite(C[t])
        for nazwa, k in (("Agent", list(range(len(nazwy)))), ("Agent bez raportów", bez)):
            p = naucz_i_ocen(A[t][ok][:, k], C[t][ok], A[blok][..., k].reshape(-1, len(k))).reshape(len(blok), -1)
            for j, x in zip(blok, p):
                W[nazwa][j] = x
        if etap: etap(i)
    for nazwa, k in (("Tylko trend roczny", "rok"), ("Tylko tanie (zysk/cena)", "zysk_do_ceny")):
        W[nazwa] = {j: F[k].to_numpy()[j] for j in testy}
    return testy, W, Y


def ocen(testy, W, Y, jest=None, slad=None):
    """Sklad wybieramy z danych dnia decyzji (`jest`: spolka notowana), a dopiero potem rozliczamy. Brak wejscia = zwrot 0."""
    jest = np.ones(Y.shape, bool) if jest is None else np.asarray(jest)
    y, rng = Y.to_numpy(), np.random.default_rng(0)
    los = rng.integers(0, len(testy), (4000, len(testy)))
    tab, serie = [], {}
    for nazwa, w in W.items():
        ic, nad, zwrot, sr, poprz = [], [], [], [], {}
        for j in testy:
            i = np.flatnonzero(jest[j] & np.isfinite(w[j])); y0 = np.nan_to_num(y[j]); f = i[np.isfinite(y[j][i])]
            ic.append(np.corrcoef(pd.Series(w[j][f]).rank(), pd.Series(y[j][f]).rank())[0, 1])
            top = i[np.argsort(-w[j][i], kind="stable")[:max(1, len(i) // 5)]]
            nowe = {k: 1 / len(top) for k in top}
            if slad is not None and nazwa == "Agent": slad.append(top.tolist())
            obrot = sum(abs(nowe.get(k, 0) - poprz.get(k, 0)) for k in {*nowe, *poprz})
            poprz = nowe
            sr.append(y0[jest[j]].mean()); zwrot.append(y0[top].mean() - KOSZT * obrot); nad.append(zwrot[-1] - sr[-1])
        ic, nad = np.array(ic), np.array(nad)
        q = lambda x: np.quantile(x[los].mean(1), [.025, .975])
        (a, b), (c, d) = q(ic), q(nad) * 252 / H * 100
        tab.append(dict(metoda=nazwa, IC=ic.mean(), IC_od=a, IC_do=b, przewaga=nad.mean() * 252 / H * 100, prz_od=c, prz_do=d,
                        lepszy=100 * (nad > 0).mean()))
        serie[nazwa] = np.array(zwrot); serie["Średnia wszystkich"] = np.array(sr); serie["_nad_" + nazwa] = nad
    t = pd.DataFrame(tab).set_index("metoda")
    g = t.loc["Agent"]
    return t, serie, bool(g.IC >= PROG_IC and g.IC_od > 0 and g.prz_od > 0)


def raport(testy, t, serie, ok, dni, spolek, sejf):
    fig, (a, b) = plt.subplots(1, 2, figsize=(14, 5.2), width_ratios=[1.5, 1])
    x = dni[testy]
    for n, k, lw in (("Agent", "#2563eb", 2.2), ("Agent bez raportów", "#60a5fa", 1.3), ("Średnia wszystkich", "#ea580c", 2)):
        a.plot(x, 100 * np.cumprod(1 + serie[n]), color=k, lw=lw, label=n)
    a.set_yscale("log"); a.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0f}")); a.yaxis.set_minor_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0f}"))
    a.set_title("Ile byłoby ze 100 USD (po kosztach agenta)"); a.legend(frameon=False)
    r = pd.Series(serie["_nad_Agent"], index=x.year).groupby(level=0).sum() * 100
    b.bar(r.index.astype(str), r, color=np.where(r > 0, "#2563eb", "#ea580c")); b.axhline(0, color="#555", lw=.8)
    b.set_title("Przewaga agenta nad średnią w kolejnych latach (pkt proc.)"); b.tick_params(axis="x", rotation=60)
    for o in (a, b): o.spines[["top", "right"]].set_visible(False); o.grid(alpha=.2)
    fig.tight_layout(); f = io.BytesIO(); fig.savefig(f, dpi=110); plt.close(fig)
    pl = lambda v, k=1: f"{v:.{k}f}".replace(".", ",").replace("-", "−")
    w = "".join(f"<tr><td>{n}<td>{pl(z.IC,3)}<td>{pl(z.IC_od,3)} do {pl(z.IC_do,3)}<td>{pl(z.przewaga)}<td>{pl(z.prz_od)} do {pl(z.prz_do)}<td>{pl(z.lepszy,0)}%</tr>" for n, z in t.iterrows())
    html = f"""<!DOCTYPE html><html lang=pl><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Ranking spółek</title>
<style>body{{font:16px/1.5 system-ui;max-width:1100px;margin:24px auto;padding:0 16px;color:#222;background:#fff}}div{{overflow-x:auto}}table{{border-collapse:collapse}}
td,th{{padding:8px 14px;border-bottom:1px solid #ddd;text-align:right;white-space:nowrap}}td:first-child,th:first-child{{text-align:left}}img{{width:100%}}</style>
<h1>Ranking spółek z USA: {'zaliczone' if ok else 'niezaliczone'}</h1>
<p>{spolek} spółek, {len(testy)} okresów po {H} sesji, od {x[0]:%d.%m.%Y} do {x[-1]:%d.%m.%Y}{' (dane z sejfu)' if sejf else ''}. Co okres agent wybiera 20% spółek z najwyższą oceną.</p>
<p>Próg: trafność co najmniej {pl(PROG_IC,2)}, a przedziały 95% trafności i przewagi w całości powyżej zera.</p>
<div><table><tr><th>Metoda<th>Trafność kolejności (0 = losowo)<th>Przedział 95%<th>Przewaga rocznie, pkt proc.<th>Przedział 95%<th>Okresy lepsze od średniej</tr>{w}</table></div>
<p>Przewaga jest liczona wobec równego udziału wszystkich spółek, po koszcie {pl(KOSZT*100)}% od każdej transakcji, bez podatku. Średnia wszystkich nie ma odjętych kosztów.</p>
<img src="data:image/png;base64,{base64.b64encode(f.getvalue()).decode()}" alt="Wyniki agenta i średniej">
<p>Zastrzeżenie: w danych są tylko spółki notowane do dziś, bez przejętych i zbankrutowanych, więc poziom obu linii jest zawyżony.</p></html>"""
    p = KATALOG / "raporty"; p.mkdir(exist_ok=True)
    p = p / f"ranking{'_sejf' if sejf else ''}.html"; p.write_text(html, encoding="utf-8")
    return p


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--sejf", action="store_true"); a = a.parse_args()
    P = wczytaj()
    if a.sejf:
        with open(KATALOG / "sejf_uzycia.txt", "a", encoding="utf-8") as f:
            f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M} ranking\n")
    testy, W, Y = oceny(P, a.sejf)
    t, serie, ok = ocen(testy, W, Y, P["close"].notna())
    print(f"{'ZALICZONE' if ok else 'NIEZALICZONE'}: {Y.shape[1]} spolek, {len(testy)} okresow, {Y.index[testy[0]]:%Y-%m-%d} do {Y.index[testy[-1]]:%Y-%m-%d}")
    print(t.round(3).to_string()); print("Raport:", raport(testy, t, serie, ok, Y.index, Y.shape[1], a.sejf))
