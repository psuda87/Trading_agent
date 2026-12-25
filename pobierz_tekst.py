"""Zamienia (internet) zapisy konferencji wynikowych na liczby. Wynik: tekst.csv
Liczy slowa, bez modelu jezykowego: taki model moglby pamietac, co stalo sie z kursem."""
import collections, math, re
from pathlib import Path
import duckdb
import pandas as pd

K = Path(__file__).parent
URL = "https://huggingface.co/datasets/defeatbeta/yahoo-finance-data/resolve/main/data/US/stock_earning_call_transcripts.parquet"
rdz = lambda s: re.compile(r"\b(?:" + s + r")\w*", re.I)
DOBRE = rdz("strong|growth|grow|record|improv|exceed|outperform|accelerat|gain|robust|momentum|success|favorabl|expand|upside|benefit|efficien|pleased|excellent|solid")
ZLE = rdz("weak|declin|decreas|loss|challeng|headwind|soft|pressur|difficult|slow|lower|advers|delay|impair|restructur|disappoint|shortfall|unfavorabl|deteriorat|litigat|disrupt")
NIEPEWNE = rdz("uncertain|may|might|could|depend|approximat|volatil|unclear|unpredict|risk|cautio|assum|possib|perhaps|hard to (?:say|predict)")
W_GORE, W_DOL = re.compile(r"\b(?:rais|increas)\w*\s+(?:\w+\s+){0,4}(?:guidance|outlook|forecast)", re.I), re.compile(r"\b(?:lower|reduc|cut|withdr\w+)\w*\s+(?:\w+\s+){0,4}(?:guidance|outlook|forecast)", re.I)
STOP = set("the and of to in a we our that is for on as with this are be was it at have from by you i will an or so but not has were which us they their there been if what can do very more just think thank would about your year quarter".split())


def licz(ak):
    A = [" ".join((x["content"] or "").split()) for x in ak]; t = " ".join(A); sl = re.findall(r"[a-z]+", t.lower())
    if len(sl) < 1500: return None
    kon = next((i for i, x in enumerate(A) if i > 1 and re.search(r"first question|question-and-answer|q&a session", x, re.I)), len(A))
    def ton(x): d, z = len(DOBRE.findall(x)), len(ZLE.findall(x)); return (d - z) / (d + z + 5)
    czesc = " ".join(A[:kon]), " ".join(A[kon:])
    return dict(ton=ton(t), ton_pytan=ton(czesc[1]) - ton(czesc[0]) if len(czesc[1]) > 3000 and len(czesc[0]) > 3000 else math.nan, niepewnosc=len(NIEPEWNE.findall(t)) / len(sl), dlugosc=math.log(len(sl)),
                zapowiedzi=(len(W_GORE.findall(t)) - len(W_DOL.findall(t))) / len(sl) * 1000, liczby=len(re.findall(r"\d[\d,.]*", t)) / len(sl)), collections.Counter(w for w in sl if len(w) > 2 and w not in STOP)


def podob(a, b):
    return sum(v * b.get(k, 0) for k, v in a.items()) / math.sqrt(sum(v * v for v in a.values()) * sum(v * v for v in b.values()))


if __name__ == "__main__":
    c = duckdb.connect(); c.execute("install httpfs; load httpfs; set memory_limit='3GB'; set threads=2"); W = []
    s = sorted(x.stem for x in (K / "dane_usa").glob("*.csv"))
    for i in range(0, len(s), 40):
        D = {}
        for sym, d, t in c.execute(f"select symbol, cast(report_date as varchar), transcripts from '{URL}' where symbol in {tuple(s[i:i + 40])} and report_date >= '2008-06-01'").fetchall(): D.setdefault(sym, {})[d[:10]] = t
        for sym, q in D.items():
            h = []
            for d in sorted(q):
                w = licz(q[d]) if q[d] else None
                if not w: continue
                f, sl = w; p = h[-1] if h else None
                rok = min((x for x in h if 300 <= (pd.Timestamp(d) - pd.Timestamp(x[0])).days <= 430), key=lambda x: abs((pd.Timestamp(d) - pd.Timestamp(x[0])).days - 364), default=None)
                f.update(ton_zmiana=f["ton"] - p[1]["ton"] if p else math.nan, niepewnosc_zmiana=f["niepewnosc"] - p[1]["niepewnosc"] if p else math.nan, dlugosc_zmiana=f["dlugosc"] - rok[1]["dlugosc"] if rok else math.nan,
                         podobienstwo=podob(sl, rok[2]) if rok else math.nan)
                h.append((d, dict(f), sl)); W.append(dict(symbol=sym, publikacja=d, **f))
        print(i + 40, len(W), flush=True)
    pd.DataFrame(W).drop(columns=["dlugosc"]).round(5).to_csv(K / "tekst.csv", index=False); print("Gotowe:", len(W))
