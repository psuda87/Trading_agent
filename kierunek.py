"""Czy kurs za 20 sesji bedzie wyzej niz dzis?  Uzycie: python kierunek.py [--otworz]   Wynik: raporty/kierunek_v{WERSJA}.html i dziennik .csv.gz
Osobny pomiar obok rankingu. Agent odpowiada zawsze, a obok liczymy, co by bylo, gdyby odzywal sie tylko wtedy, gdy jest pewny.
Zasady ustalone przed pierwszym uruchomieniem: jeden model, bez dobierania parametrow, progi pewnosci z wczesniejszych lat.
Nauka na polowie spolek (cwiczenia), sprawdzian na drugiej polowie od 2020 r. Sejf odciety na starcie. Nie steruje nauka z ucz_sie.py.
Wersja 2: ten sam model i te same prognozy co w wersji 1; poprawione przedzialy, nazwy stanow i zapis wszystkich parametrow (uwagi ChatGPT)."""
import datetime, hashlib, json, platform, sys
from pathlib import Path
import numpy as np
import pandas as pd
import lightgbm as lgb
import ucz_sie as U

K = Path(__file__).parent; H, WERSJA = 20, 2
POKRYCIA = (1., .5, .2, .1, .05, .01)
CZESCI = ("drzewa", "logistyczna", "mieszanka")


def cel(P):
    """1 = zamkniecie za 20 sesji wyzsze niz dzis (kurs po korekcie splitow, bez dywidend). Bez zmian = 0. Urwane notowania: ostatni kurs."""
    c = P["close"]; z = (c.ffill().shift(-H) / c - 1).to_numpy(copy=True); z[len(z) - H:] = np.nan; return z


def logit(p): p = np.clip(p, 1e-6, 1 - 1e-6); return np.log(p / (1 - p))
def sig(x): return 1 / (1 + np.exp(-x))


def logistyczna(X, y, kara):
    """Regresja logistyczna metoda Newtona, wyraz wolny bez kary."""
    X = np.c_[np.ones(len(X)), X]; w = np.zeros(X.shape[1]); R = kara * np.eye(len(w)); R[0, 0] = 1e-9
    for _ in range(12):
        p = sig(X @ w); w = w - np.linalg.solve((X * (p * (1 - p))[:, None]).T @ X / len(X) + R, X.T @ (p - y) / len(X) + R @ w)
    return w


def model(X, y):
    X0 = np.nan_to_num(X); w = logistyczna(X0, y, .02)
    m = lgb.LGBMClassifier(n_estimators=200, learning_rate=.03, num_leaves=8, min_child_samples=500, subsample=.7, subsample_freq=1, colsample_bytree=.5, reg_lambda=20, random_state=0, n_jobs=U.WATKI, verbose=-1).fit(X, y)
    def f(Z): a, b = logit(m.predict_proba(Z)[:, 1]), w[0] + np.nan_to_num(Z) @ w[1:]; return a, b, (a + b) / 2
    return f


def czestosc(z, jest):
    """Odsetek wzrostow wsrod znanych wynikow. Brak wyniku nie jest spadkiem."""
    m = jest & np.isfinite(z)
    if not m.any(): raise ValueError("Brak obserwacji do obliczenia czestosci bazowej")
    return float((z[m] > 0).mean())


