# Check S&P 100 history via WRDS login

Type: task (HITL: needs Kevin's WRDS username, password and Duo)
Status: resolved
Assignee: Kevin (ran the login 2026-12-07)
Blocked by: none

## Question

Does WRDS's Postgres database (not the REST API, which only shows today's members) hold a point-in-time S&P 100 history in `comp.idxcst_his` (`gvkeyx = '000664'`) back to 2005? The answer picks which universe rule [Universe and data recipe](05-universe-and-data-recipe.md) uses: the official S&P 100, or the top-100-by-cap fallback.

Checklist (run in your own terminal, since it prompts for a password and Duo):

1. `pip install wrds` (if it fails on Python 3.14, use a 3.12 install).
2. From the repo root: `python .scratch/pairs-backtest-spec/tasks/check_sp100_history.py`
3. Enter your WRDS username and password, approve the Duo push, and accept saving a `.pgpass`.
4. Paste the printed counts and the `VERDICT` line into this ticket's Answer. The full history is saved to `data/raw/sp100_idxcst_his.csv` (git-ignored).

Resolved when the verdict is recorded: ~100 members on all six test dates → official S&P 100. Anything else → fallback, listed as a documented shortcut.

## Answer

Resolved 2026-12-07. Kevin logged in (the saved `pgpass.conf` means no further Duo prompts). The script crashed on Python 3.14 inside pandas' `date_cols` parsing (a segfault, no output, so no CSV was saved). It was fixed to pull dates as ISO text and rerun:

```
rows: 101, rows with an end date: 0, earliest start: 1989-09-11
members on 2005-01-03: 38
members on 2008-09-12: 54
members on 2012-06-29: 66
members on 2016-06-30: 75
members on 2020-06-30: 81
members on 2025-12-31: 93
VERDICT: history incomplete -> use the top-100-by-cap fallback
```

The Postgres `comp.idxcst_his` holds the same thing as the REST API: today's members only (no end dates, past members such as Lehman absent). **Universe = the 100 largest eligible S&P 500 companies** (CRSP `dsp500list_v2`), per [Universe and data recipe](05-universe-and-data-recipe.md). "Top-100-by-cap ≠ official S&P 100" is now a confirmed documented shortcut. Output: `data/raw/sp100_idxcst_his.csv` (git-ignored).
