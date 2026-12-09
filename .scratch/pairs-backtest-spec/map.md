# Map: S&P 100 pairs-trading backtest spec

Label: wayfinder:map

## Destination

A **locked spec** for a simple, honest pairs-trading backtest on the 100 largest S&P 500 companies (point-in-time), 2005–2025: WRDS access verified, the data recipe and every strategy constant decided (and justified from literature, not from backtest results), and the evaluation/tear sheet defined. Someone can build it from the spec without making a single further decision.

## Notes

- **Spirit**: proof of concept that we understand backtesting and pairs trading. Elegance and simplicity over robustness. If WRDS already handles something, use it; don't rebuild it.
- **No overfitting**: every constant (formation window, reselection cadence, exit z, half-life bounds…) is fixed *before* any backtest, sourced from literature. Sensitivity runs are reported once at the end as a robustness table and never change the headline result.
- **Settled during charting** (2026-12-07 grilling, not tickets):
  - Data: WRDS only (CRSP CIZ daily, CRSP S&P 500 membership (Compustat index history is current-members-only, per [Test WRDS access](issues/01-test-wrds-access.md)), Compustat historical GICS, CCM link). No Bloomberg, no yfinance, no Wikipedia.
  - Identity: CRSP `PERMNO` is the durable ID. No hand-built ID, no CUSIP/SEDOL mapping.
  - Returns: CRSP `DlyRet` (total return, includes delisting returns). Spread is built on a total-return index `cumprod(1+DlyRet)`, not raw price. No corporate-action audit.
  - Dates: 2005–2025; the first formation window starts Jan 2005 (with the 12-month window from [Strategy constants from the literature](issues/03-literature-constants.md), trading starts Jan 2006).
  - Signal: same-sub-industry pairs (see [Sector mapping rule](issues/06-sector-mapping-rule.md)), Engle-Granger cointegration, hedge ratio γ re-estimated at each reselection. Entry |z| ≥ 2 (fixed). Stop at |z| = 4 (fixed, not tuned). Exit z = 0 (from [Strategy constants from the literature](issues/03-literature-constants.md)).
  - Open trades run with γ, intercept c, and σ frozen from formation until profit exit (z crosses 0), stop (|z| ≥ 4), delisting, or the final day of the 6-month trading period (self-contained GGR/RLF cohort close, updated per [Lock the strategy rules](issues/07-lock-strategy-rules.md)).
  - Delisting: the pair dies on the delisting date. Book the delisted leg's CRSP delisting return, close the other leg the same day, and don't follow into an acquirer.
  - A leg that leaves the S&P 100 but keeps trading: the trade runs to its normal exit; the stock is dropped from future selection only.
  - Evaluation includes per-pair Sharpe, pair-return correlation, and realized vs. predicted portfolio Sharpe `SR̄·√(N/(1+(N−1)ρ̄))`.
  - Out: VIX filter, NLP/news, leverage, stop-loss or z optimization, backtrader. All old code is rewritten from scratch (plain pandas).
- **Skills to consult**: `grilling` + `domain-modeling` for grilling tickets; `research` for research tickets.
- **Sources**: `Transcription from meeting.txt` (Prof. Conklin), `Actionables or plan based on chatgpt.txt`, `Instructions and Assignment.txt` (email), `Old Project/`.
- **Tracker**: local markdown. Tickets in `issues/`; research findings in `research/` (not branches: no remote).

## Decisions so far

<!-- one line per resolved ticket: [title](issues/NN-slug.md): gist -->

