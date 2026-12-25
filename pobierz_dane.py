"""Jedyny skrypt z dostepem do internetu. Uzycie:
  python pobierz_dane.py wig20        indeks z GPW Benchmark
  python pobierz_dane.py aapl msft    spolki z USA: kursy z Yahoo + raporty z SEC
  python pobierz_dane.py pko.pl       polskie spolki ze Stooq (serwis moze odmowic polaczenia)
  python pobierz_dane.py kronos       model Kronos do porownania (ok. 120 MB)"""
import datetime, io, json, sys, time, urllib.parse, urllib.request, zipfile
from pathlib import Path
import numpy as np
import pandas as pd

ISIN = {"wig20": "PL9999999987"}
CIK = {"aapl": 320193, "msft": 789019, "ko": 21344, "jnj": 200406}   # numery spolek w SEC
katalog = Path(__file__).parent / "dane"
katalog.mkdir(exist_ok=True)


def pobierz(url):
    z = urllib.request.Request(url, headers={"User-Agent": "agent-wykresy/1.0 (personal research)"})
    return urllib.request.urlopen(z, timeout=60).read().decode("utf-8-sig", "replace")


def gpw(isin):
    req = json.dumps([{"isin": isin, "mode": "RANGE", "from": "1994-04-16", "to": f"{datetime.date.today()}"}])
    d = pd.DataFrame(json.loads(pobierz("https://gpwbenchmark.pl/chart-json.php?" + urllib.parse.urlencode({"req": req})))[0]["data"])
    if d.empty:
        raise ValueError("serwis nie zwrocil notowan")
    d["Data"] = pd.to_datetime(d["t"], unit="s", utc=True).dt.tz_convert("Europe/Warsaw").dt.strftime("%Y-%m-%d")
    d = d.rename(columns={"o": "Otwarcie", "h": "Najwyzszy", "l": "Najnizszy", "c": "Zamkniecie"})
    ceny = d[["Otwarcie", "Najwyzszy", "Najnizszy", "Zamkniecie"]]      # w latach 90. zdarza sie max < zamkniecie
    d["Najwyzszy"], d["Najnizszy"] = ceny.max(axis=1), ceny.min(axis=1)
    return d[["Data", "Otwarcie", "Najwyzszy", "Najnizszy", "Zamkniecie"]].to_csv(index=False)


def stooq(symbol):
    tekst = pobierz(f"https://stooq.pl/q/d/l/?s={symbol}&i=d")
    if not tekst.lower().startswith(("data,", "date,")):
        raise ValueError("serwis nie zwrocil CSV: " + tekst[:120].replace("\n", " "))
    return tekst


def ttm(fakty, koniec):
    """Suma z ostatnich 12 miesiecy na dzien `koniec` z faktow {(start, koniec): wartosc}."""
    D = pd.Timedelta
    def znajdz(k, od, do, start=None):
        for (a, b), w in fakty.items():
            if abs(b - k) <= D(days=10) and od <= (b - a).days <= do and (start is None or abs(a - start) <= D(days=10)):
                return a, w
    rok = znajdz(koniec, 350, 380)
    if rok:
        return rok[1]
    for od, do in ((255, 290), (165, 200), (75, 105)):          # najdluzszy okres od poczatku roku
        ytd = znajdz(koniec, od, do)
        if ytd:
            poprz_rok = znajdz(ytd[0], 350, 380)
            poprz_ytd = znajdz(koniec - D(days=364), od, do, ytd[0] - D(days=364))
            return poprz_rok[1] + ytd[1] - poprz_ytd[1] if poprz_rok and poprz_ytd else None


