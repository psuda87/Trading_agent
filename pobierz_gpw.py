"""Pobiera (internet) dywidendy z GPW (Strefa Inwestorow) i kursy tych spolek (gpw.pl). Wynik: dane_gpw/dywidendy.csv i katalog dane_gpw/kursy"""
import csv, datetime, gzip, html, json, re, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

K = Path(__file__).parent / "dane_gpw"; K.mkdir(exist_ok=True)


def pobierz(url):
    for i in range(3):
        try:
            time.sleep(.8)
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "agent-wykresy/1.0 (personal research)"}), timeout=60).read().decode("utf-8", "replace")
        except Exception:
            if i == 2: raise
            time.sleep(10)


def wiersze(t):
    for r in re.findall(r"<tr.*?</tr>", t, re.S):
        yield [html.unescape(re.sub(r"<[^>]+>|\s+", " ", c)).strip() for c in re.findall(r"<t[hd].*?</t[hd]>", r, re.S)]


if __name__ == "__main__":
    rok, D = datetime.date.today().year, {}
    for r in range(2005, rok + 1):
        try: t = pobierz(f"https://strefainwestorow.pl/dane/dywidendy/{r}")
        except urllib.error.HTTPError as e: print(r, "brak listy", e.code, flush=True); continue
        n = len(D)
        for r_ in re.findall(r"<tr.*?</tr>", t, re.S):
            w = next(wiersze(r_), []); kod = re.search(r"/notowania/spolki/([A-Z0-9]{12})/", r_)
            if kod and len(w) >= 6 and re.fullmatch(r"\d\d\.\d\d\.\d{4}", w[3][:10]): D[(kod[1], "-".join(w[3][:10].split(".")[::-1]), w[5])] = (w[0], w[4])
        print(r, len(D) - n, flush=True)
    with open(K / "dywidendy.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["isin", "dzien_dywidendy", "kwota", "spolka", "stopa"]); w.writerows([(*k, *v) for k, v in sorted(D.items())])
    (K / "kursy").mkdir(exist_ok=True); S = ["PL9999999995", *sorted({k[0] for k in D})]; print("spolek", len(S) - 1, flush=True)      # pierwszy: WIG
    from concurrent.futures import ThreadPoolExecutor
    def kursy(kod):
        p = K / "kursy" / f"{kod}.csv.gz"
        if p.exists() and time.time() - p.stat().st_mtime < 5 * 86400: return
        q = json.dumps([{"isin": kod, "mode": "RANGE", "from": "2005-01-01", "to": f"{datetime.date.today()}"}])
        try: d = json.loads(pobierz("https://www.gpw.pl/chart-json.php?" + urllib.parse.urlencode({"req": q})))[0].get("data") or []
        except Exception as e: print(kod, type(e).__name__, e, flush=True); return
        t = p.with_suffix(".tmp")
        with gzip.open(t, "wt", newline="") as f:                 # znacznik czasu to polnoc w Warszawie
            w = csv.writer(f); w.writerow(["date", "o", "h", "l", "c", "v"])
            for z in d: w.writerow([(datetime.datetime.fromtimestamp(z["t"], datetime.timezone.utc) + datetime.timedelta(hours=3)).date(), z["o"], z["h"], z["l"], z["c"], z.get("v", "")])
        t.replace(p)
    with ThreadPoolExecutor(3) as x: list(x.map(kursy, S))
    print("Gotowe", flush=True)
