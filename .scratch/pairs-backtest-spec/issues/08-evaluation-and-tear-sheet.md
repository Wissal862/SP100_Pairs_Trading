# Evaluation and tear sheet

Type: grilling
Status: resolved
Assignee: Kevin (claimed 2026-12-08)
Blocked by: 07

## Question

What exactly does the tear sheet report, and how is each number computed?

- Portfolio: CAGR, annualized vol, Sharpe (excess over which risk-free series?), max drawdown, hit rate, avg holding period, # trades, SPY beta/correlation.
- Per pair: Sharpe, trade count, P&L. Pair-return correlation matrix, ρ̄, and realized vs. predicted portfolio Sharpe `SR̄·√(N/(1+(N−1)ρ̄))`.
- Pairs killed by delisting: count and P&L impact (the Lehman story).
- Robustness table (reported, never used to pick): formation window, exit z, GICS level; which few alternatives?
- Sub-periods: 2008, 2020, rest. Does pairs trading decay over time (part of the email's question)?

## Answer

Resolved by grilling, 2026-12-08.

### 1. Headline Portfolio Metrics & Excess-Return Accounting
- **Self-financing excess returns (no double `r_f` subtraction):** From [Lock the strategy rules](07-lock-strategy-rules.md), daily portfolio return `R_{p,t} = (1/20) · Σ_{i=1}^{M} r_{slot,i,t}` is already a self-financing long-short excess return (`0%` excess return on idle/unselected slots).
  - **Excess equity curve:** `E_t = Π_{s ≤ t} (1 + R_{p,s})` over the `T` trading days of `2006-01-03 .. 2025-12-31` (`T = 5,031`).
  - **Excess CAGR:** `E_T^(252 / T) − 1`.
  - **Annualized volatility:** `σ_ann = std(R_{p,t}, ddof=1) · √252`.
  - **Annualized Sharpe ratio:** `SR = (mean(R_{p,t}) / std(R_{p,t}, ddof=1)) · √252`.
  - **Max drawdown:** `min_t (E_t / max_{s ≤ t} E_s − 1)`, plus peak-to-trough-to-recovery dates.
  - **Companion collateralized total-return line:** Also print `CAGR(R_{p,t} + rf_t)` using actual daily 1-month T-bill `rf_t` from `data/raw/ff_factors_daily_2004_2025.parquet` (replacing the old project's flat 3% cash assumption; Sharpe remains strictly on `R_{p,t}`).
  - **Market neutrality (SPY beta & correlation):** Regress daily `R_{p,t}` on daily CRSP `SPY` excess return `R_{SPY,t}^{ex} = DlyRet_{SPY,t} − rf_t` (`PERMNO 84398`, cached in `data/raw/spy_2004_2025.parquet`), reporting OLS `β_SPY`, annualized `α`, and Pearson correlation `corr(R_{p,t}, R_{SPY,t}^{ex})`.
  - **Trade-level summary:** Total closed trades, active-slot utilization (`%` of slot-days with `pos ≠ 0`), average selected pairs per cohort (`M̄`), hit rate (`%` of closed trades with net return `> 0`), mean/median trade net return, average holding period (trading days), and **exit-reason breakdown** (count, `%` of trades, and total net P&L contribution for: `z = 0` profit exit, `|z| ≥ 4` stop-loss, `trade_end` 6-month force-close, and delisting).

### 2. Per-Slot Diversification Check & Granular Pair / Event Attribution
- **Diversification formula (`SR̄ · √(N / (1 + (N−1)ρ̄))`):** Because individual stock pairs rotate every 6 months, evaluate the `N = 20` continuous daily slot return series `r_{slot,1,t} .. r_{slot,20,t}` (`Slot k` = rank-`k` *p*-value pair in each cohort, `0` if `k > M`) across `2006–2025`:
  - Their equal-weighted mean `(1/20) Σ_{k=1}^{20} r_{slot,k,t}` equals `R_{p,t}` identically.
  - Compute per-slot annualized Sharpe `SR_k`, their average `SR̄ = (1/20) Σ SR_k`, the `20 × 20` slot correlation matrix, and mean off-diagonal correlation `ρ̄` (across all `190` pairs `(j < k)`).
  - Report **Predicted Portfolio Sharpe** `SR_pred = SR̄ · √(20 / (1 + 19 · ρ̄))` directly alongside **Realized Portfolio Sharpe** `SR` (plus mean within-cohort active-pair correlation `ρ̄_cohort` across active pairs as a concentration diagnostic).
- **Granular event & tail-loss attribution ("steady gains vs. wipeout events"):**
  - Report the **top 10 best and top 10 worst individual trades** (cohort, tickers, sub-industry, entry/exit dates, exit reason, net slot return) and a **P&L decomposition by exit reason** so the tear sheet shows clearly whether steady `z = 0` convergence gains are offset by `|z| ≥ 4` blowouts or period-end unconverged closes.

### 3. Delisting Table ("The Lehman Story")
- Report a full table of **every open trade force-closed by a delisting** (`delisted_flag == True`): cohort, pair tickers (`PERMNO`s), delisted leg, delisting date, CRSP action/payment code (`MER` cash/stock vs. `GDR` bankruptcy/drop from `stkdelists`), delisting-day leg returns, and net P&L impact on the slot and portfolio.
- Include the documented empirical finding from `data/raw/`: under 6-month self-contained cohorts, Lehman Brothers (`LEH`, `80599`) fell out of the top-100 by market cap on `2008-06-30` (so any `2008H1` Lehman trade closes at `2008-06-30` prior to its `2008-09-18` `−60%` bankruptcy row), whereas **Merrill Lynch (`MER`, `52919`)** and **Wachovia (`WB`, `36469`)** remain in the top-100 through `2008H2` alongside 20 mega-cap M&A delistings (`BUD`, `WYE`, `TWX`, `CELG`, etc.).

### 4. Sub-Periods & Decay Over Time (Answering the Assignment Email)
- **Secular decay split:** Report full headline metrics side-by-side for the two equal 10-year halves **`2006–2015`** vs. **`2016–2025`**, plus a **40-bar per-cohort chart** (`2006H1 .. 2025H2`) showing each 6-month cohort's net return, Sharpe, active pair count `M`, and stop-out count.
- **Crisis vs. calm regime table:** Report annualized return, vol, Sharpe, max drawdown, hit rate, and `4σ` stop rate across three regimes:
  1. **GFC (`2008-01-01 .. 2009-12-31`)**
  2. **COVID shock (`2020-01-01 .. 2020-12-31`)**
  3. **All other years (`2006–2007`, `2010–2019`, `2021–2025`)**
  This directly answers the email's question on whether plain cointegration survives market stress without VIX shutoffs or news NLP.

### 5. End-of-Study Robustness Table (Reported Once, Never Used to Tune)
Report one 7-row comparison table (**Headline** + **6 single-change variants**, changing one specification choice at a time with all other rules fixed; no `z`-threshold grid):
1. **Headline:** `gsubind` (sub-industry), 12m formation, 6m cohorts, *p*-value top-20 ranking.
2. **GICS Industry (`gind`):** widen pair grouping to 6-digit GICS industry.
3. **GICS Industry Group (`ggroup`):** widen pair grouping to 4-digit GICS industry group.
4. **GICS Sector (`gsector`):** widen pair grouping to 2-digit GICS sector (assignment email baseline).
5. **24-month formation window:** trailing 24 calendar months (`2004–2005` for `2006H1`; data already cached in `dsf_v2_sp500_2004_2025.parquet`).
6. **Quarterly reselection (3-month cohorts):** 80 non-overlapping 3-month trading periods (`2006Q1 .. 2025Q4`) with trailing 12-month formation.
7. **Distance-ranked cointegration (RLF 2016):** among same-sub-industry pairs passing bidirectional EG `p < 0.05` & `γ > 0`, rank top 20 by minimum sum of squared deviations (SSD) of formation-start-normalized total-return indices rather than lowest *p*-value.