- [Old project post-mortem](issues/02-old-project-post-mortem.md): about the cash rate, raw Sharpe ≈ 0, even with survivorship and look-ahead bias helping. Bugs in pair positions and sizing mean the old numbers can't be trusted. Keep sector pairs, EG p < 0.05, formation-only β, half-life idea, entry 2 / stop 4. Freeze σ at entry. Drop VIX, time stop, sector cap, z-grid, leverage, backtrader.
- [Strategy constants from the literature](issues/03-literature-constants.md): 12-month formation, 6-month reselection (GGR 2006 / RLF 2016). EG p < 0.05 run both directions, keep the lower p. γ from OLS on log total-return index. Formation μ/σ frozen. Entry 2, exit 0, no half-life filter, top 20 pairs by p. Stop at 4 has no literature source but is kept as our choice. Robustness candidates: 24-month formation, quarterly reselection, distance-ranked selection.
- [How CRSP CIZ handles delistings](issues/04-crsp-ciz-delisting-behavior.md): use only `dsf_v2.DlyRet`. Delisting return is on one extra row with `DlyDelFlg='Y'` (date D), covering cash, acquirer shares and OTC (Lehman ≈ −60%). Pair dies at D, both legs booked on D. If NULL: 0 for mergers, −30% (Shumway) otherwise, logged. Never add legacy delist tables (double count). Avoid the date-bounded join that drops the `'Y'` row.
- [Test WRDS access](issues/01-test-wrds-access.md): `.env` token is a WRDS REST API token; works AFK, no Duo. Compustat index history is current-members-only → universe = CRSP `dsp500list_v2` top-100 fallback. `dsf_v2` / `co_hgic` / CCM all good to 2025-12-31. API traps: exact-match filters only; `count`/`next` lie, so pull per PERMNO with `limit=50000`. Lehman (−60%) and cash-buyout delisting rows verified; SVB/Signature have NULL delisting returns (≈ −99% by price).
- [Universe and data recipe](issues/05-universe-and-data-recipe.md): universe re-formed every 6 months on the last formation day. It's the top 100 eligible S&P 500 companies by summed PERMCO cap. One largest-cap eligible PERMNO per company. Eligible = in index + trading since formation start + verified CCM link (`LU/LC/LS`, `P/C/J`) & `co_hgic` row. Normal-day NULL return = 0%. NULL delisting return = `abs(Y-row DlyPrc)/abs(last close) − 1` if present, else 0% merger/exchange / −30%. Panel carries all GICS levels and `in_universe`; REST pull cached under `data/raw/`.
- Check S&P 100 history via WRDS login (ticket deleted): tried, didn't work. The Postgres login also has only today's members, so the fallback universe stands. Script and evidence deleted to keep the repo lean.
- [Sector mapping rule](issues/06-sector-mapping-rule.md): pairs must share a GICS **sub-industry** on the ranking date, frozen for the period; no special rule for reshuffles. Robustness: industry, then industry group and sector.
- [Pull WRDS data and verify the universe](issues/12-pull-wrds-data-and-verify-universe.md): all reference tables + 3.97M daily rows (all 996 S&P 500 PERMNOs, 2004–2025) cached in `data/raw/`. Audited all 40 universes (236 companies; 65–112 sub-industry candidate pairs/period, median 91.5; 2008 crisis banks present; 0 CCM drops once `LS`/`J` included; only `YHOO` lacks `co_hgic`; 0 delisting imputations fire in top-100). Use `miniconda3\envs\bootcamp_env` (`C:\Python314` segfaults on `pd.to_datetime`).
- [Lock the strategy rules](issues/07-lock-strategy-rules.md): literature constants win (12m formation, 40 self-contained 6m cohorts `2006H1–2025H2`, bidirectional EG `p < 0.05` & `γ > 0`, no half-life filter, top 20 pairs by `p`). All open trades force-close at 6m period end; signal at close `t`, execute at close `t+1` (same-day only for delisting and period end); stopped-out pairs (`|z| ≥ 4`) retire for the rest of the cohort. Per-pair books with fixed `1/(1+γ)` and `γ/(1+γ)` gross weights, fixed `1/20` (`5%`) committed-capital slots (idle slots earn 0% excess return), flat `5 bps`/leg one-way cost, `0` borrow fee.
- [Data validation checks](issues/11-data-validation-checks.md): keep all 985 active 2005–2025 S&P 500 securities in `data/processed/panel_2005_2025.parquet` (3.78M rows). 5 hard-fail checks (100 companies & 1 security/company/period + 0 dupes; drops ≤ 0 CCM / 1 `YHOO` GICS / 10 IPO; all 344 delistings survive + Lehman −60%, BUD +2.07%, SVB −98.98%, SBNY −99.81%; complete active-window GICS + 2016/2018/2023 reshuffles; active-window 0%-fills ≤ 10 & 0 halts) + 2 logged fill lists; all 5 pass 100% now. One-time AAPL `tr_index` vs. Compustat `comp.secm.trt1m` verified (`r = 0.9999994`); no extra runtime downloads.
- [Evaluation and tear sheet](issues/08-evaluation-and-tear-sheet.md): Sharpe computed directly on self-financing daily excess return `R_{p,t}` (no double `r_f` subtraction; companion `R_p + rf` CAGR line via cached Fama-French `rf`; SPY beta/corr via cached CRSP `SPY` `84398`). Diversification `SR̄·√(20/(1+19ρ̄))` evaluated across the 20 continuous slot series, plus exit-reason P&L decomposition, top/bottom 10 trades, full delisting table (noting Lehman drops out of top-100 on `2008-06-30` while `MER`/`WB` stay in `2008H2`), `2006–15` vs `2016–25` + per-cohort bars + GFC/COVID/rest splits, and a 6-variant single-change robustness table (`gind`, `ggroup`, `gsector`, 24m formation, quarterly cohorts, RLF SSD ranking).

## Not yet specified

- **The "documented shortcuts" list.** Whatever we deliberately don't handle, written down for the proposal (Prof. Conklin: "that's totally fair"). Grows as tickets resolve. So far: fallback universe (top 100 by cap, not the official S&P 100), 0% fill for normal-day NULL returns, −30% fill for no-price delistings, 1 company (`YHOO`) dropped for missing pre-2017 Compustat `co_hgic` history, constant initial leg weights per open trade (ignores intra-trade drift/rebalance friction), 0 short-borrow fee (top-100 general collateral), 0 financing spread on net-dollar imbalance when `γ ≠ 1`.

## Out of scope

- **The proposal write-up and HTML slides.** A separate map, started from this spec.
- **Building the backtest code.** It starts after this spec is locked.
- VIX/regime filters, NLP news signals, leverage, Bloomberg data, parameter optimization of any kind. These were ruled out during charting.
