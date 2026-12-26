"""Kupno PO ogloszeniu dywidendy na GPW, bez wiedzy z przyszlosci.  Uzycie: python dywidendy_espi.py   (offline, po pobierz_gpw.py i pobierz_espi.py)
Wynik: raporty/dywidendy_espi.html
Reguly ustalone przed obejrzeniem wynikow:
- sygnal: pierwszy komunikat ESPI w cyklu (240 dni), ktory podaje kwote na akcje; stopa = kwota z komunikatu / kurs z dnia komunikatu,
- kupno na zamknieciu NASTEPNEJ sesji po komunikacie, wiec skok w dniu ogloszenia przepada,
- sprzedaz na ostatniej sesji przed odcieciem; gdy dywidendy nie bylo, sprzedaz po 120 sesjach (te przypadki tez sie licza),
- druga proba: kupno 10 sesji przed odcieciem, tylko gdy kwota byla juz ogloszona; wynik wzgledem sredniej innych plynnych spolek z tych samych dni."""
import json, re, sys
from pathlib import Path
import numpy as np
import pandas as pd
import dywidendy_gpw as G
from dywidendy import SEJF_OD, srednia

K = Path(__file__).parent; KOSZT, MAKS = G.KOSZT, 120
LICZBA = r"(\d{1,3}(?:[ .]\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)"; WAL = r"(zł\w*|PLN|gr\b|grosz\w*)"
PRZED = re.compile(LICZBA + r"\s*" + WAL + r"\s*(?:\([^)]{0,80}\)|_[^_]{0,80}_)?[\s,]*(?:brutto|netto)?\s*(?:przypadając\w*\s*)?(?:na|za)\s+(?:(?:jedną|1|każdą|każdą jedną|jedna)\s*(?:\([^)]{0,20}\)|_[^_]{0,20}_)?\s*)?akcj", re.I)
PO = re.compile(r"(?:na|za)\s+(?:(?:jedną|1|każdą)\s*)?akcj\w*[^.;0-9]{0,60}?" + LICZBA + r"\s*(?:\([^)]{0,60}\)\s*)?" + WAL, re.I)


def kwota(t):
    """Kwota dywidendy na akcje podana w tresci komunikatu (w zl) albo NaN. Pierwsza pasujaca do zwrotu "X zl na akcje" lub "na akcje ... X zl"."""
    W = [(m.start(), m[1], m[2]) for w in (PRZED, PO) for m in w.finditer(t) if not re.search(r"nominaln|emisyjn|średni|kurs", t[max(0, m.start() - 60):m.end()], re.I)]
    for _, x, w in sorted(W):
        v = float(re.sub(r"[ ](?=\d{3})", "", x).replace(",", ".")) if x.count(".") < 2 else np.nan; v = v / 100 if w.lower().startswith("gr") else v
        if 0 < v < 2000: return v
    return np.nan


def komunikaty():
    R = pd.DataFrame([json.loads(l) for l in open(K / "dane_gpw" / "espi_tresci.jsonl", encoding="utf-8")]).drop_duplicates("id"); R = R[~R["tytul"].str.contains("zależn|zalezn|otrzymani", case=False)]
    R["zl"] = R["tresc"].map(kwota); return R[R["czas"] < f"{SEJF_OD}"].sort_values(["isin", "czas"])


def zdarzenia(c, D, R):
    """Jeden sygnal na cykl. Laczy go z najblizszym odcieciem w ciagu 240 dni (o ile bylo)."""
    d = c.index.to_numpy(); W = []
    for s, x in R[R["zl"].notna()].groupby("isin"):
        if s not in c: continue
        E = D[D["symbol"] == s]; ost = "0000"
        for r in x.itertuples(index=False):
            dz = r.czas[:10]
            if dz < ost: continue
            n = E[(E["date"] > dz) & (E["date"] <= f"{pd.Timestamp(dz) + pd.Timedelta(days=240):%Y-%m-%d}")]; ex = n["date"].iloc[0] if len(n) else None
            ost = max(f"{pd.Timestamp(dz) + pd.Timedelta(days=240):%Y-%m-%d}" if ex is None else ex, dz); ost = f"{pd.Timestamp(ost) + pd.Timedelta(days=1):%Y-%m-%d}"
            W.append((s, n["spolka"].iloc[0] if len(n) else r.isin, dz, r.czas, r.zl, ex, n["kwota"].iloc[0] if len(n) else np.nan, r.tytul))
    return pd.DataFrame(W, columns=["symbol", "nazwa", "dzien", "czas", "zl", "ex", "zl_potem", "tytul"])


def licz(c, a, ob, E, n=None):
    """n=None: kupno nazajutrz po ogloszeniu. n=10: kupno 10 sesji przed odcieciem, jesli ogloszenie bylo wczesniej."""
    d = c.index.to_numpy(); L = np.log(a.ffill()).to_numpy(); C = c.ffill().to_numpy(); jest = c.notna().to_numpy() & (ob.to_numpy() >= G.OBROT); nr = {s: i for i, s in enumerate(c.columns)}; jest[:, nr[G.WIG]] = False; W = []
    for r in E.itertuples(index=False):
        q = nr[r.symbol]; o = int(np.searchsorted(d, r.dzien, side="right")); e = int(np.searchsorted(d, r.ex)) if pd.notna(r.ex) else None       # o: pierwsza sesja po dniu komunikatu
        if n is None: k = o; w = min(e - 1, k + MAKS) if e else k + MAKS
        else:
            if not e: continue
            k = e - 1 - n; w = e - 1
            if k < o: continue
        if k < 61 or w <= k or w >= len(d) or not jest[k, q] or not np.isfinite(C[o - 1, q]): continue
        def nad(p, y): m = jest[p]; return 100 * (np.expm1(L[y, q] - L[p, q]) - np.expm1(L[y][m] - L[p][m]).mean())
        W.append((r.symbol, r.nazwa, d[k], 100 * r.zl / C[o - 1, q], nad(k, w), 100 * np.expm1(L[w, q] - L[k, q]), w - k, e is not None, nad(o - 2, o), nad(k - 60, k - 60 + min(w - k, 55))))
    return pd.DataFrame(W, columns=["symbol", "nazwa", "data", "stopa", "wynik", "surowy", "sesji", "byla", "skok", "kontrola"])


