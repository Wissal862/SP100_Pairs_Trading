# Map: S&P 100 pairs-trading backtest spec

Label: wayfinder:map

## Destination

A **locked spec** for a simple, honest pairs-trading backtest on the point-in-time S&P 100, 2005–2025: WRDS access verified, the data recipe and every strategy constant decided (and justified from literature, not from backtest results), and the evaluation/tear sheet defined. Someone can build it from the spec without making a single further decision.

## Notes

- **Spirit**: proof of concept that we understand backtesting and pairs trading. Elegance and simplicity over robustness. If WRDS already handles something, use it; don't rebuild it.
- **No overfitting**: every constant (formation window, reselection cadence, exit z, half-life bounds…) is fixed *before* any backtest, sourced from literature. Sensitivity runs are reported once at the end as a robustness table and never change the headline result.
- **Settled during charting** (2026-12-07 grilling, not tickets):
  - Data: WRDS only (CRSP CIZ daily, Compustat historical index constituents + historical GICS, CCM link). No Bloomberg, no yfinance, no Wikipedia.
  - Identity: CRSP `PERMNO` is the durable ID. No hand-built ID, no CUSIP/SEDOL mapping.
  - Returns: CRSP `DlyRet` (total return, includes delisting returns). Spread is built on a total-return index `cumprod(1+DlyRet)`, not raw price. No corporate-action audit.
  - Dates: 2005–2025; 2005–06 is the first formation window.
  - Signal: same-sector pairs, Engle-Granger cointegration, hedge ratio γ re-estimated at each reselection. Entry |z| ≥ 2 (fixed). Stop at |z| = 4 (fixed, not tuned). Exit z comes from literature research.
  - Open trades run to their own exit (exit z, stop, or delisting) with γ and σ frozen at entry. Reselection only governs *new* entries. **Assumption, stated in the spec**: pairs that stay cointegrated get reselected naturally, so we aren't churning the same pairs.
  - Delisting: the pair dies on the delisting date. Book the delisted leg's CRSP delisting return, close the other leg the same day, and don't follow into an acquirer.
  - A leg that leaves the S&P 100 but keeps trading: the trade runs to its normal exit; the stock is dropped from future selection only.
  - Evaluation includes per-pair Sharpe, pair-return correlation, and realized vs. predicted portfolio Sharpe `SR̄·√(N/(1+(N−1)ρ̄))`.
  - Out: VIX filter, NLP/news, leverage, stop-loss or z optimization, backtrader. All old code is rewritten from scratch (plain pandas).
- **Skills to consult**: `grilling` + `domain-modeling` for grilling tickets; `research` for research tickets.
- **Sources**: `Transcription from meeting.txt` (Prof. Conklin), `Actionables or plan based on chatgpt.txt`, `Instructions and Assignment.txt` (email), `Old Project/`.
- **Tracker**: local markdown. Tickets in `issues/`; research findings in `research/` (not branches: no remote).

## Decisions so far

<!-- one line per resolved ticket: [title](issues/NN-slug.md): gist -->

## Not yet specified

- **Data validation checks.** Prof. Conklin stressed testing AI-written data code. Which checks prove the panel is right (e.g. ~100 members per date, no gaps inside a membership spell, known events like Lehman 2008 present with sane delisting returns)? Becomes specifiable once the data recipe is locked.
- **Multiple share classes of one company** (GOOG/GOOGL, BRK). Two PERMNOs, same PERMCO: they must never be paired with each other, and may double-count a company in the universe. Likely folds into the universe/data recipe ticket once we see what WRDS returns.
- **The "documented shortcuts" list.** Whatever we deliberately don't handle, written down for the proposal (Prof. Conklin: "that's totally fair"). Grows as tickets resolve.

## Out of scope

- **The proposal write-up and HTML slides.** A separate map, started from this spec.
- **Building the backtest code.** It starts after this spec is locked.
- VIX/regime filters, NLP news signals, leverage, Bloomberg data, parameter optimization of any kind. These were ruled out during charting.
