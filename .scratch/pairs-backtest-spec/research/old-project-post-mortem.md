# Old project post-mortem

Source: `Old Project/stat arb proj.ipynb` (cells numbered from 0, as stored) and `Old Project/Block 9 analyses.png`.
Each choice is judged on its reasoning, not on its backtest numbers, and against the design already settled in `map.md`.

## What the notebook did

1. **Cell 0.** Scrapes today's S&P 100 from Wikipedia (101 tickers, drops GOOG) and downloads yfinance `Close` with `auto_adjust=True` plus `^VIX`, for 2005-01-01 to 2025-11-18.
2. **Cell 1.** Maps sectors from today's Wikipedia S&P 500 GICS table. Runs a one-off Engle-Granger screen (p < 0.05) on 2005–09. Prints 24 same-sector pairs from 87 surviving stocks.
3. **Cell 2.** Single-pair backtrader test on PEP/KO, with β fit in `__init__` on the full price history.
4. **Cells 3–4.** Builds the pair schedule. Every quarter (Jan/Apr/Jul/Oct) it takes the trailing 504 days, keeps same-sector pairs with EG p < 0.05, fits an OLS β on price levels, and keeps pairs with a half-life of 5–90 days. It ranks them by p-value and keeps the top 15.
5. **Cells 5–11.** Four backtrader strategy variants:
   - base (cell 5);
   - with a VIX filter that uses hysteresis at 35/25 (cell 7);
   - "High Velocity": entry 2.2, exit 0.75, 45-day time stop, max 5 per sector, VIX 35 (cell 9);
   - "Gold Standard / Restoration": entry 2, exit 0, stop 4, VIX 30, max 5 per sector (cell 11).
6. **Cell 12** (markdown only). Pasted output of a z-entry walk-forward grid ({2.0, 2.5, 3.0}, train on earlier years, test on the next year). The code that produced it is not in the notebook.
7. **Cells 13–15.** Tear sheet: raw returns, raw returns plus flat 3% interest on cash, and a 4x leverage variant (markdown and PNG only). Also SPY correlation and beta.

## Keep / drop / replace

| Old choice | Verdict | Reason |
|---|---|---|
| Today's S&P 100 from Wikipedia | Replace | Survivorship bias. Use Compustat point-in-time constituents (settled). |
| `dropna(axis='columns')` over the whole sample | Drop | Silently restricts trading to stocks listed for all 20 years. Use point-in-time membership instead. |
| Today's GICS from Wikipedia | Replace | Look-ahead (the 2018 and 2023 GICS reshuffles). Use Compustat historical GICS (ticket 06). |
| yfinance adjusted close | Replace | Back-adjusted with today's factors and has no delisting returns. Use CRSP `DlyRet` total-return index (settled). |
| Same-sector pairs only | Keep | Gives an economic reason for the pairs and cuts the search space. |
| Engle-Granger, p < 0.05 | Keep | A standard, simple screen. Fix the dependent-variable order (it was alphabetical by accident) and state the multiple-testing caveat. |
| Rank by p-value, cap at 15 pairs | Keep idea | Simple and deterministic. Take N from the literature (ticket 03), not from the number 15. |
| OLS hedge ratio fit on the formation window only | Keep | No look-ahead in cells 3–4. Fit it on the total-return index, re-estimated at each reselection. |
| Half-life filter, 5–90 days | Keep idea | Cheap test that the pair mean-reverts. Bounds must come from the literature and agree with the z window. |
| 2-year (504-day) formation window | Keep | Already settled (2005–06 is the first window). |
| Quarterly reselection | Keep | Settled. But the old code overwrote β on open trades (see bug 4). |
| 30-day rolling z mean and σ | Replace | The rolling mean chases the spread. Use formation μ/σ, frozen at entry (ticket 07). |
| Entry \|z\| ≥ 2.0 | Keep | Settled. Drop the 2.2 variant (a post-hoc tweak). |
| Exit z = 0 | Pending | Ticket 03 decides from the literature. |
| Exit z = 0.75 ("early exit") | Drop | Tuned after seeing results, and the sign is wrong (bug 3). |
| Stop at \|z\| = 4 | Keep | Settled, but measured on the σ frozen at entry. |
| 45-day time stop | Drop | Arbitrary, and contradicts the 90-day half-life bound it sits beside. |
| VIX filter (30, or 35/25 hysteresis) | Drop | Three thresholds were tried, none justified (out of scope per map). |
| Max 5 open pairs per sector | Drop | Adds a constant not taken from the literature. Measure concentration with ρ̄ instead. |
| Sizing `0.90/max(active, 9 or 10)` | Replace | The divisor changes with the pair count and was tweaked. Use a fixed capital slot per pair (ticket 07/08). |
| 50/50 dollar-neutral legs | Replace | Doesn't match the β-weighted spread the signal watches (bug 2). Size legs so the position *is* the spread. |
| backtrader | Drop | Positions are per ticker, so pairs that share a stock corrupt each other (bug 1). Use plain pandas with a per-pair book. |
| Commission of 0 or 5 bp, toggled between runs | Replace | Use one fixed cost assumption, always on, sourced (ticket 03/08). |
| Flat 3% interest on all cash | Replace | Wrong in the zero-rate years. Report excess return over the actual risk-free series. |
| Z-entry train/test grid | Drop | Parameter optimization, ruled out. It also picked "winners" with negative training P&L. |
| 4x leverage | Drop | Pure scaling of a near-zero Sharpe ratio, with no financing cost. Max drawdown −69.6%. Out of scope. |
| Sharpe = (CAGR − 3%) / vol | Replace | Use the standard annualized mean excess return / σ. |
| SPY beta and correlation | Keep | Useful as a diagnostic only. Near-zero beta comes with any dollar-neutral book and is not evidence of alpha. |
| Equity curve and max drawdown | Keep | Basic, required in the tear sheet. |