def prognozy(D, Z, od="2013-01-01"):
    """Rok po roku: nauka na przeszlosci, kalibracja i progi na dwoch ostatnich znanych latach, dopiero potem prognoza."""
    dni, jest = D["dni"], D["jest"]; n = len(dni); testy = np.arange(dni.searchsorted(pd.Timestamp(od)), n - H, H); pierwszy = dni.searchsorted(U.R.START_NAUKI)
    kol = np.random.default_rng(0).permutation(D["cw"]); pol = len(kol) // 2; W = []; X = D["X"]; k = X.shape[2]
    zestawy = [(kol[:pol], kol[pol:], "cwiczenia"), (kol[pol:], kol[:pol], "cwiczenia"), (D["cw"], D["spr"], "sprawdzian")]
    wez = lambda t, s: (X[np.ix_(t, s)].reshape(-1, k).astype(np.float32), Z[np.ix_(t, s)].ravel(), jest[np.ix_(t, s)].ravel())
    for i in range(0, len(testy), 13):
        blok = testy[i:i + 13]; koniec = blok[0] - H                       # ostatni przyklad, ktorego wynik juz znamy
        kal = np.arange(koniec, max(pierwszy + 250, koniec - 500), -10)[::-1]; nauka = np.arange(pierwszy, kal[0] - H + 1, 10)
        for ucz, test, grupa in zestawy:
            A, z, q = wez(nauka, ucz); ok = q & np.isfinite(z); f = model(A[ok], (z[ok] > 0).astype(float))
            A, z, q = wez(kal, ucz); ok = q & np.isfinite(z); S = f(A[ok]); s = S[2]; ab = [logistyczna(x[:, None], (z[ok] > 0).astype(float), 1e-3) for x in S]; a, b = ab[2]; pewn = np.abs(sig(a + b * s) - .5)
            A, z, q = wez(blok, test); S = f(A); p = sig(a + b * S[2]); d = pd.DataFrame(dict(t=np.repeat(blok, len(test)), s=np.tile(test, len(blok)), p=p, zwrot=z))
            d["czestosc"] = czestosc(*wez(np.r_[nauka, kal], ucz)[1:]); d["blok"], d["a"], d["b"] = i // 13, a, b
            for nazwa, x, (a0, b0) in zip(CZESCI, S, ab): d["s_" + nazwa], d["k_" + nazwa] = sig(x), sig(a0 + b0 * x)       # przed kalibracja i po niej
            for u in POKRYCIA[1:]: d[f"prog_{u}"] = np.quantile(pewn, 1 - u)
            W.append(d[q].assign(grupa=grupa))
        print(f"{dni[blok[0]]:%Y-%m} gotowe", flush=True)
    W = pd.concat(W, ignore_index=True); W["data"] = dni[W["t"]]; W["koniec"] = dni[W["t"] + H]
    W = W[(W["grupa"] == "cwiczenia") | (W["data"] >= "2020-01-01")]; return W[np.isfinite(W["zwrot"])].reset_index(drop=True)


def pamiec_bledow(D, W):
    """Drugi model uczy sie na wczesniejszych, juz rozliczonych prognozach: w jakich warunkach pierwszy sie myli? (od 2016 r.)"""
    X = np.c_[D["X"][W["t"], W["s"]].astype(np.float32), W["p"], np.abs(W["p"] - .5)]; traf = ((W["p"] > .5) == (W["zwrot"] > 0)).to_numpy(float)
    W["ufnosc"] = np.nan; t, cw = W["t"].to_numpy(), (W["grupa"] == "cwiczenia").to_numpy(); T = np.unique(t)
    for u in POKRYCIA[1:]: W[f"pprog_{u}"] = np.nan
    for i in range(39, len(T), 13):
        blok = T[i:i + 13]; znane = cw & (t + H <= blok[0]); progi = znane & (t >= blok[0] - 500); nauka = znane & (t + H < blok[0] - 500)
        if nauka.sum() < 2000: continue
        m = lgb.LGBMClassifier(n_estimators=100, learning_rate=.03, num_leaves=4, min_child_samples=500, colsample_bytree=.5, reg_lambda=50, random_state=0, n_jobs=U.WATKI, verbose=-1).fit(X[nauka], traf[nauka])
        q = np.isin(t, blok); W.loc[q, "ufnosc"] = m.predict_proba(X[q])[:, 1]; v = m.predict_proba(X[progi])[:, 1]
        for u in POKRYCIA[1:]: W.loc[q, f"pprog_{u}"] = np.quantile(v, 1 - u)
    return W


def bloki(t, kalendarz):
    """Numer kwartalu (3 kolejne terminy) na pelnym kalendarzu, takze gdy w niektorych terminach nie bylo sygnalu."""
    return np.searchsorted(np.unique(kalendarz), t) // 3


