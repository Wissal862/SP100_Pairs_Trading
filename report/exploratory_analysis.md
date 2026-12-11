---
title: "Post-Baseline Exploratory Experiments"
subtitle: "Hedge Fund Strategies, NYU — supplement to the final project (DRAFT)"
author: "Kevin Zhang and Wissal Barday"
date: "December 2026"
---

> **Status of these results.** These experiments were designed *after* we had seen the results of the locked baseline. They are motivated by those results and by the options Prof. Conklin raised in our first meeting. They are **exploratory**: they do not replace the headline, the locked robustness table or any constant in the specification. We report each one once, change one thing at a time, and do not pick a "best" variant. Code: `exploratory.py`. Results: `output/exploratory/`.

## 1. The meeting's recommendations and what we implemented

| Prof. Conklin's recommendation | Our implementation | Comment |
|---|---|---|
| Let an algorithm choose pairs; he noted our proposal already used "sector alignment, size alignment" | Same GICS sub-industry on the ranking date; no size rule | Size similarity tested in Experiment 5 |
| Durable company identifiers that survive ticker and CUSIP changes | CRSP PERMNO/PERMCO, CCM link to Compustat GVKEY | As recommended |
| Exit the trade when a company is delisted, merged or goes bankrupt | Both legs closed on the delisting day at the CRSP delisting return | We exit at the delisting, not at the announcement |
| Annual index updates are acceptable | Universe re-ranked every six months | More frequent than required |
| Use total returns, including dividends and corporate actions | Total-return index built from CRSP daily returns | As recommended |
| Error = A − γB; re-estimate γ, e.g. quarterly | Log total-return indices; γ re-estimated every six months | Quarterly re-estimation is robustness row 6 |
| Estimate the error's sd with an EWMA or a 90-day window; "just pick a method" | Sd frozen from the 12-month formation window (as in GGR and RLF) | Both alternatives tested in Experiment 1 |
| Entry at 1, 1.5, 2 or 3 sd is a trade-off; pick a middle value and leave it | Entry at 2 sd, fixed | Sensitivity in Experiment 3 |
| Do not change the threshold over time | Fixed thresholds | As recommended |
| Take profit when the spread returns to its attractor | Exit when z crosses 0 | As recommended |
| A VIX shutoff can be left for later | Not built; GFC/COVID regime table instead | As recommended |
| Beware of overfitting | Every constant fixed before the first backtest | As recommended |
| Test the data and the code | Hard-fail data checks and 52 unit tests | As recommended |
| Expect weak econometrics; "you only have to make money 55% of the time" | Hit rate 44% | Discussed in Section 4 |
| (Not discussed) | Stop-loss at ±4 sd, after which the pair is retired | Taken from the literature; examined in Experiment 4 |
| Documented data shortcuts are "totally fair" (e.g. sampling the S&P 500 at fixed dates) | Top 100 S&P 500 companies by market cap | Our own proxy, documented but not reviewed by him; larger universes tested in Experiment 2 |

The main difference from the meeting's advice is the spread volatility estimate. We followed GGR and RLF in freezing it at the formation-period value, while Prof. Conklin suggested a rolling or exponentially weighted estimate. The meeting also did not discuss a stop-loss or size matching.

## 2. Design

Every experiment starts from the locked headline (top 100, same sub-industry, 12-month formation, Engle–Granger p < 5%, entry ±2, exit 0, stop ±4, 5 bp per leg, 20 slots) and changes exactly one thing. Before running any experiment, the script rebuilds the headline and checks that it reproduces the locked results exactly.

1. **Spread volatility.** We replace the frozen sd with (a) the sample sd of the last 90 daily spread values or (b) an exponentially weighted sd with the RiskMetrics daily decay factor λ = 0.94, which gives a half-life of about 11 trading days (the meeting named no value). The rolling sd is the sample sd (n − 1 in the denominator) of the last 90 spread values, measured around their own 90-day mean. The EWMA sd is pandas' bias-corrected exponentially weighted sd, also measured around its own weighted mean. The spread itself (γ and c) and the 2-sd entry rule are unchanged. Each day's sd uses data up to that day's close only, and the trade is still executed one day later.
2. **Universe size.** We use the top 200 companies, or every eligible S&P 500 company, instead of the top 100, with the same eligibility rules. Because more pairs now qualify, the 20-slot limit binds and pairs are ranked by p-value, as in the specification.
3. **Entry threshold.** We set the entry threshold to 1, 1.5, 2.5 or 3 sd. The exit (0) and the stop-loss (4) stay unchanged.
4. **Stop-loss.** The rule is not changed. For every stopped trade we follow the spread for the rest of the trading period. We also report a **counterfactual** run without a stop-loss, only to measure what the rule costs or saves.
5. **Pair characteristics.** For every qualifying pair we measure (a) the size gap, |ln(cap_A / cap_B)|, on the ranking date and (b) the half-life of the formation spread, from the AR(1) regression Δe_t = a + b·e_{t−1}. We test whether they predict a pair's trading-period return after controlling for the p-value. We also split each cohort's qualifying pairs at the median of each characteristic and trade the two halves separately.