if __name__ == "__main__":
    c, a, D, ob = G.wczytaj(); R = komunikaty(); E = zdarzenia(c, D, R); z = E["zl_potem"].notna(); T = []
    print("komunikatow", len(R), "z kwota", int(R["zl"].notna().sum()), "| sygnalow", len(E), "z pozniejsza dywidenda", int(z.sum()), "| kwota zgodna z wyplacona (5%)", round(100 * float((np.abs(E.loc[z, "zl"] / E.loc[z, "zl_potem"] - 1) < .05).mean())), "%")
    for n, opis in ((None, "Dzień po ogłoszeniu"), (10, "10 sesji przed odcięciem, po ogłoszeniu")):
        Q = licz(c, a, ob, E, n); Q = Q[Q["stopa"].between(.3, 30)]
        for okres, m in (("2005–2015", Q["data"] < "2016"), ("2016–2024", Q["data"] >= "2016")):
            for nz, q in (("wszystkie", Q["stopa"] > 0), ("do 3%", Q["stopa"] < 3), ("3–6%", Q["stopa"].between(3, 6)), ("powyżej 6%", Q["stopa"] > 6)):
                e = Q[m & q]
                if len(e) < 15: continue
                T.append((opis, okres, nz, len(e), srednia(e["wynik"], e["data"]), float(e["wynik"].median()), 100 * float((e["wynik"] > KOSZT).mean()), float(e["surowy"].mean()), 100 * float((e["surowy"] > KOSZT).mean()), float(e["sesji"].mean()), 100 * float((~e["byla"]).mean()), float(e["skok"].mean()), float(e["kontrola"].mean())))
                x = T[-1]; print(x[:4], np.round(x[4], 2), "mediana", round(x[5], 2), "udane", round(x[6]), "| sam kurs", round(x[7], 2), round(x[8]), "% | sesji", round(x[9]), "bez dywidendy", round(x[10]), "% | skok w dniu", round(x[11], 2), "| kontrola", round(x[12], 2))
    pl = lambda v, k=1: f"{v:+.{k}f}%".replace(".", ",").replace("-", "−"); w = "".join(f"<tr><td>{o}<td>{l}<td>{z}<td>{m}<td>{pl(s[0])} <small>({pl(s[1])} do {pl(s[2])})</small><td>{pl(s[0] - KOSZT)}<td>{pl(md)}<td>{u:.0f}%<td>{pl(sr)}<td>{se:.0f}<td>{b:.0f}%<td>{pl(sk)}</tr>" for o, l, z, m, s, md, u, sr, us, se, b, sk, kt in T)
    (K / "raporty").mkdir(exist_ok=True); p = K / "raporty" / "dywidendy_espi.html"
    p.write_text(f"""<!DOCTYPE html><html lang=pl><head><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Kupno po ogłoszeniu dywidendy</title><style>body{{font:16px/1.5 system-ui;max-width:1300px;margin:24px auto;padding:0 16px;color:#222;background:#fff}}div{{overflow-x:auto}}table{{border-collapse:collapse;font-size:15px}}td,th{{padding:8px 16px 8px 0;border-bottom:1px solid #ddd;text-align:left;white-space:nowrap}}small{{color:#666}}</style></head><body>
<h1>Kupno po ogłoszeniu dywidendy na GPW</h1><p>Test bez wiedzy z przyszłości: kwota pochodzi z komunikatu ESPI, a kupno jest dopiero na zamknięciu następnej sesji. Sprzedaż przed odcięciem, więc bez dywidendy. Gdy dywidendy w końcu nie było, sprzedaż po {MAKS} sesjach. Wynik względem średniej innych płynnych spółek; w nawiasie przedział 95%.</p>
<div><table><tr><th>Kupno<th>Lata<th>Dywidenda<th>Ile<th>Zysk względem rynku<th>Po kosztach {str(KOSZT).replace('.', ',')}%<th>Mediana<th>Udane po kosztach<th>Sam kurs<th>Średnio sesji<th>Bez wypłaty<th>Skok przy ogłoszeniu</tr>{w}</table></div>
<p>„Skok przy ogłoszeniu” to ruch, którego kupujący już nie dostaje. Komunikaty bez słowa „dywidenda” lub „podział zysku” w tytule są pominięte. W archiwum GPW nie ma 106 z 394 spółek, głównie wycofanych z giełdy, więc wynik może być zawyżony. Ostatnie dwa lata są odłożone na test końcowy. Bez podatków. To nie porada inwestycyjna.</p></body></html>""", encoding="utf-8"); print("Raport:", p)
    if "--otworz" in sys.argv:
        import webbrowser; webbrowser.open(p.as_uri())
