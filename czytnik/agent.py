"""Dziennik prognoz i nauka (offline).
  python agent.py rozlicz          dopisuje wyniki prognoz, ktorym minelo 20 sesji, i uczy model
  python agent.py zapisz oceny.json    zapisuje nowe prognozy (zapisanych nie da sie zmienic)
  python agent.py raport           tworzy raport.html"""
import datetime, html, json, os, sys
from pathlib import Path
import numpy as np
import pandas as pd

K = Path(__file__).parent
PLIK = K / os.environ.get("DZIENNIK", "dziennik.csv")       # tryb lokalny prowadzi osobny dziennik
CECHY = ["ton", "prognoza", "popyt", "marze", "ryzyko", "odpowiedzi"]       # oceny od -2 (zle dla spolki) do 2 (dobre)
H = 20
KOL = ["id", "symbol", "konferencja", "zapisano", "kurs_z_dnia", *CECHY, "uzasadnienie", "zmiennosc",
       "stala_z", "uczaca_z", "nauczona_na", "wejscie", "wyjscie", "wynik"]
SREDNIA_0 = np.full(len(CECHY), 0.05)     # wiedza startowa: lepsze oceny = minimalnie lepszy kurs
PEWNOSC_0 = 60.0                          # ile "wartych" obserwacji ma wiedza startowa; hamuje pochopna nauke


def dziennik():
    p = PLIK
    return pd.read_csv(p, dtype={"uzasadnienie": str, "wejscie": str, "wyjscie": str}) if p.exists() else pd.DataFrame(columns=KOL)


def kursy():
    d = pd.read_csv(K / "kursy.csv")
    c, y = d.pivot(index="date", columns="symbol", values="close"), d.pivot(index="date", columns="symbol", values="dyw").fillna(0)
    c = c[c.notna().mean(axis=1) > 0.5]
    return c, np.log((c + y.reindex(c.index)) / c.shift())             # zwrot z dywidenda


def wagi(D):
    """Bayesowska regresja: im wiecej rozliczonych prognoz, tym mniej znaczy wiedza startowa."""
    r = D[D["wynik"].notna()]
    X = r[CECHY].to_numpy(float) / 2
    y = (r["wynik"] / 100 / (r["zmiennosc"] * np.sqrt(H))).clip(-3, 3).to_numpy(float)
    A = X.T @ X + PEWNOSC_0 * np.eye(len(CECHY))
    return np.linalg.solve(A, X.T @ y + PEWNOSC_0 * SREDNIA_0), len(r)


def zapisz(plik):
    D, (c, r) = dziennik(), kursy()
    w, n = wagi(D)
    wzgl = r.sub(r.mean(axis=1), axis=0)
    teraz = datetime.datetime.now(datetime.timezone.utc)
    nowe = []
    for o in json.loads(Path(plik).read_text(encoding="utf-8")):
        ident = f"{o['symbol']}_{o['konferencja']}"
        if ident in set(D["id"]) | {x["id"] for x in nowe}:
            print("POMINIETO, juz zapisana:", ident); continue
        if o["symbol"] not in c or any(type(o[k]) is not int or not -2 <= o[k] <= 2 for k in CECHY) or not o["uzasadnienie"].strip():
            sys.exit(f"Bledna ocena: {ident}")
        x = np.array([o[k] for k in CECHY]) / 2
        nowe.append(dict(id=ident, symbol=o["symbol"], konferencja=o["konferencja"], zapisano=teraz.strftime("%Y-%m-%d %H:%M"),
                         kurs_z_dnia=c.index[-1], **{k: o[k] for k in CECHY}, uzasadnienie=o["uzasadnienie"],
                         zmiennosc=round(wzgl[o["symbol"]].tail(120).std(), 5), stala_z=round(x @ SREDNIA_0, 4), uczaca_z=round(x @ w, 4), nauczona_na=n))
    if nowe:
        N = pd.DataFrame(nowe, columns=KOL)
        (pd.concat([D, N]) if len(D) else N).to_csv(PLIK, index=False)
    print("Zapisano prognoz:", len(nowe))