## 3. Results

| Exp. | Variant | Excess CAGR | Sharpe | Volatility | Max DD | Trades | Hit rate | Stop rate | Capital use |
|---|---|---|---|---|---|---|---|---|---|
| — | **Headline (locked)** | **−0.59%** | **−0.40** | **1.45%** | **−13.5%** | **461** | **44.0%** | **51.2%** | **14.0%** |
| 1 | Trailing 90-day sd | −0.33% | −0.15 | 2.00% | −11.4% | 553 | 52.8% | 35.3% | 22.7% |
| 1 | EWMA sd (λ = 0.94) | −1.01% | −0.50 | 1.98% | −19.2% | 589 | 47.9% | 47.4% | 19.6% |
| 2 | Top 200 | −0.69% | −0.28 | 2.36% | −21.2% | 945 | 44.0% | 50.9% | 28.9% |
| 2 | All eligible S&P 500 | −0.85% | −0.33 | 2.51% | −20.0% | 985 | 43.2% | 51.9% | 26.6% |
| 3 | Entry 1.0 sd | −1.01% | −0.53 | 1.88% | −22.4% | 748 | 57.1% | 31.7% | 22.4% |
| 3 | Entry 1.5 sd | −0.90% | −0.53 | 1.68% | −18.3% | 567 | 48.9% | 41.6% | 18.0% |
| 3 | Entry 2.5 sd | −0.22% | −0.18 | 1.19% | −8.0% | 388 | 39.4% | 60.1% | 10.0% |
| 3 | Entry 3.0 sd | −0.24% | −0.25 | 0.95% | −6.1% | 323 | 34.4% | 70.6% | 6.6% |
| 4 | No stop-loss (counterfactual only) | −0.42% | −0.15 | 2.56% | −13.1% | 495 | 56.8% | 0.0% | 30.3% |
| 5 | Similar size (gap ≤ cohort median) | −0.32% | −0.32 | 1.01% | −7.5% | 236 | 44.1% | 50.8% | 7.7% |
| 5 | Dissimilar size | −0.27% | −0.28 | 0.93% | −9.0% | 225 | 44.0% | 51.6% | 6.3% |
| 5 | Fast reversion (half-life ≤ median) | −0.29% | −0.26 | 1.07% | −9.1% | 252 | 44.4% | 53.6% | 6.9% |
| 5 | Slow reversion | −0.30% | −0.33 | 0.89% | −8.5% | 209 | 43.5% | 48.3% | 7.1% |

Excess CAGR is the annual return above T-bills after costs. Capital use is the share of slot-days with an open position. Each Experiment 5 portfolio trades only about half of the headline's pairs, so its two halves should be compared with each other, not with the headline. (`output/exploratory/exploratory_table.csv`.)

**Stop-loss diagnostic** (236 stopped trades; `stop_loss_after_exit.csv`, `stop_loss_summary.csv`):