def przedzial(d, t, kalendarz):
    """95%: losujemy cale kwartaly ze wszystkimi spolkami naraz, bo spolki rosna i spadaja razem. Kwartaly bez sygnalu tez biora udzial."""
    ile = (len(np.unique(kalendarz)) - 1) // 3 + 1; b = bloki(t, kalendarz); s, n = np.bincount(b, d, ile), np.bincount(b, minlength=ile); los = np.random.default_rng(0).integers(0, ile, (4000, ile))
    if (n > 0).sum() < 5: return np.array([np.nan, np.nan])                # za malo roznych kwartalow, zeby cokolwiek twierdzic
    S, M = s[los].sum(1), n[los].sum(1); return np.quantile(S[M > 0] / M[M > 0], [.025, .975])


def wiersz(w, wszystkich, kalendarz):
    g, w1 = (w["p"] > .5).to_numpy(), (w["zwrot"] > 0).to_numpy(); tr = g == w1; r = 100 * (tr.astype(float) - w1)
    return dict(n=len(w), k=int(tr.sum()), pokrycie=100 * len(w) / wszystkich, traf=100 * tr.mean(), wzrost=100 * w1.mean(), roznica=r.mean(), ci=przedzial(r, w["t"].to_numpy(), kalendarz), dat=w["t"].nunique(),
                spolek=w["s"].nunique(), na_wzrost=100 * g.mean(), wykryte_w=100 * g[w1].mean() if w1.any() else np.nan, wykryte_s=100 * (~g)[~w1].mean() if (~w1).any() else np.nan)


def przyczyny(D, w):
    """Opis pomylek po fakcie: co poszlo w druga strone? Nie jest uzywany do prognoz."""
    P = D["P"]; c = P["close"]; z = (c.ffill().shift(-H) / c - 1); br = P["branza"].iloc[0]; rynek = z.median(axis=1).to_numpy(); sek = z.T.groupby(br).transform("median").T.to_numpy(); pub = P["publikacja"]
    nowy = ((pub != pub.shift()) & pub.notna() & pub.shift().notna()).rolling(H).sum().shift(-H).to_numpy() > 0
    b = w[(w["p"] > .5) != (w["zwrot"] > 0)]; t, s = b["t"].to_numpy(), b["s"].to_numpy(); g = (b["p"] > .5).to_numpy(); zle = lambda v: (v > 0) != g
    a = zle(rynek[t]); q = ~a & zle(sek[t, s]); r = ~a & ~q & nowy[t, s]; m = ~a & ~q & ~r & (b["zwrot"].abs() < .02).to_numpy(); ile = max(1, len(b))
    return len(b), [("cały rynek poszedł w drugą stronę", 100 * a.sum() / ile), ("tylko branża poszła w drugą stronę", 100 * q.sum() / ile), ("tylko spółka, w tym czasie wyszedł raport", 100 * r.sum() / ile),
                    ("tylko spółka, ruch mniejszy niż 2%", 100 * m.sum() / ile), ("tylko spółka, przyczyna nieustalona", 100 * (~a & ~q & ~r & ~m).sum() / ile)]


def bez_siebie(D, w):
    """Mediana zwrotow rynku i branzy bez badanej spolki."""
    c = D["P"]["close"]; z = (c.ffill().shift(-H) / c - 1).to_numpy(); br = D["P"]["branza"].iloc[0].to_numpy(); T, ti = np.unique(w["t"], return_inverse=True); ryn, sek = (np.full((len(T), z.shape[1]), np.nan) for _ in range(2))
    for s in np.unique(w["s"]):
        q = np.arange(z.shape[1]) != s; ryn[:, s] = np.nanmedian(z[T][:, q], axis=1); q &= br == br[s]
        if q.any(): sek[:, s] = np.nanmedian(z[T][:, q], axis=1)
    return ryn[ti, w["s"]], sek[ti, w["s"]]


def wspolruch(D, w):
    """Jak czesto rynek (branza) szedl przeciwnie do prognozy wsrod pomylek i wsrod trafien; to samo dla reguly "zawsze wzrost"."""
    y = (w["zwrot"] > 0).to_numpy(); W = {}
    for nazwa, x in zip(("rynek", "branża"), bez_siebie(D, w)):
        for kto, g in (("agent", (w["p"] > .5).to_numpy()), ("zawsze wzrost", np.ones(len(w), bool))):
            zle = (x > 0) != g; tr = g == y; W[nazwa, kto] = (100 * zle[~tr].mean() if (~tr).any() else np.nan, 100 * zle[tr].mean() if tr.any() else np.nan)
    return W