def rozlicz():
    D, (c, r) = dziennik(), kursy()
    ile = 0
    for i, x in D[D["wynik"].isna()].iterrows():
        po = np.flatnonzero(c.index > x["zapisano"][:10])              # kupno na zamknieciu pierwszej sesji PO dniu zapisu
        if len(po) <= H or x["symbol"] not in r:
            continue
        okres = r.iloc[po[0] + 1:po[0] + 1 + H]
        if okres[x["symbol"]].isna().any():
            print("Brak kursow:", x["id"]); continue
        wszystkie = np.exp(okres.dropna(axis=1).sum()) - 1
        D.loc[i, ["wejscie", "wyjscie"]] = [c.index[po[0]], c.index[po[0] + H]]
        D.loc[i, "wynik"] = round(100 * (wszystkie[x["symbol"]] - wszystkie.mean()), 3)     # pkt proc. wzgledem sredniej
        ile += 1
    if ile:
        D.to_csv(PLIK, index=False)
    w, n = wagi(D)
    print(f"Rozliczono teraz: {ile}. Razem rozliczonych: {n}."); print("Wagi:", dict(zip(CECHY, w.round(3).tolist())))


def raport():
    D, (c, _) = dziennik(), kursy()
    w, n = wagi(D)
    pl = lambda v, k=1: f"{v:+.{k}f}".replace(".", ",").replace("-", "−")
    R, O = D[D["wynik"].notna()], D[D["wynik"].isna()]
    pct = lambda d, k: 100 * d[k] * d["zmiennosc"] * np.sqrt(H)
    if n:
        def traf(k):
            t = np.sign(R[k]) == np.sign(R["wynik"]); m = R[k] != 0
            return f"{t[m].sum()} z {m.sum()}"
        stan = f"<p>Rozliczone prognozy: <b>{n}</b>. Trafiony kierunek: agent uczący się {traf('uczaca_z')}, zasady startowe bez nauki {traf('stala_z')}.</p>"
        if n < 100: stan += "<p>To za mało, żeby odróżnić umiejętność od przypadku. Pierwszy wniosek po ok. 100 rozliczeniach, pewniejszy po 200.</p>"
    else:
        stan = "<p>Nic nie jest jeszcze rozliczone. Każda prognoza czeka 20 sesji.</p>"
    def tab(d, wyn):
        if d.empty: return "<p>Brak.</p>"
        s = "<div><table><tr><th>Spółka<th>Konferencja<th>Zapisano<th>Prognoza względem średniej<th>Zakres 80%" + ("<th>Wynik" if wyn else "") + "<th>Dlaczego</tr>"
        for (_, x), p in zip(d.iterrows(), pct(d, "uczaca_z")):
            z = 128 * x["zmiennosc"] * np.sqrt(H)
            s += f"<tr><td><b>{x['symbol']}</b><td>{x['konferencja']}<td>{x['zapisano'][:10]}<td>{pl(p)}<td>{pl(p - z)} do {pl(p + z)}" + (f"<td><b>{pl(x['wynik'])}</b>" if wyn else "") + f"<td class=u>{html.escape(x['uzasadnienie'])}</tr>"
        return s + "</table></div>"
    wt = "".join(f"<tr><td>{k}<td>{pl(a, 3)}<td>{pl(b, 3)}</tr>" for k, a, b in zip(["ton", "prognoza zarządu", "popyt", "marże", "ryzyko", "odpowiedzi na pytania"], SREDNIA_0, w))
    PLIK.with_name(PLIK.stem.replace("dziennik", "raport") + ".html").write_text(f"""<!DOCTYPE html><html lang=pl><head><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Dziennik agenta</title>
<style>body{{font:16px/1.5 system-ui;max-width:1100px;margin:24px auto;padding:0 16px;color:#222;background:#fff}}div{{overflow-x:auto}}table{{border-collapse:collapse}}
td,th{{padding:8px 12px;border-bottom:1px solid #ddd;text-align:left;vertical-align:top;white-space:nowrap}}.u{{white-space:normal;min-width:300px}}</style></head><body>
<h1>Dziennik agenta</h1><p>Kursy do {c.index[-1]}. Prognozy w punktach procentowych: o ile spółka wypadnie lepiej lub gorzej od średniej {c.shape[1]} spółek przez {H} sesji.</p>{stan}
<h2>Otwarte prognozy ({len(O)})</h2>{tab(O[::-1], False)}<h2>Rozliczone ({n})</h2>{tab(R[::-1], True)}
<h2>Czego się nauczył</h2><p>Waga każdej oceny na starcie i teraz. Dodatnia: lepsza ocena podnosi prognozę.</p><div><table><tr><th>Ocena<th>Start<th>Teraz</tr>{wt}</table></div>
<p>To eksperyment na papierze, nie porada inwestycyjna.</p></body></html>""", encoding="utf-8")
    print("raport gotowy")


if __name__ == "__main__":
    {"rozlicz": rozlicz, "raport": raport, "zapisz": lambda: zapisz(sys.argv[2])}[sys.argv[1]]()
