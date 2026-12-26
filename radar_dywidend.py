"""Radar dywidend GPW: lapie nowe komunikaty ESPI z kwota dywidendy i prowadzi test NA PAPIERZE. Zadnych zlecen, zadnych pieniedzy.
Uzycie: python radar_dywidend.py [--petla] [--otworz]      Wynik: raporty/radar_dywidend.html, dziennik: nauka/radar_dziennik.json

Zasady ustalone 26.12.2026, przed pierwsza transakcja. Nie zmieniac w trakcie testu:
- sygnal: pierwszy komunikat w cyklu z kwota na akcje, stopa co najmniej 6% kursu z dnia komunikatu, typowy obrot co najmniej 100 tys. zl,
- kupno na zamknieciu nastepnej sesji po dniu komunikatu, sprzedaz na ostatniej sesji z prawem do dywidendy (najpozniej po 120 sesjach),
- koszt 0,8%, porownanie z indeksem WIG; licza sie tylko komunikaty od 27.12.2026, wczesniejsze sa podgladem,
- ocena po 30 zakonczonych transakcjach. Nizsze stopy sa zapisywane dla porownania."""
import csv, datetime, html, json, os, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
import numpy as np
import pobierz_espi as P
from dywidendy_espi import kwota
from pobierz_gpw import pobierz, wiersze

K = Path(__file__).parent; DZ = K / "nauka" / "radar_dziennik.json"; START, PODGLAD, PROG, MAKS, KOSZT, OBROT, WIG, CEL = "2026-12-27", "2026-10-01", 6., 120, .8, 100_000, "PL9999999995", 30
NAG = {"User-Agent": "agent-wykresy/1.0 (personal research)"}


def komunikaty(dzien):
    """Biezace komunikaty ESPI wszystkich spolek z jednego dnia, ktore w tytule maja dywidende albo podzial zysku."""
    p = [("action", "GPWEspiReportUnion"), ("start", "ajaxSearch"), ("page", "komunikaty"), ("format", "html"), ("lang", "PL"), ("letter", ""), ("offset", 0), ("limit", 1000), ("categoryRaports[]", "ESPI"), ("typeRaports[]", "RB"), ("searchText", ""), ("date", f"{dzien:%d-%m-%Y}")]
    for i in range(4):
        try: time.sleep(1); t = urllib.request.urlopen(urllib.request.Request("https://www.gpw.pl/ajaxindex.php", data=urllib.parse.urlencode(p).encode(), headers=NAG), timeout=120).read().decode("utf-8", "replace"); break
        except Exception:
            if i == 3: raise
            time.sleep(10)
    W = []
    for x in re.findall(r"<li.*?</li>", t, re.S):
        g, n, o, s = re.search(r"\d\d-\d\d-\d{4} (\d\d:\d\d:\d\d)", x), re.search(r"geru_id=(\d+)", x), re.search(r"<p>(.*?)</p>", x, re.S), re.search(r"([^<>]*?)\s*\(([A-Z0-9]{12})\)", x)
        tyt = re.sub(r"\s+", " ", html.unescape(o[1])).strip() if o else ""
        if g and n and s and P.WZOR.search(tyt) and not re.search("zależn|otrzyman", tyt, re.I): W.append(dict(czas=f"{dzien} {g[1]}", id=n[1], isin=s[2], spolka=html.unescape(s[1]).strip(), tytul=tyt))
    return W


def kursy(kod):
    q = json.dumps([{"isin": kod, "mode": "RANGE", "from": f"{datetime.date.today() - datetime.timedelta(days=420)}", "to": f"{datetime.date.today()}"}]); d = json.loads(pobierz("https://www.gpw.pl/chart-json.php?" + urllib.parse.urlencode({"req": q})))[0].get("data") or []
    return {f"{(datetime.datetime.fromtimestamp(z['t'], datetime.timezone.utc) + datetime.timedelta(hours=3)).date()}": (float(z["c"]), float(z.get("v") or 0)) for z in d}


def dni_dywidendy():
    """Kalendarz ze Strefy Inwestorow: ISIN -> daty ustalenia prawa."""
    W = {}; rok = datetime.date.today().year
    for r in (rok, rok + 1):
        try: t = pobierz(f"https://strefainwestorow.pl/dane/dywidendy/{r}")
        except Exception: continue
        for r_ in re.findall(r"<tr.*?</tr>", t, re.S):
            w = next(wiersze(r_), []); kod = re.search(r"/notowania/spolki/([A-Z0-9]{12})/", r_)
            if kod and len(w) >= 6 and re.fullmatch(r"\d\d\.\d\d\.\d{4}", w[3][:10]): W.setdefault(kod[1], set()).add("-".join(w[3][:10].split(".")[::-1]))
    return W


