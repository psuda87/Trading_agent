"""Pobiera (internet) liste komunikatow biezacych ESPI spolek z dywidenda na GPW: data, godzina, tytul. Zrodlo: gpw.pl/komunikaty.
Potem tresc tych, ktore w tytule maja dywidende albo podzial zysku.
Wynik: dane_gpw/espi/{ISIN}.csv.gz i dane_gpw/espi_tresci.jsonl      Uzycie: python pobierz_espi.py   (po pobierz_gpw.py)"""
import csv, gzip, html, json, re, threading, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

K = Path(__file__).parent / "dane_gpw"; LIMIT = 3000


def lista(kod):
    p = [("action", "GPWEspiReportUnion"), ("start", "ajaxSearch"), ("page", "komunikaty"), ("format", "html"), ("lang", "PL"), ("letter", ""), ("offset", 0), ("limit", LIMIT), ("categoryRaports[]", "ESPI"), ("typeRaports[]", "RB"), ("searchText", kod), ("date", "")]
    for i in range(3):
        try:
            time.sleep(1); r = urllib.request.Request("https://www.gpw.pl/ajaxindex.php", data=urllib.parse.urlencode(p).encode(), headers={"User-Agent": "agent-wykresy/1.0 (personal research)", "X-Requested-With": "XMLHttpRequest"})
            t = urllib.request.urlopen(r, timeout=120).read().decode("utf-8", "replace"); break
        except Exception:
            if i == 2: raise
            time.sleep(15)
    W = []
    for x in re.findall(r"<li.*?</li>", t, re.S):
        d = re.search(r"(\d\d)-(\d\d)-(\d{4}) (\d\d:\d\d:\d\d)", x); n = re.search(r"geru_id=(\d+)", x); o = re.search(r"<p>(.*?)</p>", x, re.S)
        if d and n and f"({kod})" in x: W.append((f"{d[3]}-{d[2]}-{d[1]} {d[4]}", n[1], re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", o[1] if o else ""))).strip()))
    return sorted(set(W))



WZOR = re.compile(r"dywidend|podzia\w* zysk|przeznaczeni\w* zysk", re.I)


def tresc(nr):
    for i in range(4):                                         # strona czasem urywa odpowiedz
        try: time.sleep(1); t = urllib.request.urlopen(urllib.request.Request(f"https://www.gpw.pl/komunikat?geru_id={nr}", headers={"User-Agent": "agent-wykresy/1.0 (personal research)"}), timeout=90).read().decode("utf-8", "replace"); break
        except Exception:
            if i == 3: raise
            time.sleep(8)
    x = re.sub(r"\s+", " ", html.unescape(re.sub(r"<script.*?</script>|<[^>]+>", " ", t, flags=re.S))); m = re.search(r"Tre[sś][cć] raportu:?(.*?)(?:Nazwa arkusza|MESSAGE \(|INFORMACJE O PODMIOCIE|Za[lł]ączniki|$)", x, re.S); return (m[1].strip() if m else "")[:6000]


def tresci(S, do="2024-12-27"):
    """Po kolei w kazdej spolce. Gdy komunikat podal kwote na akcje, pomija nastepne z 60 dni: to zwykle ta sama dywidenda (opinia rady, uchwala WZA)."""
    import datetime
    from dywidendy_espi import kwota
    p = K / "espi_tresci.jsonl"; mam = {}; zamek = threading.Lock(); licz = [0, 0, 0]
    if p.exists():
        for l in open(p, encoding="utf-8"): r = json.loads(l); mam[r["id"]] = r["tresc"]
    def spolka(kod):
        q = K / "espi" / f"{kod}.csv.gz"; do_kiedy = ""
        for r in csv.DictReader(gzip.open(q, "rt", encoding="utf-8")) if q.exists() else []:
            if not WZOR.search(r["tytul"]) or r["czas"] >= do or r["czas"] < do_kiedy: continue
            t = mam.get(r["id"])
            if t is None:
                try: t = tresc(r["id"])
                except Exception as e: licz[1] += 1; continue
                with zamek: f.write(json.dumps(dict(r, isin=kod, tresc=t), ensure_ascii=False) + "\n"); f.flush(); licz[0] += 1
            if kwota(t) == kwota(t): do_kiedy = f"{datetime.date.fromisoformat(r['czas'][:10]) + datetime.timedelta(days=60)}"
        licz[2] += 1; licz[2] % 20 == 0 and print(licz, flush=True)
    with open(p, "a", encoding="utf-8") as f, ThreadPoolExecutor(3) as x: list(x.map(spolka, S))
    print("Tresci gotowe: pobrane, bledy, spolki", licz, flush=True)


if __name__ == "__main__":
    (K / "espi").mkdir(exist_ok=True); S = sorted({r["isin"] for r in csv.DictReader(open(K / "dywidendy.csv", encoding="utf-8"))})
    def jedna(kod):
        p = K / "espi" / f"{kod}.csv.gz"
        if p.exists(): return 0
        try: W = lista(kod)
        except Exception as e: print(kod, type(e).__name__, e, flush=True); return 1
        if len(W) >= LIMIT: print("UWAGA: lista ucieta", kod, flush=True)
        t = p.with_suffix(".tmp")
        with gzip.open(t, "wt", newline="", encoding="utf-8") as f: w = csv.writer(f); w.writerow(["czas", "id", "tytul"]); w.writerows(W)
        t.replace(p); print(kod, len(W), W[0][0][:10] if W else "-", flush=True); return 0
    with ThreadPoolExecutor(3) as x: print("Gotowe, bledow", sum(x.map(jedna, S)), flush=True)
    tresci(S)
