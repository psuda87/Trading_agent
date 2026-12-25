"""Pobiera ok. 100 spolek z USA (internet). Uzycie: python pobierz_spolki.py [liczba] [--dobierz]
Kandydaci = najwieksze przychody w 2010 r. wg SEC, zeby nie wybierac firm, o ktorych dzis wiemy, ze urosly."""
import datetime, json, sys, time, urllib.error, urllib.request
from pathlib import Path
import numpy as np
import pandas as pd

KAT = Path(__file__).parent / "dane_usa"
KAT.mkdir(exist_ok=True)
dz = lambda s: datetime.date.fromisoformat(s).toordinal()


def pobierz(url):
    for proba in range(4):
        time.sleep(0.25)
        try:
            z = urllib.request.Request(url, headers={"User-Agent": "agent-wykresy/1.0 (personal research)"})
            return json.loads(urllib.request.urlopen(z, timeout=60).read())
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503) or proba == 3:
                raise
        except OSError:
            if proba == 3:
                raise
        time.sleep(10 * (proba + 1))


def kandydaci():
    w = {}
    for tag in ("Revenues", "SalesRevenueNet"):
        for x in pobierz(f"https://data.sec.gov/api/xbrl/frames/us-gaap/{tag}/USD/CY2010.json")["data"]:
            w[x["cik"]] = max(x["val"], w.get(x["cik"], (0,))[0]), x["entityName"]
    return sorted(((v, cik, n) for cik, (v, n) in w.items()), reverse=True)


def ttm(F, k):
    """Ostatnie 12 miesiecy konczace sie w dniu k; F = {(start, koniec): wartosc}."""
    def znajdz(koniec, od, do, start=None):
        for (a, b), v in F.items():
            if abs(b - koniec) <= 10 and od <= b - a <= do and (start is None or abs(a - start) <= 10):
                return a, v
    rok = znajdz(k, 350, 380)
    if rok:
        return rok[1]
    for od, do in ((255, 290), (165, 200), (75, 105)):
        y = znajdz(k, od, do)
        if y:
            r, p = znajdz(y[0], 350, 380), znajdz(k - 364, od, do, y[0] - 364)
            return r[1] + y[1] - p[1] if r and p else np.nan
    return np.nan