| After the stop-loss exit | Value |
|---|---|
| Trading days left in the period (median) | 77 |
| Spread returned to zero before the period ended | 19.1% of stopped trades (median 51 days after the stop) |
| Spread still beyond ±4 sd at the end of the period | 58.1% |
| Most adverse z after the stop (median) | −6.1 sd (in the trade's direction) |
| Return had the position been kept (mean / median) | +0.34% / −0.03% |
| Share of kept positions that would have gained | 49.6% (interquartile range −3.9% to +4.9%) |
| Loss realised at the stop (mean) | −4.31% |

**Pair characteristics** (389 selected pairs; OLS with heteroskedasticity-robust t-statistics; `pair_characteristics_regression.csv`):

| | Pair return: coefficient (t) | Pair was stopped out: coefficient (t) |
|---|---|---|
| p-value | −0.210 (−1.15) | +1.30 (0.73) |
| Size gap, \|ln(cap_A / cap_B)\| | −0.002 (−0.37) | +0.049 (1.03) |
| ln(half-life) | +0.005 (0.53) | −0.247 (−2.85) |

## 4. Interpretation

**No single reasonable change makes the strategy profitable.** All 13 variants have a negative excess return, with Sharpe ratios between −0.53 and −0.15. The spread across variants is wide: reasonable choices that a researcher could easily have made instead move the Sharpe ratio from 0.13 below to 0.25 above the headline's −0.40. With 13 variants, the best of them is expected to look better than the headline by chance alone. Choosing it now would be the overfitting the course warned us about, so we do not. Over 20 years a Sharpe ratio of $SR$ has a t-statistic of about $SR\sqrt{20} \approx 4.5\,SR$. The least negative variants (−0.15) are therefore far from significant (t ≈ −0.7). Three variants (the EWMA sd and the 1 and 1.5 sd entries) have t ≈ −2.2 to −2.4. These t-statistics are only approximate, for two reasons. They assume independent daily returns: our daily returns show little first-order autocorrelation (−0.02), but positions last weeks and volatility clusters. And we ran 13 comparisons: with a Bonferroni correction, a variant needs |t| above about 2.9. No variant reaches this, so none is reliably better or worse than zero.

1. **Spread volatility.** The two estimates the professor suggested point in opposite directions. The 90-day sd reduces the loss (−0.33% a year, stop rate 35%), while the EWMA sd increases it (−1.01%). A rolling sd adapts as a spread widens, so fewer trades reach the ±4 stop. It does not make the spreads revert. Neither alternative restores profitability. This does not make the volatility estimate irrelevant, since it clearly changes the results; it is simply not what makes the strategy lose.
2. **Universe size.** A larger universe gives about 15 times more candidate pairs and fills all 20 slots. It doubles trading activity, but the annual loss grows (−0.69% for the top 200, −0.85% for all eligible stocks). With about 1,400 candidates per cohort, our simulated null *expects* roughly 150 pairs to pass by chance (10.7%, Section 6.5 of the report), far more than the 20 slots. This is an expected number under the null, not an observed count; we cannot tell which of the traded pairs are actually false. A larger universe gives more candidates, but not visibly better pairs.
3. **Entry threshold.** Prof. Conklin expected wider thresholds to give fewer but "higher alpha" trades. We see fewer trades, but not better ones: lower thresholds give more trades and higher hit rates, while higher thresholds give fewer trades and more stop-losses. Wider entries lose less mainly because capital is used less (6.6% at 3 sd against 22.4% at 1 sd), not because the trades are better. A 1-sd entry reaches a 57% hit rate, above the "55% of the time" mentioned in the meeting, but it loses the most (−1.01% a year). Winning more often is not enough when the losing trades are larger than the winning ones. Entering at 1 sd, a winner captures only about 1 sd of convergence (from 1 to 0), while a loser gives up about 3 sd before the stop at 4.
4. **Stop-loss.** After a stop, the spread behaves like a random walk. Only 19% of stopped spreads come back to zero within the period, even though a median of 77 trading days remain. Most drift further away (median worst point −6.1 sd). Keeping the position would have earned about zero on average, with a coin-flip outcome (49.6% positive). The stop therefore does not systematically cut trades that would have recovered, and it does not systematically avoid further losses either. It turns an unrecoverable relationship into a realised loss. Without a stop-loss the strategy loses less (−0.42% a year), but it is still negative, with almost twice the capital at risk.
5. **Pair characteristics.** In our sample there is insufficient evidence that size similarity or formation mean-reversion speed predicts a pair's return beyond the p-value: their |t|-statistics are 0.37 and 0.53, and the two halves of each split perform almost identically. With 389 pairs, this does not prove that the characteristics are useless; we simply cannot detect any value in them. Half-life is related to stop-outs (t = −2.85). Pairs whose formation spread reverts fastest are *more* likely to be stopped out (67% against 54% of pairs), possibly because a fast-reverting formation spread has a small sd that is easy to breach later. This relationship does not carry over into returns, and we did not find size alignment, which the professor suggested, to help in our sample.

**Overall.** These experiments support the conclusion of the main report. The weak link is not a tuning choice in the trading rules but the relationships themselves: in our universe, spreads that look cointegrated over 12 months usually do not keep reverting over the next six. Changes that reduce exposure to these spreads (wider entry, fewer pairs) or that avoid realising losses on them (adaptive sd, no stop) shrink the losses but do not create a profit.
