"""Pobiera (internet) dywidendy z GPW (Strefa Inwestorow) i kursy tych spolek (gpw.pl). Wynik: dane_gpw/dywidendy.csv i dane_gpw/kursy.csv.gz"""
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
    rok, D = datetime.date.today().year, []
    for r in range(2009, rok + 1):
        n = len(D)
        try: strona = pobierz(f"https://strefainwestorow.pl/dane/dywidendy/lista-dywidend/{r}")
        except urllib.error.HTTPError as e: print(r, "brak listy", e.code); continue
        for w in wiersze(strona):
            if len(w) >= 6 and re.fullmatch(r"\d\d\.\d\d\.\d{4}", w[3][:10]) and (m := re.search(r"([\d.,]+)\s*%", w[4])):
                D.append((w[0], w[1], "-".join(w[3][:10].split(".")[::-1]), float(m[1].replace(",", ".")), w[5]))
        print(r, len(D) - n, flush=True)
    csv.writer(open(K / "dywidendy.csv", "w", newline="", encoding="utf-8")).writerows([("spolka", "ticker", "dzien_dywidendy", "stopa", "kwota"), *sorted(set(D))])
    isin = {}
    for r in range(2009, rok + 1):                       # lista z kazdego roku, zeby objac tez spolki wycofane z gieldy
        for d in ("05-14", "11-20"):
            q = datetime.date.fromisoformat(f"{r}-{d}")
            while q.weekday() > 4: q += datetime.timedelta(days=1)
            if q > datetime.date.today(): continue
            for w in wiersze(pobierz(f"https://www.gpw.pl/archiwum-notowan-full?type=10&instrument=&date={q:%d-%m-%Y}")):
                if len(w) > 3 and re.fullmatch(r"[A-Z]{2}[A-Z0-9]{10}", w[1]): isin[w[0]] = w[1]
        print("lista", r, len(isin), flush=True)
    S = sorted({x[0] for x in D}); brak = [x for x in S if x not in isin]; print("spolek z dywidenda", len(S), "bez kodu", len(brak), brak[:30], flush=True)
    byly = set()
    with gzip.open(K / "kursy.csv.gz", "wt", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["spolka", "date", "o", "h", "l", "c", "v"])
        for i, x in enumerate(["WIG", *[x for x in S if x in isin]]):
            kod = "PL9999999995" if x == "WIG" else isin[x]
            if kod in byly: continue
            byly.add(kod); q = json.dumps([{"isin": kod, "mode": "RANGE", "from": "2008-01-01", "to": f"{datetime.date.today()}"}])
            try: d = json.loads(pobierz("https://www.gpw.pl/chart-json.php?" + urllib.parse.urlencode({"req": q})))[0]["data"]
            except Exception as e: print(x, e); continue
            for z in d:                                       # znacznik czasu to polnoc w Warszawie
                w.writerow([x, (datetime.datetime.fromtimestamp(z["t"], datetime.timezone.utc) + datetime.timedelta(hours=3)).date(), z["o"], z["h"], z["l"], z["c"], z.get("v", "")])
            if i % 50 == 0: print(i, x, len(d), flush=True)
    print("Gotowe:", len(byly), "spolek")