def raporty(cik, splity):
    g = pobierz(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json")["facts"].get("us-gaap", {})
    def fakty(tagi, jedn="USD"):
        return sorted((dz(x["filed"]), dz(x["start"]), dz(x["end"]), x["val"]) for t in tagi if t in g
                      for x in g[t]["units"].get(jedn, []) if "start" in x)
    S = {"p": fakty(["SalesRevenueNet", "Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax"]),
         "z": fakty(["NetIncomeLoss"]), "g": fakty(["NetCashProvidedByUsedInOperatingActivities"])}
    akcje = fakty(["WeightedAverageNumberOfDilutedSharesOutstanding"], "shares")
    w = []
    for d in sorted({x[0] for x in S["z"]}):                       # stan wiedzy w dniu publikacji
        F = {n: {(a, b): v for f, a, b, v in s if d - 1200 < f <= d} for n, s in S.items()}
        A = [x for x in akcje if x[0] <= d]
        k = max(b for _, b in F["z"])
        T = {n: (ttm(f, k), ttm(f, k - 364)) for n, f in F.items()}
        (p1, p0), (z1, z0), (g1, _) = T["p"], T["z"], T["g"]
        ok = p1 > 0 and p0 > 0
        n = np.nan
        if A:
            naj = max(A, key=lambda x: (x[2], x[0]))
            n = naj[3] * np.prod([m for kiedy, m in splity if kiedy > naj[0]])   # tak samo jak kurs Yahoo
        n = n if n and n > 0 else np.nan
        w.append((pd.Timestamp.fromordinal(d), np.log(p1 / p0) if ok else np.nan, (z1 - z0) / (abs(z0) + 1),
                  z1 / p1 - z0 / p0 if ok else np.nan, z1 / n, g1 / n))
    return pd.DataFrame(w, columns=["publikacja", "wzrost_przychodow", "wzrost_zysku", "zmiana_marzy", "zysk_akcja", "gotowka_akcja"])


ZBIOR = "https://huggingface.co/datasets/defeatbeta/yahoo-finance-data/resolve/main/data/US/"   # licencja ODC-By
PLIKI = ("stock_prices.parquet", "stock_split_events.parquet", "stock_dividend_events.parquet")


def wczytaj_rynek(symbole):
    r = Path(__file__).parent / "rynek"
    r.mkdir(exist_ok=True)
    for p in PLIKI:
        if not (r / p).exists():
            print("Pobieram", p, flush=True)
            urllib.request.urlretrieve(ZBIOR + p, r / (p + ".tmp"))
            (r / (p + ".tmp")).rename(r / p)
    f = [("symbol", "in", list(symbole))]
    ceny, splity, dyw = (pd.read_parquet(r / p, filters=f) for p in PLIKI)
    return {n: {k: g for k, g in d.groupby("symbol")} for n, d in (("ceny", ceny), ("splity", splity), ("dyw", dyw))}


def spolka(cik, symbol, R):
    if symbol not in R["ceny"]:
        raise ValueError("brak kursow w zbiorze")
    d = R["ceny"][symbol][["report_date", "close", "volume"]].rename(columns={"report_date": "date"})
    d["date"], d["close"] = pd.to_datetime(d["date"]), d["close"].astype(float)
    d = d.dropna().drop_duplicates("date").sort_values("date")
    d = d[d["date"] >= "2008-01-01"].reset_index(drop=True)
    if d.empty or d["date"].iloc[0] > pd.Timestamp("2010-06-30"):
        raise ValueError("brak kursow sprzed polowy 2010")
    # Zwrot z dywidenda (adj), bo inaczej jej odciecie wyglada jak spadek kursu.
    dyw = pd.Series(0.0, index=d["date"])
    if symbol in R["dyw"]:
        w = R["dyw"][symbol]
        w = pd.Series(w["amount"].astype(float).to_numpy(), index=pd.to_datetime(w["report_date"])).groupby(level=0).sum()
        dyw = w.reindex(d["date"]).fillna(0.0)
    c = d["close"].to_numpy()
    zw = np.r_[1.0, (c[1:] + dyw.to_numpy()[1:]) / c[:-1]]
    d["adj"] = c[0] * np.cumprod(zw)
    spl = []
    if symbol in R["splity"]:
        for x, k in R["splity"][symbol][["report_date", "split_factor"]].itertuples(index=False):
            na, z = map(float, k.split(":"))
            spl.append((dz(str(x)[:10]), na / z))
    r = raporty(cik, spl)
    if len(r) < 20:
        raise ValueError("za malo raportow w wymaganym formacie")
    d["date"], r["publikacja"] = d["date"].astype("datetime64[ns]"), r["publikacja"].astype("datetime64[ns]")
    # Raport widoczny dopiero od nastepnej sesji po publikacji.
    d = pd.merge_asof(d, r, left_on="date", right_on="publikacja", allow_exact_matches=False)
    # Czasem liczba akcji jest w raporcie podana w zlej jednostce: absurdalna wycena = brak danych.
    zle = (d["zysk_akcja"] / d["close"]).abs() > 2
    d.loc[zle, ["zysk_akcja", "gotowka_akcja"]] = np.nan
    return d


if __name__ == "__main__":
    ile = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    K = kandydaci()[:2 * ile]
    symbole = {}
    for _, cik, _ in K:
        t = pobierz(f"https://data.sec.gov/submissions/CIK{cik:010d}.json").get("tickers") or []
        t = [x for x in t if "-P" not in x]                        # bez akcji uprzywilejowanych
        if t and t[0] not in symbole.values():
            symbole[cik] = t[0]
    R = wczytaj_rynek(symbole.values())
    DOBIERZ = "--dobierz" in sys.argv                    # zostaw pobrane spolki, dociagnij tylko brakujace
    dziennik, mam = [], 0
    for poz, (przych, cik, nazwa) in enumerate(K, 1):
        if mam >= ile:
            break
        stan = "ok"
        try:
            if cik not in symbole:
                raise ValueError("nie jest juz notowana pod tym numerem (przejecie, bankructwo, zmiana struktury)")
            if not (DOBIERZ and (KAT / f"{symbole[cik]}.csv").exists()):
                spolka(cik, symbole[cik], R).to_csv(KAT / f"{symbole[cik]}.csv", index=False)
            mam += 1
        except Exception as e:
            stan = f"{type(e).__name__}: {e}"
        dziennik.append((poz, nazwa, symbole.get(cik, ""), przych, stan))
        print(poz, nazwa, symbole.get(cik, ""), stan, flush=True)
    pd.DataFrame(dziennik, columns=["pozycja", "nazwa", "symbol", "przychody_2010", "stan"]).to_csv(Path(__file__).parent / "spolki_wybor.csv", index=False)
    print(f"Pobrane: {mam} z {len(dziennik)} kandydatow")
