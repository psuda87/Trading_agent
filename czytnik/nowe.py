"""Pobiera (internet) nowe zapisy konferencji i swieze kursy.  Uzycie: python nowe.py [dni_wstecz]"""
import datetime, os, re, sys
from pathlib import Path
import duckdb
import pandas as pd

K = Path(__file__).parent
B = "https://huggingface.co/datasets/defeatbeta/yahoo-finance-data/resolve/main/data/US/"
LIMIT = 16000                                   # znakow na spolke, zeby czytanie bylo wykonalne
WAZNE = re.compile(r"guidance|outlook|expect|forecast|raise|lower|reaffirm|demand|margin|pricing|inventor|backlog|tariff|"
                   r"headwind|tailwind|risk|uncertain|soft|weak|strong|accelerat|slow|record|decline|restructur|capex|next quarter|full year", re.I)


def wyciag(akapity):
    """Najbardziej tresciwe akapity w oryginalnej kolejnosci; polowa miejsca na pytania i odpowiedzi."""
    a = [(i, x["speaker"] or "?", " ".join((x["content"] or "").split())) for i, x in enumerate(akapity)]
    a = [x for x in a if len(x[2]) > 120 and "forward-looking statements" not in x[2]]
    kon = next((i for i, _, t in a if re.search(r"first question|question-and-answer|open the (line|call)|Q&A", t, re.I) and i > 3), 10**9)
    wyb = []
    for czesc in ([x for x in a if x[0] <= kon], [x for x in a if x[0] > kon]):
        ile = 0
        for x in sorted(czesc, key=lambda x: -len(WAZNE.findall(x[2])) / (len(x[2]) + 400)):
            t = x[2][:1500]
            if ile + len(t) > LIMIT // 2:
                continue
            ile += len(t); wyb.append((x[0], x[1], t, x[0] > kon))
    return "\n\n".join(f"[{'PYTANIA' if q else 'ZARZAD'}] {m}: {t}" for _, m, t, q in sorted(wyb))


if __name__ == "__main__":
    dni = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    sym = tuple((K / "spolki.txt").read_text().split())
    od = str(datetime.date.today() - datetime.timedelta(days=dni))
    c = duckdb.connect(); c.execute("install httpfs; load httpfs")
    stare = str(datetime.date.today() - datetime.timedelta(days=400))
    ceny = c.execute(f"select symbol, report_date as date, cast(close as double) as close from '{B}stock_prices.parquet' where symbol in {sym} and report_date >= '{stare}'").df()
    dyw = c.execute(f"select symbol, report_date as date, sum(cast(amount as double)) as dyw from '{B}stock_dividend_events.parquet' where symbol in {sym} and report_date >= '{stare}' group by all").df()
    ceny.merge(dyw, how="left", on=["symbol", "date"]).fillna({"dyw": 0}).sort_values(["symbol", "date"]).to_csv(K / "kursy.csv", index=False)
    print("Kursy do:", ceny["date"].max())
    p = K / os.environ.get("DZIENNIK", "dziennik.csv")
    byly = set(pd.read_csv(p)["id"]) if p.exists() else set()
    (K / "teksty").mkdir(exist_ok=True)
    for x in (K / "teksty").glob("*.txt"): x.unlink()
    w = c.execute(f"select symbol, report_date, transcripts from '{B}stock_earning_call_transcripts.parquet' where symbol in {sym} and report_date >= '{od}' order by report_date").fetchall()
    n = 0
    for s, d, t in w:
        if f"{s}_{d}" not in byly and t:
            (K / "teksty" / f"{s}_{d}.txt").write_text(wyciag(t), encoding="utf-8"); n += 1; print("NOWY", f"teksty/{s}_{d}.txt")
    print("Nowe konferencje:", n)