def dopisz(S, r, zl):
    """Jeden sygnal na cykl: nowy dopiero po dniu dywidendy poprzedniego albo po 240 dniach."""
    for s in S:
        if s["isin"] == r["isin"]:
            koniec = s.get("dzien_dywidendy") or f"{datetime.date.fromisoformat(s['czas'][:10]) + datetime.timedelta(days=240)}"
            if r["czas"][:10] <= koniec: return False
    S.append(dict(r, zl=zl)); return True


def rozlicz(s, k, wig, prawo, dzis):
    """Uzupelnia sygnal o to, co juz wiadomo. Raz zapisane kupno i sprzedaz nie zmieniaja sie."""
    dni = sorted(d for d in wig if d < dzis or d == dzis and datetime.datetime.now().hour >= 18); dz = s["czas"][:10]; przed = [d for d in dni if d <= dz and d in k]
    if "stopa" not in s and przed:
        s["kurs"] = k[przed[-1]][0]; s["stopa"] = round(100 * s["zl"] / s["kurs"], 2); s["obrot"] = round(float(np.median([k[d][0] * k[d][1] for d in przed[-60:]]))); s["w_tescie"] = bool(dz >= START and s["stopa"] >= PROG and s["stopa"] < 30 and s["obrot"] >= OBROT)
    if not s.get("dzien_dywidendy"):
        x = [d for d in sorted(prawo.get(s["isin"], ())) if dz < d <= f"{datetime.date.fromisoformat(dz) + datetime.timedelta(days=240)}"]
        if x: s["dzien_dywidendy"] = x[0]
    po = [d for d in dni if d > dz]
    if "kupno" not in s and po and po[0] in k: s["kupno"] = [po[0], k[po[0]][0], wig[po[0]][0]]
    if "kupno" in s and "sprzedaz" not in s:
        i = dni.index(s["kupno"][0]) if s["kupno"][0] in dni else None
        if i is not None:
            j = None
            if s.get("dzien_dywidendy") and dni[-1] >= s["dzien_dywidendy"]: j = int(np.searchsorted(dni, s["dzien_dywidendy"])) - 2           # rozliczenie T+2: ostatnia sesja z prawem
            j = i + MAKS if j is None and len(dni) > i + MAKS else j
            if j is not None and j <= i: s["sprzedaz"] = [s["kupno"][0], s["kupno"][1], s["kupno"][2]]; s["za_pozno"] = True; s["w_tescie"] = False
            elif j is not None: d = max(x for x in dni[:min(j, i + MAKS) + 1] if x in k); s["sprzedaz"] = [d, k[d][0], wig[d][0]]
        teraz = s.get("sprzedaz") or next(([d, k[d][0], wig[d][0]] for d in reversed(dni) if d in k), None)
        if teraz: s["zysk"] = round(100 * (teraz[1] / s["kupno"][1] - 1), 2); s["ponad_wig"] = round(s["zysk"] - 100 * (teraz[2] / s["kupno"][2] - 1), 2); s["stan_na"] = teraz[0]
    return s


def zapisz(d): DZ.parent.mkdir(exist_ok=True); t = DZ.with_suffix(".tmp"); t.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8"); os.replace(t, DZ)