## Biases (exact code cause)

- **Survivorship (index).** Cell 0: `sp100_df = sp100_tables[2]` from `wikipedia.org/wiki/S%26P_100`, i.e. the November 2025 membership applied back to 2005. Firms that failed or were removed (e.g. Lehman, Merrill, Wachovia) never enter the sample. The pairs most likely to diverge for good are exactly the ones missing.
- **Survivorship (full listing).** Cells 4, 5, 7, 9, 11 and 13:
  ```python
  tradeable_universe = price_data.drop(columns=['^VIX']).dropna(axis='columns')
  ```
  This drops any stock with a single missing day in 2005–2025. Cell 1 shows 87 of 100 stocks surviving, so later listings (e.g. ABBV, META, TSLA, V) can never trade even after they join.
- **Look-ahead (sectors).** Cell 1: `ticker_to_sector = sp500_df.set_index('Symbol')['GICS Sector']` uses today's GICS. Example: V and MA moved from IT to Financials in 2023, and the 2018 change created Communication Services. Old sector pairings are therefore assigned with hindsight.
- **Look-ahead (β, test cell only).** Cell 2: `y = np.array(self.data0.close.array)` in `__init__` fits β on the full 2005–2025 history. The production schedule (cells 3–4) fits β on `price_data.iloc[start_loc:end_loc]`, which is formation-only: clean.
- **No look-ahead in the z-score.** Rolling 30-day stats end at today's bar, and orders fill at the next bar (open is set equal to close, so fills happen at the next day's close). Reselection fires about a month after the formation window ends (log: `2007-04-30` loads key `(2007,4)`). That makes pairs stale but is not look-ahead.
- **Price vs total return.** Cell 0:
  ```python
  yf.download(...)  # auto_adjust defaults to True
  all_data['Close']
  ```
  This is split- and dividend-back-adjusted, so roughly total return, but:
  - it is adjusted with factors as of the download date;
  - the levels are not prices anyone traded at, yet the hedge ratio β and position sizes are fit on them;
  - there are no delisting returns (moot only because delisted names were already excluded).
- **Costs.** Commission is `0.0000` in cells 5, 11 and 13 (the headline runs) and `0.0005` in cells 2, 7 and 9. There is no slippage and no borrow fee.
- **Cash interest.** Cell 13 sets `RISK_FREE_RATE = 0.03` flat for 2005–2025. `cash_weight = cash/equity` is about 1 because long and short position values net out, so the book earns 3% a year even in 2009–15 and 2020–21, when T-bills paid about 0. This explains about 3.1 of the 5.75% "with interest" CAGR.
- **Iterative snooping.** Parameters moved between runs after seeing results:
  - lookback 30 → 28 (cell 13);
  - entry 2.0 → 2.2;
  - exit 0 → 0.75;
  - VIX 30 / 35 / 25;
  - the sizing divisor 9 vs 10.

  The code comments label variants "Gold Standard" and "the 'Restoration' logic that worked". All of 2005–2025 served as both the exploration set and the test set.

