"""Does WRDS (Postgres login) hold a point-in-time S&P 100 history?

Run from the repo root:  python .scratch/pairs-backtest-spec/tasks/check_sp100_history.py
Prompts for your WRDS username and password, then sends a Duo push: approve it.
Prints a verdict and saves the full history to data/raw/sp100_idxcst_his.csv (git-ignored).
"""
from pathlib import Path

import wrds

db = wrds.Connection()  # prompts for username/password; offers to save a .pgpass, say yes

hist = db.raw_sql(
    # dates as ISO text: pandas date_cols segfaults on Python 3.14, and ISO strings compare correctly
    """select gvkey, iid, "from"::text as start, thru::text as thru
       from comp.idxcst_his where gvkeyx = '000664'""",  # 000664 = S&P 100
)
print(f"rows: {len(hist)}, rows with an end date: {hist['thru'].notna().sum()}, "
      f"earliest start: {hist['start'].min()}")

counts = {}
for d in ["2005-01-03", "2008-09-12", "2012-06-29", "2016-06-30", "2020-06-30", "2025-12-31"]:
    on = (hist["start"] <= d) & (hist["thru"].isna() | (hist["thru"] >= d))
    counts[d] = int(on.sum())
    print(f"members on {d}: {counts[d]}")

ok = all(95 <= n <= 105 for n in counts.values())
print("VERDICT:", "point-in-time history is there -> use the official S&P 100" if ok
      else "history incomplete -> use the top-100-by-cap fallback")

out = Path("data/raw/sp100_idxcst_his.csv")
out.parent.mkdir(parents=True, exist_ok=True)
hist.to_csv(out, index=False)
print("saved", out)
db.close()