def obieg():
    d = json.loads(DZ.read_text(encoding="utf-8")) if DZ.exists() else dict(do=PODGLAD, widziane=[], sygnaly=[], bez_kwoty=[]); dzis = datetime.date.today(); prawo = dni_dywidendy(); x = datetime.date.fromisoformat(d["do"])
    while x <= dzis:                                          # ostatni dzien zawsze jeszcze raz, bo mogl byc niepelny
        for r in sorted(komunikaty(x), key=lambda r: r["czas"]) if x.weekday() < 5 or x >= dzis - datetime.timedelta(days=2) else []:
            if r["id"] in d["widziane"]: continue
            t = P.tresc(r["id"]); zl = kwota(t); d["widziane"].append(r["id"])
            if zl == zl: dopisz(d["sygnaly"], r, zl) and print("nowy sygnal", r["czas"], r["spolka"], zl, flush=True)
            else: d["bez_kwoty"] = (d["bez_kwoty"] + [r])[-40:]
        d["do"] = f"{x}"; zapisz(d); x += datetime.timedelta(days=1)
    wig = kursy(WIG)
    for s in d["sygnaly"]:
        if "sprzedaz" in s: continue
        try: rozlicz(s, kursy(s["isin"]), wig, prawo, f"{dzis}")
        except Exception as e: print(s["spolka"], type(e).__name__, e, flush=True)
    d["kiedy"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M"); zapisz(d); return strona(d)


def strona(d):
    e = html.escape; f = lambda v, k=1, z=False: "–" if v is None else (f"{v:+.{k}f}" if z else f"{v:.{k}f}").replace(".", ",").replace("-", "−"); S = sorted(d["sygnaly"], key=lambda s: s["czas"], reverse=True); T = [s for s in S if s.get("w_tescie")]; Z = [s for s in T if "sprzedaz" in s]
    def stan(s):
        if s.get("za_pozno"): return "ogłoszone za późno"
        if "sprzedaz" in s: return f"zakończone {s['sprzedaz'][0]}"
        return f"na papierze od {s['kupno'][0]}" if "kupno" in s else "czeka na następną sesję"
    def wiersz(s): return f"<tr><td>{s['czas'][:10]}<td><a href='https://www.gpw.pl/komunikat?geru_id={s['id']}'>{e(s['spolka'].title())}</a><td>{f(s['zl'], 2)} zł<td>{f(s.get('stopa'))}%<td>{s.get('dzien_dywidendy') or 'jeszcze nieznany'}<td>{'<b>TEST</b>' if s.get('w_tescie') else 'podgląd' if s['czas'][:10] < START else 'poza testem'}<td>{stan(s)}<td>{f(s.get('zysk'), 1, True)}%<td>{f(s.get('ponad_wig'), 1, True)}%</tr>"
    wyn = f"Zakończone transakcje: <b>{len(Z)} z {CEL}</b>. " + (f"Średnio {f(float(np.mean([s['ponad_wig'] for s in Z])) - KOSZT, 1, True)}% ponad WIG po kosztach, na plusie {sum(s['ponad_wig'] > KOSZT for s in Z)} z {len(Z)}." if Z else "Na wynik trzeba poczekać.")
    p = K / "raporty" / "radar_dywidend.html"; p.parent.mkdir(exist_ok=True); p.write_text(f"""<!DOCTYPE html><html lang=pl><head><meta charset=utf-8><meta http-equiv=refresh content=900><meta name=viewport content="width=device-width"><title>Radar dywidend GPW</title><style>body{{font:16px/1.5 system-ui;max-width:1200px;margin:24px auto;padding:0 16px;color:#222;background:#fff}}div{{overflow-x:auto}}table{{border-collapse:collapse;font-size:15px}}td,th{{padding:8px 18px 8px 0;border-bottom:1px solid #ddd;text-align:left;white-space:nowrap}}</style></head><body>
<h1>Radar dywidend GPW</h1><p>Stan z {d['kiedy']}. Test na papierze, bez pieniędzy.</p><p>{wyn}</p>
<p>Do testu trafia pierwsze ogłoszenie kwoty co najmniej {PROG:.0f}% kursu, od {START}. Kupno na zamknięciu następnej sesji, sprzedaż na ostatniej sesji z prawem do dywidendy. Koszt {f(KOSZT)}%.</p>
<div><table><tr><th>Ogłoszenie<th>Spółka<th>Na akcję<th>Stopa<th>Dzień dywidendy<th>Rola<th>Stan<th>Zmiana kursu<th>Ponad WIG</tr>{''.join(map(wiersz, S))}</table></div>
<p>Kwota jest odczytywana automatycznie i w ok. 12% przypadków różni się od późniejszej wypłaty, więc sprawdź ją w komunikacie. To nie porada inwestycyjna.</p></body></html>""", encoding="utf-8"); return p


if __name__ == "__main__":
    pierwszy = True
    while True:
        try:
            p = obieg(); print(f"{datetime.datetime.now():%H:%M} radar sprawdzony", p, flush=True)
            if pierwszy and "--otworz" in sys.argv: import webbrowser; webbrowser.open(p.as_uri())
            pierwszy = False
        except Exception as ex:
            if "--petla" not in sys.argv: raise
            print(f"{datetime.datetime.now():%H:%M} blad {type(ex).__name__}: {ex}", flush=True)
        if "--petla" not in sys.argv: break
        for _ in range(3 * 60):
            if (K / "nauka" / "stop.txt").exists(): raise SystemExit
            time.sleep(60)