## Implementation bugs that invalidate the numbers

These are not biases, but they are fatal.

1. **Shared-leg collision.** Positions are per ticker: `getposition(d0)`, `close(d0)` and `order_target_percent(d0, …)`.
   - Cell 1's top 15 shares legs: PEP appears 3 times, PG/COST/MO/TMO/UPS twice each.
   - So one pair's exit closes another pair's leg, and one pair's entry resizes another's.
   - The sector counter in cells 9 and 11 has the same problem.
2. **Signal and position disagree.** The z-score is computed on `P0 − β·P1`, but the legs are sized ±50/50 in dollars (cells 5–13). The book is not the spread being watched. Cell 2 trades 1 share vs β shares on $100k, which is why it ends at $99,903.
3. **"Early exit" is a late exit.** Cell 9: a long exits on `zscore >= 0.75` and a short on `zscore <= -0.75`. Both wait until the spread has crossed the mean and overshot.
4. **β overwritten mid-trade.** On reselection, `self.pair_info[pair_key] = {'beta': beta, …}` replaces β for a pair that is still open (cell 9 also resets `entry_date`). The map requires γ and σ frozen at entry.
5. **Rolling mean chases the spread.** A 30-day rolling mean on a spread with a half-life of up to 90 days drifts toward the price. "Reversion to z = 0" can then happen with no real convergence, and the stop at 4σ is hard to hit because σ inflates as the spread widens.
6. **Results can't be reproduced from the saved code.**
   - Cell 13's code prints 71.52% total return (lookback 28). The markdown table in cell 14 and the PNG report 95.01% (an earlier configuration).
   - The 4x code and the grid code are missing; `LEVERAGE_FACTOR = 2.0` is defined but unused.
   - Cell 9 printed a 10.04% total return, but the markdown under it says 62.57%.
7. **Confounded comparisons.** Cell 5 → cell 7 adds the VIX filter *and* turns on 5 bp commission, so the drop from $195k to $169k can't be attributed to either change.

## Results as reported, and what they mean

| Run | CAGR | Vol | Sharpe | MaxDD | Source |
|---|---|---|---|---|---|
| Raw | 3.26% | 10.45% | 0.02 | −21.9% | cell 14 / PNG |
| Raw + 3% cash | 6.40% | 10.45% | 0.33 | −21.3% | cell 14 / PNG |
| 4x | 10.35% | 41.79% | 0.18 | −69.6% | cell 14 / PNG |
| Raw (lookback 28) | 2.62% | 6.82% | −0.06 | −18.9% | cell 13 output |
| Z-grid walk-forward, 2008–25 | 28.76% total | | | | cell 12 |
| SPY correlation / beta | 0.044 / 0.018 | | | | cell 15 |

**What they tell us.**
- Even with every bias running in its favour (survivors only, hindsight sectors, zero costs), the raw strategy earned about cash or less: Sharpe ≈ 0. This fits the published decay of plain pairs-trading profits after about 2002.
- The equity curve in the PNG is a staircase: flat periods broken by a few jumps (2007, 2008, 2011, 2018, 2020) and a ~+50% raw step in early 2025. For about 15 dollar-neutral pairs at about 6% of capital each, steps that size point to unhedged exposure from bug 1/2 or to bad data, not to steady mean reversion.
- The walk-forward grid did worse than fixed entry 2.0. That is evidence that tuning buys nothing here.

**What they don't tell us.**
- How the specified strategy actually performs. The biases and bugs 1–5 change the traded book itself, not just the bookkeeping.
- Whether the bias corrections would raise or lower returns. Survivorship probably flattered the results; the bugs could go either way.
- Anything about alpha. A low SPY beta comes with any dollar-neutral construction, and daily correlation hides co-movement in crises.
- What drove the result: there is no trade count, turnover, per-pair P&L or hit rate.
- The "with interest" and 4x Sharpe ratios add no information: one is mostly the assumed 3% and the other is linear scaling.

**Carry-over lesson.** Freeze every constant before the first run. Keep one book per pair. Make the position equal to the spread being signalled. Report trades and per-pair statistics, so a staircase equity curve can be explained rather than celebrated.