def policz(D, W):
    # Prawdziwe znaki zmian, a nie miejsca w rankingu: trend spolki (12 miesiecy bez ostatniego) i rynku (200 sesji).
    c = np.log(D["P"]["adj"]); cr = c.diff().mean(axis=1).fillna(0).cumsum(); S = {}; t, s = W["t"].to_numpy(), W["s"].to_numpy()
    rk, tr, vx = (c.shift(20) - c.shift(252)).to_numpy()[t, s], (cr - cr.shift(200)).to_numpy()[t], D["X"][t, s, D["nazwy"].index("o_vix")].astype(float)
    for grupa in ("cwiczenia", "sprawdzian"):
        m = (W["grupa"] == grupa).to_numpy() & ((W["koniec"] <= "2019-12-31") if grupa == "cwiczenia" else True); w = W[m]; y = (w["zwrot"] > 0).to_numpy(float); kal = w["t"].unique(); pew = (w["p"] - .5).abs(); o = {}
        o["pewnosc"] = [(u, wiersz(q, len(w), kal)) for u in POKRYCIA if len(q := w if u == 1 else w[pew >= w[f"prog_{u}"]]) >= 30]
        v = w[w["ufnosc"].notna()]; o["pamiec"] = [(u, wiersz(q, len(v), v["t"].unique()), wiersz(q2, len(v), v["t"].unique()) if len(q2) >= 30 else None) for u in POKRYCIA[1:] if len(q := v[v["ufnosc"] >= v[f"pprog_{u}"]]) >= 30 for q2 in [v[(v["p"] - .5).abs() >= v[f"prog_{u}"]]]]
        o["trend"] = 100 * float(((rk[m] > 0) == (y > 0)).mean()); o["trend_rynku"] = 100 * float(((tr[m] > 0) == (y > 0)).mean()); o["brier"], o["brier0"] = float(((w["p"] - y) ** 2).mean()), float(((w["czestosc"] - y) ** 2).mean())
        o["kal"] = [(lo, len(q), 100 * q["p"].mean(), 100 * (q["zwrot"] > 0).mean()) for lo in np.arange(.2, .9, .1) if len(q := w[(w["p"] >= lo) & (w["p"] < lo + .1)]) >= 50]
        st, vv = tr[m] > 0, vx[m] > 0; o["stany"] = [(f"rynek przez 200 sesji {'urósł' if a else 'spadł'}, VIX {'powyżej' if b else 'poniżej'} mediany z 3 lat", wiersz(q, len(w), kal)) for a in (0, 1) for b in (0, 1) if len(q := w[(st == a) & (vv == b)]) >= 30]
        o["czesci"] = [(n, etap, 100 * float(((w[k + n] > .5) == (y > 0)).mean()), 100 * float((w[k + n] > .5).mean()), float(((w[k + n] - y) ** 2).mean())) for n in CZESCI for k, etap in (("s_", "przed kalibracją"), ("k_", "po kalibracji"))]
        o["wspolruch"] = wspolruch(D, w)
        o["bledy"] = przyczyny(D, w); o["lata"] = (w["data"].min(), w["data"].max()); S[grupa] = o
    a = S["sprawdzian"]; q = a["pewnosc"][0][1]; naj = max(q["wzrost"], a["trend"], a["trend_rynku"]); S["ok"] = bool(q["ci"][0] > 0 and q["traf"] > naj and a["brier"] < a["brier0"]); return S


