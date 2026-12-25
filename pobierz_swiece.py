"""Pobiera (internet) swiece dzienne spolek z dane_usa. Wynik: swiece.parquet z cenami jako ulamek zamkniecia."""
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
print("Swiece:", c.execute(f"select count(*), count(distinct symbol), max(date), min(l), max(h) from '{(K / 'swiece.parquet').as_posix()}'").fetchone())
