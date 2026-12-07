# Old project post-mortem

Type: research
Status: resolved
Blocked by: none

## Question

What did the old notebook (`Old Project/stat arb proj.ipynb`, plus `Block 9 analyses.png`) do, what went right, and what went wrong? Which ideas carry into the new spec, which get dropped, and why?

Specifically cover:
- **Biases**: survivorship (current S&P 100 from Wikipedia; `dropna(axis='columns')`), look-ahead (current sectors; any full-sample β/σ), price vs total return (yfinance adjusted close).
- **Design choices worth judging** (judged on reasoning, not on their backtest numbers): 2-year formation, quarterly reselection, half-life filter (5–90 days), 30-day z lookback, p < 0.05, max 15 pairs, max 5 per sector.
- **Feature creep**: VIX filter, time stops, early exit 0.75, the z-score train/test grid, 4x leverage. What each added and why we drop it.
- **Results as reported**: Sharpe, CAGR, drawdown, SPY beta. What they do and don't tell us, given the biases.

Output: a keep / drop / replace table with a one-line reason each. No code changes; all code gets rewritten.

## Answer

The old notebook earned about cash (raw Sharpe ≈ 0, CAGR ~3%) even with every bias in its favour: today's S&P 100 from Wikipedia, `dropna(axis='columns')` keeping only stocks listed all 20 years, today's GICS sectors, and zero costs in the headline runs. Its numbers are also unusable because of bugs:
- positions are tracked per ticker in backtrader, so pairs that share a stock corrupt each other;
- the z-score watches a β-spread while the legs are sized 50/50 in dollars;
- the "early exit" at 0.75 actually exits after the mean is crossed;
- β is overwritten while trades are open.

Keep: same-sector pairs, Engle-Granger p < 0.05 ranked by p-value with an N cap, OLS β on the formation window, the half-life filter idea, 2-year formation, quarterly reselection, entry 2 and stop 4.
Replace: the 30-day rolling z with formation μ/σ frozen at entry, the sizing, the cost assumption, the risk-free rate, and the data (WRDS).
Drop: VIX filter, time stop, exit 0.75, per-sector cap, z-grid, 4x leverage, backtrader.

Details, with code causes for each bias: [old-project-post-mortem.md](../research/old-project-post-mortem.md)
