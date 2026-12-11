# Validation report

How we checked that the code does what `spec.md` says. There are three layers:

1. **Unit tests** on tiny hand-made inputs, where the expected value is computed by hand.
2. **End-to-end tests** on synthetic WRDS-shaped data, which check properties that must hold for any data (no look-ahead, accounting identities, reproducibility).
3. **Hard-fail data checks** that run inside `main.py` on the real WRDS data and stop the run if anything is off (spec §4.2).

Run: `.venv/Scripts/python -m unittest discover -s tests -t .`
Environment: Python 3.13, pandas 3.0.6, numpy 2.5.3, statsmodels 0.15.0. **Status: all tests pass (2026-12-11).**

## 1. What is tested, expected vs actual

| Area | Test (file::name) | Input | Expected (by hand) | Actual |
|---|---|---|---|---|
| **Long/short returns** | `test_backtest::test_short_spread_round_trip` | γ=1, z path 0, 2.5, 1, −0.5, …; r_A = −2%, r_B = +1% on the holding day | day of fill: −0.0005; holding day: −1·(0.5·(−0.02) − 0.5·0.01) = **+0.015**; exit day: −0.0005 | pass |
| | `test_long_spread_profits_when_A_outperforms` | long spread, r_A = 4%, r_B = 0 | +0.5·0.04 = **+0.02** | pass |
| **Hedge-ratio weights** | `test_hedge_ratio_weights` | γ = 3 → w_A = 0.25, w_B = 0.75 | −(0.25·0.02 − 0.75·0.01) = **+0.0025** | pass |
| **Transaction costs** | `test_short_spread_round_trip`, `test_forced_close_on_last_day` | one round trip | total cost **0.0010** of slot capital (5 bp × 2 legs-weights summing to 1 × 2 trades) | pass |
| **One-day lag** | `test_one_day_execution_lag` | signal on day 1 | fill on day 2, first P&L on day 3 | pass |
| **Stop-loss + retirement** | `test_stop_loss_retires_pair` | z hits −4.2 on day 2, stays beyond −2 later | exit on day 3 (`stop_loss`), **no re-entry** afterwards | pass |
| **No entry beyond stop** | `test_no_entry_beyond_stop` | z = −4.5 | no trade | pass |
| **Forced closure** | `test_forced_close_on_last_day` | open position on the last day | closed on the last day, reason `period_end` | pass |
| **No pointless last-day entries** | `test_no_new_entry_in_last_two_days` | signal on day K−2 / K−3 | none / one trade | pass |
| **Exit and entry never on the same day** | `test_exit_and_new_entry_never_on_same_day` | profit exit followed by a new signal | second entry after first exit | pass |
| **Delisting** | `test_delisting_closes_same_day_with_crsp_return` | short spread, leg B's 'Y' row return −60% | −(0.5·0.01 − 0.5·(−0.60)) − 0.0005 = **−0.3055**; closed the same day; zero afterwards | pass |
| | `test_delisting_while_flat_just_retires` | pending entry when a leg delists | order cancelled, no trade, no cost | pass |
| | `test_missing_return_with_open_position_fails_loudly` | NaN return while holding | `ValueError` (never silently ignored) | pass |
| **Portfolio aggregation** | `test_twenty_slot_aggregation_and_pnl_partition` | 2 pairs | R_p = Σ slots / 20; idle slots 0; Σ trade P&L = Σ R_p; gross − net = costs/20 | pass |
| **Shared legs** | `test_shared_leg_pairs_are_independent` | two pairs sharing stock 1 | each slot equals the pair traded on its own (old project's backtrader bug) | pass |
| **Hedge ratio (OLS)** | `test_selection::test_ols_recovers_known_gamma_and_intercept` | y_A = 0.3 + 1.7 y_B + noise | γ = cov/var, c = ȳ_A − γ ȳ_B (10 d.p.), residual mean 0, σ with ddof = 1 | pass |
| **Base-date invariance** | `test_log_spread_is_invariant_to_index_base` | rescale both indices | γ and σ unchanged, only c moves | pass |
| **Cointegration test** | `test_cointegrated_pair_detected_and_random_walks_mostly_not` | AR(1) gap vs independent random walks | p < 0.01 for the cointegrated pair; rejection rate < 12% for random walks | pass |
| **Bidirectional choice** | `test_bidirectional_keeps_lower_p_value` | 3 stocks | p = min(p_ij, p_ji), leg A = the dependent variable of that direction | pass |
| **Same-group restriction** | `test_only_same_group_pairs_are_tested` | 4 stocks, 3 sub-industries | only the one same-sub-industry pair | pass |
| **Top-20 ranking** | `test_top20_by_p_value_with_permno_tiebreak`, `test_negative_gamma_never_selected_and_fewer_than_20`, `test_ssd_ranking_variant` | synthetic screens | 20 lowest p, ties by permno; γ ≤ 0 never selected; SSD ranking variant | pass |
| **Formation/trading separation** | `test_screen_ignores_trading_period_data` | scramble all prices after the ranking date | selection output identical | pass |
| **Broad screen reuse** | `test_broad_screen_restricted_equals_narrow_screen` | sector screen filtered to sub-industry | identical to a direct sub-industry screen | pass |
| **Missing returns** | `test_data_prep::test_return_fill_rules_and_no_double_counting` | NULL normal-day return | 0.0, logged | pass |
| **Delisting returns, no double counting** | same | 'Y' row DlyRet 0.25, `stkdelists.delret` 0.9 | **0.25** (delret ignored) | pass |
| **NULL delisting fallback** | same | price −0.40 on 'Y' row, last close 20 | 0.4/20 − 1 = **−0.98** (abs() of negative midpoint); no price: merger 0, other −30% | pass |
| **Rows after delisting** | `test_rows_after_first_delisting_row_dropped` | row after the 'Y' row | dropped | pass |
| **Total-return index** | `test_return_fill_rules_and_no_double_counting` | returns 1%, 0, 2%, 0 | cumprod(1 + r) | pass |
| **Cohort dates** | `test_semiannual_boundaries`, `test_quarterly_and_24_month_variants` | business-day calendar | spec §3.2 dates (2006H1: 2005-01-03 / 2005-12-30 / 2006-01-02 / 2006-06-30); no overlap | pass |
| **CCM link priority** | `test_ccm_priority_and_dates` | P and J links | P wins; ties → lowest gvkey | pass |
| **Point-in-time GICS** | `test_gics_point_in_time` | reclassified in Sept 2018 | old code on 2018-06-29, new code on 2018-12-31 | pass |
| **Multiple share classes** | `test_universe_rules` | new bigger class without formation history | company ranked on summed cap (1100); older class represents it | pass |
| **Look-ahead (membership)** | same | company joins S&P 500 after the ranking date | excluded | pass |
| **Survivorship** | same | company delists during the trading period | included | pass |
| **Eligibility drop counts** | same | IPO, no CCM link | drop_ipo = 1, drop_ccm = 1 | pass |
| **Data checks catch errors** | `test_checks_fail_on_a_lost_delisting_row`, `test_checks_fail_on_a_missing_member_day` | corrupted panel | `AssertionError` | pass |
| **Net-exposure financing check** | `test_net_exposure_financing_by_hand` | long spread, γ = 3, rf = 2 bp/day | +0.5 · 0.0002 / 20 = **+5e-6** on exposed days only | pass |
| **Metrics** | `test_evaluation_and_pipeline::test_sharpe_cagr_vol_by_hand`, `test_max_drawdown_dates`, `test_beta_and_rf_handling`, `test_diversification_formula` | hand series | CAGR, vol, Sharpe (no rf double-count), drawdown −28% with peak/trough/recovery dates, β = 0.5, SR_pred = SR when ρ = 1 | pass |
| **Reproducibility** | `test_reproducible` | full pipeline twice | identical returns and selections | pass |
| **Pipeline invariants** | `test_trades_respect_cohort_boundaries_and_lag`, `test_selected_pairs_valid`, `test_exit_reason_pnl_partition` | synthetic 2004–2008 | entry > signal > ranking date; trades inside their cohort; same sub-industry; p < 0.05, γ > 0; ≤ 20 pairs; exit-reason P&L sums to total | pass |

## 2. Checks that run on every `main.py` run

- The five hard-fail data checks of spec §4.2, with results written to `output/data_checks/validation_checks.csv`.
- Logged fills: `normal_day_zero_fills_full_panel.csv`, `active_window_zero_fills.csv`, `delisting_return_fills.csv`.
- Accounting: Σ trade P&L = Σ daily R_p, and the number of portfolio days equals the number of trading days in 2006–2025 (`assert` in `main.py`).
- Robustness row 1, re-derived from the broad sector screen, must reproduce the headline returns exactly (`assert` in `robustness.py`).
- Reconciliation with Kevin's earlier `universe_40_periods.parquet` and `panel_2005_2025.parquet` when present (`reconciliation_with_kevin.csv`).

## 3. Expected values on the real data (from the December 2026 audit)

Reproduced on 2026-12-11 from a fresh WRDS REST API download (`download_wrds.py`):

| Quantity | Documented | Our run |
|---|---|---|
| raw daily rows | 3,973,530 | 3,973,530 |
| panel rows 2005–2025 / securities | 3,778,445 / 985 | 3,778,445 / 985 |
| trading days 2005–2025 / 2006–2025 | 5,283 / 5,031 | 5,283 / 5,031 |
| distinct companies across 40 universes | 236 (237 PERMNOs) | 236 (237) |
| delisting rows (2005+) | 344 | 344 (355 from 2004) |
| Lehman / BUD / SVB / SBNY delisting returns | −60.00% / +2.07% / −98.98% / −99.81% | −60.0000% / +2.0706% / −98.9840% / −99.8143% |
| drop_ccm / drop_gics / drop_ipo per ranking date | 0 / ≤1 (YHOO) / 0–6 | 0 / ≤1 (YHOO, to 2017H1) / 0–6 |
| sub-industry candidate pairs per cohort (min/median/max) | 65 / 91.5 / 112 | 65 / 91.5 / 112 |
| universe delistings inside trading periods | 21, all mergers with a CRSP return | 21, all mergers with a CRSP return |
| active-window 0% fills | 3 stock-period rows | 3 (ABBV 2013-01-02; REGN 2015-06-09 in two cohorts) |

Differences, both explained: `co_hgic` has 46,064 rows against the audit's 46,063 (a later WRDS revision), and the first run stopped on check 4 because spec §4.2 lists PERMNO 85914 (Best Buy) for American Tower. All 12 reshuffle PERMNOs were verified by ticker, and AMT was corrected to 86111.

Independent checks of the real results, recomputed outside the pipeline from the raw CRSP returns: the XTO/DVN delisting trade (+0.052441), a CRM/INTU stop-loss (−0.034004) and a DD/DOW period-end trade (+0.000093) match the trade ledger; the Sharpe ratio recomputed from `daily_returns.csv` is −0.3995; and the sum of slot returns divided by 20 equals R_p on every day. Kevin's processed files were not available, so `reconciliation_with_kevin.csv` was not produced; the match with the audit figures above replaces it.

## 4. Outstanding concerns

1. **Real-data run done (2026-12-11).** All hard-fail checks pass and the audit figures are reproduced (§3).
2. **Multiple testing.** The bidirectional screen's false-positive rate is about 10.7% (simulated), not 5%. This is documented, reported per cohort, and tested in two exploratory rows (E1 uses BH on the Bonferroni pair p-value 2·min(p_ij, p_ji)) (see `PROJECT_STATUS.md` §4).
3. **The engine trusts the dense-data check.** A missing return during an open trade raises an error instead of guessing. The variant universes (24-month, quarterly) are not run through the full check list; a gap there would stop the run with a clear message rather than corrupt it.
4. **Synthetic data is a test tool, not a model of the market.** Its "Sharpe ratio" says nothing about the real strategy.
