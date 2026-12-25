"""Pobiera (internet) dodatkowe dane z raportow SEC i branze spolek z dane_usa. Wynik: dane_dodatkowe.csv, sektory.csv"""
import datetime, sys
from pathlib import Path
import numpy as np
import pandas as pd
from pobierz_spolki import pobierz, kandydaci, ttm, dz

K = Path(__file__).parent
STANY = {"kapital": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"], "aktywa": ["Assets"],
         "dlug": ["LongTermDebt", "LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations"]}
SUMY = {"zysk": ["NetIncomeLoss"], "brutto": ["GrossProfit"], "skup": ["PaymentsForRepurchaseOfCommonStock"], "dywidendy": ["PaymentsOfDividendsCommonStock", "PaymentsOfDividends"],
        "inwestycje": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"], "badania": ["ResearchAndDevelopmentExpense"]}


def splity(symbole):
    p = K / "rynek" / "stock_split_events.parquet"
    src = str(p) if p.exists() else "https://huggingface.co/datasets/defeatbeta/yahoo-finance-data/resolve/main/data/US/stock_split_events.parquet"
    d = pd.read_parquet(src); d = d[d["symbol"].isin(symbole)]; w = {}
    for s, x, k in d[["symbol", "report_date", "split_factor"]].itertuples(index=False):
        a, b = map(float, k.split(":")); w.setdefault(s, []).append((dz(str(x)[:10]), a / b))
    return w


def spolka(cik, spl):
    g = pobierz(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json")["facts"].get("us-gaap", {})
    st = {n: sorted((dz(x["filed"]), dz(x["end"]), x["val"], -i) for i, t in enumerate(T) if t in g for x in g[t]["units"].get("USD", []) if "start" not in x) for n, T in STANY.items()}
    su = {n: sorted((dz(x["filed"]), dz(x["start"]), dz(x["end"]), x["val"]) for t in T if t in g for x in g[t]["units"].get("USD", []) if "start" in x) for n, T in SUMY.items()}
    ak = sorted((dz(x["filed"]), dz(x["end"]), x["val"]) for x in g.get("WeightedAverageNumberOfDilutedSharesOutstanding", {}).get("units", {}).get("shares", []) if "start" in x)
    ak = [(f, e, v * float(np.prod([m for d, m in spl if d > f]))) for f, e, v in ak if v > 0]
    w = []
    for d in sorted({x[0] for x in su["zysk"]}):                      # tylko to, co bylo opublikowane do dnia d
        k = max(x[2] for x in su["zysk"] if x[0] <= d)
        def stan(n, kiedy):
            c = [x for x in st[n] if x[0] <= d and abs(x[1] - kiedy) <= 20]
            return max(c, key=lambda x: (x[3], x[0]))[2] if c else np.nan
        def akcje(kiedy):
            c = [x for x in ak if x[0] <= d and abs(x[1] - kiedy) <= 20]
            return max(c, key=lambda x: x[0])[2] if c else np.nan
        def suma(n, kiedy):
            F = {(a, b): v for f, a, b, v in su[n] if d - 1200 < f <= d}
            return ttm(F, kiedy) if F else np.nan
        A, A0, n, n0 = stan("aktywa", k), stan("aktywa", k - 364), akcje(k), akcje(k - 364)
        A = A if A and A > 0 else np.nan
        zy, zy0 = suma("zysk", k), suma("zysk", k - 91)
        w.append((pd.Timestamp.fromordinal(d), stan("kapital", k) / n, n, A / A0 - 1 if A0 and A0 > 0 else np.nan, zy / A, suma("brutto", k) / A, stan("dlug", k) / A,
                  suma("skup", k) / n, suma("dywidendy", k) / n, suma("inwestycje", k) / A, suma("badania", k) / n, n / n0 - 1, (zy - zy0) / n))
    return w


if __name__ == "__main__":
    mam = {p.stem for p in (K / "dane_usa").glob("*.csv")}
    W = pd.read_csv(K / "spolki_wybor.csv"); W = W[W["stan"] == "ok"]; nazwy = {n: c for _, c, n in kandydaci()}
    spl, R, S = splity(mam), [], []
    if "--dobierz" in sys.argv:                          # tylko spolki, ktorych jeszcze nie ma
        R = [tuple(x) for x in pd.read_csv(K / "dane_dodatkowe.csv", parse_dates=["publikacja"]).itertuples(index=False)]
        S = [tuple(x) for x in pd.read_csv(K / "sektory.csv").itertuples(index=False)]; W = W[~W["symbol"].isin({x[0] for x in S})]
    for i, (s, n) in enumerate(W[["symbol", "nazwa"]].itertuples(index=False), 1):
        if s not in mam or n not in nazwy: print("brak", s, n); continue
        try:
            R += [(s, *x) for x in spolka(nazwy[n], spl.get(s, []))]
            x = pobierz(f"https://data.sec.gov/submissions/CIK{nazwy[n]:010d}.json"); S.append((s, x.get("sic") or "0", x.get("sicDescription")))
        except Exception as e:
            print(s, type(e).__name__, e)
        if i % 25 == 0: print(i, flush=True)
    kol = ["symbol", "publikacja", "ksiega_akcja", "akcje", "wzrost_aktywow", "zwrot_z_aktywow", "marza_brutto", "dlug", "skup_akcja", "dywidenda_akcja", "inwestycje", "badania_akcja", "zmiana_akcji", "zaskoczenie_akcja"]
    pd.DataFrame(R, columns=kol).replace([np.inf, -np.inf], np.nan).to_csv(K / "dane_dodatkowe.csv", index=False)
    pd.DataFrame(S, columns=["symbol", "sic", "branza"]).to_csv(K / "sektory.csv", index=False); print("Gotowe:", len(R), "raportow,", len(S), "spolek")
