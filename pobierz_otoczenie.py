"""Pobiera (internet) dane o otoczeniu rynku do otoczenie.csv: VIX, rentownosci, spread kredytowy i ropa z FRED, kurs USD/PLN z NBP."""
import csv, datetime, io, json, time, urllib.request
from pathlib import Path

OD = "2006-01-01"


def pobierz(url):
    for i in range(3):
        try:
            z = urllib.request.Request(url, headers={"User-Agent": "agent-wykresy/1.0 (personal research)", "Accept": "*/*"})
            return urllib.request.urlopen(z, timeout=60).read().decode()
        except Exception:
            if i == 2: raise
            time.sleep(5)


D = {}
for kol, kod in (("vix", "VIXCLS"), ("r10", "DGS10"), ("r2", "DGS2"), ("kredyt", "BAA10Y"), ("ropa", "DCOILWTICO")):
    for w in list(csv.reader(io.StringIO(pobierz(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={kod}&cosd={OD}"))))[1:]:
        if len(w) == 2 and w[1] not in ("", "."):
            D.setdefault(w[0], {})[kol] = float(w[1])
a, dzis = datetime.date.fromisoformat(OD), datetime.date.today()
while a <= dzis:
    b = min(a + datetime.timedelta(days=360), dzis)
    for x in json.loads(pobierz(f"https://api.nbp.pl/api/exchangerates/rates/a/usd/{a}/{b}/?format=json"))["rates"]:
        D.setdefault(x["effectiveDate"], {})["usdpln"] = x["mid"]
    a = b + datetime.timedelta(days=1); time.sleep(.3)
p = Path(__file__).parent / "otoczenie.csv"
with open(p.with_suffix(".tmp"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["date", "vix", "r10", "r2", "usdpln", "kredyt", "ropa"])
    for d in sorted(D): w.writerow([d] + [D[d].get(k, "") for k in ("vix", "r10", "r2", "usdpln", "kredyt", "ropa")])
p.with_suffix(".tmp").replace(p)
print("Otoczenie rynku:", len(D), "dni, do", max(D))
