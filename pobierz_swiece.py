"""Pobiera (internet) swiece dzienne spolek z dane_usa. Wynik: swiece.parquet (ceny jako ulamek zamkniecia) i dywidendy.csv."""
from pathlib import Path
import duckdb
K = Path(__file__).parent
p = K / "rynek" / "stock_prices.parquet"
src = str(p) if p.exists() else "https://huggingface.co/datasets/defeatbeta/yahoo-finance-data/resolve/main/data/US/stock_prices.parquet"
s = tuple(x.stem for x in (K / "dane_usa").glob("*.csv"))
c = duckdb.connect()
if not p.exists(): c.execute("install httpfs; load httpfs")
c.execute(f"""copy (select symbol, cast(report_date as date) as date, cast(round(cast(open as double)/cast(close as double),4) as float) o,
  cast(round(greatest(cast(high as double),cast(open as double),cast(close as double))/cast(close as double),4) as float) h,
  cast(round(least(cast(low as double),cast(open as double),cast(close as double))/cast(close as double),4) as float) l
  from '{src}' where symbol in {s} and report_date >= '2008-01-01' and cast(close as double) > 0 order by symbol, date) to '{(K / 'swiece.parquet').as_posix()}' (format parquet, compression zstd)""")
q = K / "rynek" / "stock_dividend_events.parquet"
zr = str(q) if q.exists() else "https://huggingface.co/datasets/defeatbeta/yahoo-finance-data/resolve/main/data/US/stock_dividend_events.parquet"
if not q.exists(): c.execute("install httpfs; load httpfs")
c.execute(f"""select symbol, cast(report_date as varchar)[:10] as date, sum(cast(amount as double)) as kwota from '{zr}'
  where symbol in {s} and report_date >= '2007-01-01' group by all order by 1, 2""").df().to_csv(K / "dywidendy.csv", index=False)
print("Swiece:", c.execute(f"select count(*), count(distinct symbol), max(date), min(l), max(h) from '{(K / 'swiece.parquet').as_posix()}'").fetchone())