def html(S, spolek):
    f = lambda v, k=1: "–" if v is None or not np.isfinite(v) else f"{v:.{k}f}".replace(".", ",").replace("-", "−"); zn = lambda v: ("+" if v > 0 else "") + f(v); ci = lambda q: f"{zn(q['roznica'])} <small>({zn(q['ci'][0])} do {zn(q['ci'][1])})</small>"; il = lambda v: f"{v:,}".replace(",", " ")
    c = ""
    for g, t in (("sprawdzian", "Sprawdzian: obce spółki"), ("cwiczenia", "Ćwiczenia")):
        o = S[g]; a, b = o["lata"]
        c += f"<h2>{t}, {a:%m.%Y}–{b:%m.%Y}</h2><div><table><tr><th>Jak często się odzywa (plan)<th>Faktycznie<th>Trafione<th>Trafność<th>„Zawsze wzrost” na tych samych<th>Różnica, pkt proc.<th>Prognozy wzrostu<th>Terminy / spółki</tr>"
        c += "".join(f"<tr><td>{100 * u:.0f}%<td>{f(q['pokrycie'])}%<td>{il(q['k'])} z {il(q['n'])}<td><b>{f(q['traf'])}%</b><td>{f(q['wzrost'])}%<td>{ci(q)}<td>{f(q['na_wzrost'], 0)}%<td>{q['dat']} / {q['spolek']}</tr>" for u, q in o["pewnosc"]) + "</table></div>"
        q = o["pewnosc"][0][1]; c += f"<p>Wykryte wzrosty: {f(q['wykryte_w'], 0)}%, wykryte spadki: {f(q['wykryte_s'], 0)}%. Znak rocznego trendu spółki trafia {f(o['trend'])}%, znak trendu rynku {f(o['trend_rynku'])}%. Błąd prawdopodobieństwa (Brier, mniej = lepiej): agent {f(o['brier'], 4)}, sama częstość wzrostów {f(o['brier0'], 4)}.</p>"
        if o["pamiec"]: c += "<h3>Pamięć błędów: czy uczenie się na pomyłkach lepiej wybiera chwile?</h3><div><table><tr><th>Plan<th>Faktycznie<th>Trafność z pamięcią błędów<th>„Zawsze wzrost” na tych samych<th>Różnica, pkt proc.<th>Trafność przy zwykłej pewności</tr>" + "".join(f"<tr><td>{100 * u:.0f}%<td>{f(q['pokrycie'])}%<td>{f(q['traf'])}% ({il(q['k'])} z {il(q['n'])})<td>{f(q['wzrost'])}%<td>{ci(q)}<td>{f(r['traf']) + '%' if r else '–'}</tr>" for u, q, r in o["pamiec"]) + "</table></div>"
        c += "<h3>Warunki na rynku</h3><div><table><tr><th>Stan<th>Prognozy<th>Terminy<th>Trafność<th>„Zawsze wzrost”<th>Różnica, pkt proc.</tr>" + "".join(f"<tr><td>{n}<td>{il(q['n'])}<td>{q['dat']}<td>{f(q['traf'])}%<td>{f(q['wzrost'])}%<td>{ci(q)}</tr>" for n, q in o["stany"]) + "</table></div>"
        c += "<h3>Czy podawane szanse są prawdziwe?</h3><div><table><tr><th>Agent mówi: szansa wzrostu<th>Prognozy<th>Średnio podał<th>Naprawdę wzrosło</tr>" + "".join(f"<tr><td>{100 * lo:.0f}–{100 * lo + 10:.0f}%<td>{il(n)}<td>{f(p)}%<td>{f(y)}%</tr>" for lo, n, p, y in o["kal"]) + "</table></div>"
        c += "<h3>Części modelu na tych samych prognozach</h3><div><table><tr><th>Część<th>Etap<th>Trafność<th>Prognozy wzrostu<th>Brier</tr>" + "".join(f"<tr><td>{n}<td>{e}<td>{f(a)}%<td>{f(b, 0)}%<td>{f(x, 4)}</tr>" for n, e, a, b, x in o["czesci"]) + "</table></div>"
        c += "<h3>Jak często rynek i branża szły przeciwnie do prognozy</h3><div><table><tr><th>Odniesienie (bez badanej spółki)<th>Prognozuje<th>Wśród pomyłek<th>Wśród trafień</tr>" + "".join(f"<tr><td>{a}<td>{k}<td>{f(x)}%<td>{f(y)}%</tr>" for (a, k), (x, y) in o["wspolruch"].items()) + "</table></div><p>To współwystępowanie, a nie ustalona przyczyna.</p>"
        n, b = o["bledy"]; c += f"<h3>Co działo się przy pomyłkach ({il(n)})</h3><div><table>" + "".join(f"<tr><td>{x}<td>{f(v, 0)}%</tr>" for x, v in b) + "</table></div>"
    return f"""<!DOCTYPE html><html lang=pl><head><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Wzrośnie czy spadnie?</title><style>body{{font:16px/1.5 system-ui;max-width:1200px;margin:24px auto;padding:0 16px;color:#222;background:#fff}}div{{overflow-x:auto}}table{{border-collapse:collapse;font-size:15px}}td,th{{padding:8px 18px 8px 0;border-bottom:1px solid #ddd;text-align:left;white-space:nowrap}}small{{color:#666}}</style></head><body>
<h1>Wzrośnie czy spadnie za 20 sesji? {'Zaliczone' if S['ok'] else 'Niezaliczone'}</h1><p>{spolek} spółek z USA. Próg ustalony przed testem: na sprawdzianie agent, odpowiadając zawsze, ma trafiać częściej niż „zawsze wzrost” i proste trendy, z całym przedziałem 95% powyżej zera, i podawać lepsze szanse niż sama częstość wzrostów.</p>{c}
<p>W danych brakuje spółek przejętych i zbankrutowanych, więc wzrosty są nieco zbyt częste. Wersja {WERSJA}. Ten sprawdzian był już oglądany, więc nie służy do wyboru kolejnych wersji. To nie porada inwestycyjna.</p></body></html>"""