def usa(symbol):
    symbol, _, cik = symbol.partition(":")
    cik = int(cik or CIK.get(symbol, 0))
    if not cik:
        raise ValueError(f"podaj numer CIK spolki, np. {symbol}:320193 (znajdziesz go na sec.gov)")
    y = json.loads(pobierz(f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol.upper()}"
                           f"?period1=1104537600&period2={int(time.time())}&interval=1d&events=div,splits"))["chart"]["result"][0]
    d = pd.DataFrame(y["indicators"]["quote"][0])
    d["adj"] = y["indicators"]["adjclose"][0]["adjclose"]
    d["Data"] = pd.to_datetime(y["timestamp"], unit="s", utc=True).tz_convert("America/New_York").tz_localize(None).normalize()
    d = d.dropna().drop_duplicates("Data").set_index("Data")
    splity = [(pd.Timestamp(w["date"], unit="s"), w["numerator"] / w["denominator"])
              for w in y.get("events", {}).get("splits", {}).values()]

    sec = json.loads(pobierz(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"))["facts"]
    gaap = sec["us-gaap"]
    def fakty(tagi):
        w = [(pd.Timestamp(x["filed"]), pd.Timestamp(x["start"]), pd.Timestamp(x["end"]), x["val"])
             for tag in tagi if tag in gaap for x in gaap[tag]["units"].get("USD", []) if "start" in x]
        return sorted(w, key=lambda x: x[0])
    przychody = fakty(["SalesRevenueNet", "Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax"])
    zysk = fakty(["NetIncomeLoss"])
    akcje = sorted((pd.Timestamp(x["filed"]), pd.Timestamp(x["end"]), x["val"])
                   for x in sec["dei"]["EntityCommonStockSharesOutstanding"]["units"]["shares"])

    wiersze = []
    for dzien in sorted({x[0] for x in zysk}):                  # stan wiedzy w dniu publikacji raportu
        P = {(a, b): w for f, a, b, w in przychody if f <= dzien}
        Z = {(a, b): w for f, a, b, w in zysk if f <= dzien}
        A = [x for x in akcje if x[0] <= dzien]
        if not P or not Z or not A:
            continue
        k = max(b for _, b in Z)
        rok = k - pd.Timedelta(days=364)
        p1, p0, z1, z0 = ttm(P, k), ttm(P, rok), ttm(Z, k), ttm(Z, rok)
        if None in (p1, p0, z1, z0) or min(p1, p0) <= 0:
            continue
        # Kurs z Yahoo jest przeliczony o pozniejsze splity, wiec liczbe akcji przeliczamy tak samo.
        akcji = A[-1][2] * np.prod([x for kiedy, x in splity if kiedy > A[-1][1]])
        wiersze.append((dzien, np.log(p1 / p0), np.clip((z1 - z0) / (abs(z0) + 1e-9), -2, 2), z1 / p1 - z0 / p0, z1 / akcji))
    r = pd.DataFrame(wiersze, columns=["publikacja", "f_wzrost_przychodow", "f_wzrost_zysku", "f_zmiana_marzy", "eps"])
    if r.empty:
        raise ValueError("nie udalo sie odczytac raportow z SEC")
    # Raport jest dostepny dla agenta dopiero od NASTEPNEJ sesji po publikacji.
    d = d.reset_index()
    d["Data"], r["publikacja"] = d["Data"].astype("datetime64[ns]"), r["publikacja"].astype("datetime64[ns]")
    d = pd.merge_asof(d, r, left_on="Data", right_on="publikacja", allow_exact_matches=False)
    d["f_zysk_do_ceny"] = d["eps"] / d["close"]
    d["f_dni_od_raportu"] = (d["Data"] - d["publikacja"]).dt.days.clip(upper=100)
    k = d["adj"] / d["close"]                                   # korekta o dywidendy
    for a, b in (("Otwarcie", "open"), ("Najwyzszy", "high"), ("Najnizszy", "low"), ("Zamkniecie", "close")):
        d[a] = d[b] * k
    d["Wolumen"] = d["volume"]
    kol = ["Data", "Otwarcie", "Najwyzszy", "Najnizszy", "Zamkniecie", "Wolumen"] + [x for x in d if x.startswith("f_")]
    return d.dropna(subset=kol)[kol].to_csv(index=False)


def kronos():
    from huggingface_hub import snapshot_download
    cel = Path(__file__).parent / "kronos"
    wersja = "67b630e67f6a18c9e9be918d9b4337c960db1e9a"
    z = urllib.request.urlopen(f"https://codeload.github.com/shiyu-coder/Kronos/zip/{wersja}", timeout=120).read()
    with zipfile.ZipFile(io.BytesIO(z)) as paczka:
        for n in ("model/__init__.py", "model/kronos.py", "model/module.py", "LICENSE"):
            (cel / n).parent.mkdir(parents=True, exist_ok=True)
            (cel / n).write_bytes(paczka.read(f"Kronos-{wersja}/{n}"))
    for n in ("Kronos-small", "Kronos-Tokenizer-base"):
        snapshot_download("NeoQuasar/" + n, local_dir=cel / n, allow_patterns=["*.json", "*.safetensors"])


bledy = 0
for i, s in enumerate(x.lower() for x in (sys.argv[1:] or ["wig20"])):
    if i: time.sleep(2)
    try:
        if s == "kronos":
            kronos(); print("kronos: pobrany"); continue
        tekst = gpw(ISIN[s]) if s in ISIN else stooq(s[:-3]) if s.endswith(".pl") else usa(s)
        nazwa = s.removesuffix(".pl").partition(":")[0]
        (katalog / f"{nazwa}.csv").write_text(tekst, encoding="utf-8", newline="")
        print(f"{s}: zapisano {len(tekst.splitlines()) - 1} sesji")
    except Exception as e:
        bledy += 1; print(f"{s}: BLAD {type(e).__name__}: {e}")
sys.exit(bool(bledy))
