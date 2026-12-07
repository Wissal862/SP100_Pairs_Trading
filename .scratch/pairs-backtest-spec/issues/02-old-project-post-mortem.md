# Old project post-mortem

Type: research
Status: open
Blocked by: none

## Question

What did the old notebook (`Old Project/stat arb proj.ipynb`, plus `Block 9 analyses.png`) do, what went right, and what went wrong? Which ideas carry into the new spec, which get dropped, and why?

Specifically cover:
- **Biases**: survivorship (current S&P 100 from Wikipedia; `dropna(axis='columns')`), look-ahead (current sectors; any full-sample β/σ), price vs total return (yfinance adjusted close).
- **Design choices worth judging** (judged on reasoning, not on their backtest numbers): 2-year formation, quarterly reselection, half-life filter (5–90 days), 30-day z lookback, p < 0.05, max 15 pairs, max 5 per sector.
- **Feature creep**: VIX filter, time stops, early exit 0.75, the z-score train/test grid, 4x leverage. What each added and why we drop it.
- **Results as reported**: Sharpe, CAGR, drawdown, SPY beta. What they do and don't tell us, given the biases.

Output: a keep / drop / replace table with a one-line reason each. No code changes; all code gets rewritten.