if __name__ == "__main__":
    D = U.przygotuj(); Z = cel(D["P"]); W = pamiec_bledow(D, prognozy(D, Z)); S = policz(D, W); (K / "raporty").mkdir(exist_ok=True)
    p = K / "raporty" / f"kierunek_v{WERSJA}.html"
    if p.exists() and "--nadpisz" not in sys.argv: raise SystemExit(f"{p.name} juz istnieje. Zmien WERSJA albo dodaj --nadpisz.")
    W.assign(spolka=D["spolki"][W["s"]], kierunek=np.where(W["p"] > .5, "wzrost", "spadek"), wersja=WERSJA).drop(columns=["t", "s"]).to_csv(K / "raporty" / f"kierunek_prognozy_v{WERSJA}.csv.gz", index=False)
    (K / "raporty" / f"kierunek_v{WERSJA}.json").write_text(json.dumps(dict(wersja=WERSJA, kiedy=datetime.datetime.now().isoformat(timespec="seconds"), kod=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), H=H, ziarno=0, spolki=len(D["spolki"]), dane_od=str(D["dni"][0])[:10], dane_do=str(D["dni"][-1])[:10], python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__, lightgbm=lgb.__version__), indent=1), encoding="utf-8")
    p.write_text(html(S, len(D["spolki"])), encoding="utf-8"); print("ZALICZONE" if S["ok"] else "NIEZALICZONE", p)
    for g in ("cwiczenia", "sprawdzian"):
        o = S[g]; print(g, "trend", round(o["trend"], 1), round(o["trend_rynku"], 1), "brier", round(o["brier"], 4), round(o["brier0"], 4), o["bledy"])
        for u, q in o["pewnosc"]: print("  pewnosc", u, {k: np.round(v, 1) for k, v in q.items()})
        for u, q, r in o["pamiec"]: print("  pamiec", u, round(q["pokrycie"], 1), round(q["traf"], 1), "wzrost", round(q["wzrost"], 1), np.round(q["ci"], 1), "zwykla", r and round(r["traf"], 1))
        for n, q in o["stany"]: print("  ", n, q["n"], q["dat"], round(q["traf"], 1), round(q["wzrost"], 1), np.round(q["ci"], 1))
        print("  czesci", [(a, b, round(x, 1), round(q), round(v, 4)) for a, b, x, q, v in o["czesci"]]); print("  wspolruch", {k: np.round(v, 1).tolist() for k, v in o["wspolruch"].items()})
        print("  kalibracja", [(round(a, 1), b, round(c), round(d)) for a, b, c, d in o["kal"]])
    if "--otworz" in sys.argv:
        import webbrowser; webbrowser.open(p.as_uri())
