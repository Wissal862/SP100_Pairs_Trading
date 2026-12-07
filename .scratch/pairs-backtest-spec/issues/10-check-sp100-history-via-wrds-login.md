# Check S&P 100 history via WRDS login

Type: task (HITL: needs Kevin's WRDS username, password and Duo)
Status: open
Blocked by: none

## Question

Does WRDS's Postgres database (not the REST API, which only shows today's members) hold a point-in-time S&P 100 history in `comp.idxcst_his` (`gvkeyx = '000664'`) back to 2005? The answer picks which universe rule [Universe and data recipe](05-universe-and-data-recipe.md) uses: the official S&P 100, or the top-100-by-cap fallback.

Checklist (run in your own terminal, since it prompts for a password and Duo):

1. `pip install wrds` (if it fails on Python 3.14, use a 3.12 install).
2. From the repo root: `python .scratch/pairs-backtest-spec/tasks/check_sp100_history.py`
3. Enter your WRDS username and password, approve the Duo push, and accept saving a `.pgpass`.
4. Paste the printed counts and the `VERDICT` line into this ticket's Answer. The full history is saved to `data/raw/sp100_idxcst_his.csv` (git-ignored).

Resolved when the verdict is recorded: ~100 members on all six test dates → official S&P 100. Anything else → fallback, listed as a documented shortcut.
