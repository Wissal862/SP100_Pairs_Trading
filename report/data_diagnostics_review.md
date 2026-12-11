# Data diagnostics: what the reviewer's script shows and where it needs care

*Exploratory data analysis, run after the baseline. Nothing in the strategy was changed and no backtest was run.*

## 1. What we ran

- `data_diagnostics.py` is the independent reviewer's script, used unchanged. We ran it on our real CRSP data. It rebuilds the panel, cohorts and universes with our own `pairs/data_prep.py` functions and reads our saved Engle–Granger screen (`output/pair_selection_diagnostics.csv`, 3,585 candidate pairs). Outputs go to `diagnostics_out/`.
- **Universe check:** the rebuilt universe is identical to our baseline `output/universe_by_cohort.csv` (same PERMNO in every one of the 40 cohorts). It also gives the same average of 89.6 candidate pairs per cohort.
- `diagnostics_checks.py` is our own short addition, with outputs `C1`–`C3`. It adds the reference values and corrections described in Section 3.
- `tests/test_data_diagnostics.py` checks the reviewer's helper functions (variance ratio, half-life, zero crossings, GICS relation) against hand calculations.

## 2. What each output tells us

**D01: universe composition.**
- Each cohort has 100 companies, and on average 7.5 of them are new compared with the previous cohort.
- Companies fall into about 50 sub-industries, but only about 29 of these have two or more members.
- About 21 companies per cohort have no peer in their sub-industry, so they can never be paired.
- The largest sub-industry has 5–8 members, which gives between 65 and 112 candidate pairs per cohort.
- The largest company is on average 20 times bigger than the 100th.
- *What it tells us:* the same-sub-industry rule leaves a small and concentrated candidate pool. A fifth of the universe is unusable, and a few crowded sub-industries supply most of the pairs.

**D01b: companies per sector.**
- On average, Information Technology has about 18 companies, Health Care 17 and Financials 16; Real Estate has 0–4.
- *What it tells us:* the candidate pool is driven by the sectors with many large companies.

**D03: return distributions and volatility (formation windows).**
- The median member has an annualised volatility of 24% (cohort medians range from 17% to 55%).
- The peak is in 2009H2, whose formation window is the financial crisis.
- Pooled daily returns are fat-tailed, with excess kurtosis of 5–30.
- 0.6% of days have a zero return, which includes our zero-filled missing returns.
- *What it tells us:* volatility changes a lot over time, which supports measuring spread volatility in the formation window rather than over a fixed history. The fat tails mean that ±2σ and ±4σ thresholds are hit more often than a normal distribution would suggest.

**D06: correlation by GICS relationship.**
- Average daily return correlation is 0.58 within a sub-industry, 0.47 within an industry group, 0.44 within a sector and 0.35 across sectors.
- After removing each stock's SPY beta, the residual correlation is 0.35 within a sub-industry and about 0 across sectors.
- These numbers are almost the same in formation and in trading (0.35 and 0.35).
- *What it tells us:* GICS sub-industry is a genuinely informative grouping, and short-run co-movement persists out of sample. Correlated daily returns do not, however, imply that the price levels are tied together.

**D07: unit-root tests on each member's log total-return index.**
- In each cohort, on average 5.6% of stocks reject a unit root at 5% (1%–14% across cohorts). That is about the rate we would expect if every price had a unit root. Failing to reject is not proof of a unit root, though: over 252 days the ADF test has little power against slow mean reversion.
- Returns are stationary in essentially all cases.
- *What it tells us:* the data are consistent with the first condition for an Engle–Granger test, namely prices that behave like I(1) series. The few stocks that reject a unit root on their own are the source of the very-low-γ "pairs" we found earlier: in 80% of pairs with γ < 0.25, leg A rejected a unit root by itself.

**D08: pair-level statistics.** This file has one row for each of the 3,585 candidate pairs. For each pair it gives:
- three spreads: our log spread with formation γ, the GGR gap of normalised prices, and the cumulative residual of a return regression;
- the hedge ratio in each half of the formation window;
- market betas and the net beta of the position;
- size and volatility ratios;
- the gap in dividend yield;
- correlations in formation and in trading.

It is the input to D09, D09b and D10. Its trading windows stop at a delisting; 10 pairs have fewer than 20 trading days and are therefore missing some statistics.

**D09: medians by group.** This is the key table. It compares the selected pairs with the rejected candidates, in formation and in trading:

| Median | Selected (389) | Not selected (3,196) |
|---|---|---|
| Variance ratio VR(10), formation → trading | 0.74 → 0.82 | 0.86 → 0.84 |
| Half-life in days, formation → trading | 7.5 → 17.4 | 16.7 → 17.5 |
| Crossings of the formation mean per 6 months, formation → trading | 13.9 → 3.0 | 9.0 → 3.0 |
| Trading spread volatility ÷ formation σ | 1.45 | 1.01 |
| Days with \|z\| ≥ 4 in trading | 7.4% | 0% |

- *What it tells us:* in formation the selected pairs look far more mean-reverting than the rest. In trading the difference disappears for all three spread constructions, and the selected spreads become 45% more volatile than their formation σ. This explains why so many trades hit the ±4 stop.
- By hedge ratio: pairs with γ ≤ 0.25 have a much larger net market beta than balanced pairs (median 0.68 for 0 < γ ≤ 0.25, against 0.17 for 0.5–1). This confirms the position-balance problem.

**D09b: persistence from formation to trading.**
- The rank correlation between formation and trading is 0.58 for return correlation, but only 0.07 for the variance ratio and 0.04 for the half-life.
- The p-value does not predict trading mean reversion (0.04).
- In 52% of pairs the hedge ratio changes by more than half between the two halves of the formation year.
- *What it tells us:* which pairs move *together* is predictable, but which pairs mean-revert *more strongly* is not.

**D10: recurring pairs.** These are the 206 pairs that are candidates in at least 6 cohorts. As written, this file is misleading (see problem 1 below); C3 is the corrected version.

**C1–C3: our additions.**
- **C1, reference values.** We put simulated pairs through our own screen and the reviewer's functions. They have the same daily volatility (1.65%) and correlation (0.58) as our pairs, with either no cointegration or a true 20-day half-life:

| Trading-window median | Our selected pairs | Simulated, no cointegration (selected / not) | Simulated, half-life 20 days (selected / not) |
|---|---|---|---|
| VR(10), our spread | 0.82 | 0.83 / 0.90 | 0.81 / 0.81 |
| Half-life in days | 17.4 | 20.5 / 20.4 | 11.1 / 11.6 |
| Crossings of formation mean per 6 months | 3.0 | 4.0 / 3.0 | 9.0 / 8.0 |
| Volatility ratio, trading ÷ formation | 1.46 | 1.48 / 1.05 | 1.25 / 0.97 |

- **C2, persistence for all three spreads.** The formation-to-trading rank correlation of VR(10) is 0.07–0.08 for our spread, the GGR spread and the return-residual spread alike. It is also near zero, 0.01–0.03, in *both* simulations.
- **C3, hedge ratio with a fixed direction.** We recompute the paths with the same direction in every cohort (lower PERMNO regressed on higher PERMNO). There are 201 recurring pairs, and 99.5% of them change direction in the screen at least once (median 5 times). Even with a fixed direction, γ changes by a median of 0.33 between consecutive cohorts, although these share 6 of their 12 formation months. The median gap between the 10th and 90th percentiles of a pair's γ is 0.89, and 65% of recurring pairs have γ ≤ 0 in at least one cohort.

## 3. Problems and limitations in the diagnostic calculations

1. **D10 mixes two regressions.** Our screen chooses leg A separately in every cohort, as the direction with the smaller p-value. D10 then reports "γ of A on B", so the path switches between "HD on LOW" and "LOW on HD". The two slopes are not reciprocals. We corrected this in C3; the conclusion that hedge ratios are unstable survives the correction. D10 also identifies pairs by ticker, so a ticker change (for example UTX to RTX) splits a pair; C3 uses PERMNO.
2. **No reference values.** In a 126-day window a pure random walk has VR(10) ≈ 0.90, not 1, and an estimated half-life of about 20 days, not infinity. Read without a benchmark, "VR 0.84, half-life 17 days" looks like mean reversion. C1 supplies the benchmark.
3. **Most statistics measure reversion to the wrong level.** The half-life and the variance ratio measure reversion around the trading window's *own* mean. The strategy bets on a return to the *formation* mean c. Only the zero crossings, \|z\| ≥ 4 and the volatility ratio use the formation parameters. These are the statistics that matter economically, and they are also the ones that separate the two simulations most clearly.
4. **D09b is not a test of out-of-sample mean reversion.** It measures whether the *ranking* of pairs persists. In the simulation where every pair is truly cointegrated with the same half-life, the ranking still does not persist. So a low D09b value is consistent with both "no mean reversion" and "equal mean reversion everywhere". D09b also drops pairs with an infinite half-life, and its 3,585 rows are not independent: recurring pairs and overlapping formation windows mean that each cohort's trading window lies inside the next cohort's formation window. No standard errors are given.
5. **The formation statistics are in-sample for the selected pairs.** These pairs were chosen because their formation residuals looked stationary, so their formation VR, half-life and σ are biased in favour of mean reversion. The formation-to-trading "decay" therefore mixes selection bias with any genuine change. The no-cointegration simulation shows the same pattern.
6. **The "classical distance spread" is GGR's spread, not GGR's selection.** D08 applies GGR's normalised-price gap to *our* same-sub-industry candidates. GGR instead match each stock with its closest partner across the whole market. Both D08 and our earlier D3 experiment also keep the normalisation at the start of formation into the trading period. The GGR text we have does not say explicitly whether prices are re-based at the start of trading. This is an open point, and it also affects D3.
7. **The pooled return moments (D03) overstate the fat tails.** Pooling stocks with different volatilities inflates kurtosis even if each stock were normal. Formation windows overlap, so each day appears in two cohorts. The zero-return share includes our zero-filled missing returns.
8. **Smaller points.**
   - The dividend-yield gap uses `dlyret − dlyretx`, which counts all distributions, including special ones.
   - The market factor is SPY rather than a value-weighted CRSP index.
   - `warnings.filterwarnings("ignore")` hides every warning, not just the statsmodels ones.

## 4. What the data tell us

- **The inputs are consistent with what the method assumes.** Prices behave like unit-root series (we rarely reject a unit root, which is not proof that one exists), returns are stationary, and sub-industry peers co-move, out of sample as well.
- **The selected spreads do not.** As a group, they cross their formation mean about 3 times per six months out of sample, as in our no-cointegration simulation; in our simulation with a true 20-day half-life they cross 8–9 times. Their volatility jumps by about as much as selection on noise produces. This does not mean every selected pair is a false discovery: a mix of a few genuine pairs and many spurious ones would produce similar medians.
- **This holds for all three spread constructions.** Swapping the log spread for GGR's price gap or a return residual does not change it.
- **The hedge ratios are not stable.** Across the 201 recurring pairs, which include natural ones such as HD/LOW and BAC/JPM, γ moves by a median of 0.33 between overlapping windows.
- **Overall:** on these diagnostics, the pairs chosen by the 12-month Engle–Granger screen are, as a group, hard to tell apart from pairs selected on noise. The economic links between peers are real, but they show up in correlated returns, not in price spreads that reliably close within six months.
- **These are diagnostics, not tests of the strategy.** The simulations use normal returns with constant volatility, and they do not model the fat tails or volatility clustering seen in D03.

## 5. Data use and sharing

- The diagnostics use CRSP and Compustat data licensed through WRDS for academic use. WRDS advises sharing only results from material transformation, such as calculated metrics or aggregated results, that cannot be reverse-engineered. It treats sharing raw data with non-subscribers as a violation, and CRSP asks for a "Calculated (or Derived) based on data from CRSP" credit line.
- NYU's public WRDS guides (guides.nyu.edu/wrds) say nothing about sharing derived results, and NYU's subscription agreement is not public. We therefore could not verify the NYU-specific terms, and we follow a cautious rule: anything that identifies individual securities stays local.
- **Local only (git-ignored):**
  - D01, which has the market caps of named companies;
  - D04, which has individual daily returns;
  - D11, which has delisting dates and types;
  - D08, D10 and C3 (per pair), which hold identifiable per-pair statistics such as betas, correlations, hedge ratios and dividend gaps.
- **Committed:** only aggregate statistics over many stocks or pairs (D00, D01b, D03, D06, D07, D09, D09b, C1, C2 and the C3 summary), the scripts and this note. Anyone with WRDS access can regenerate the local files by running the two scripts.
- Before sharing anything outside the course, we should confirm with NYU's WRDS representatives.

*Calculated (or derived) based on data from CRSP® US Stock Database, Center for Research in Security Prices (CRSP), The University of Chicago Booth School of Business, accessed via Wharton Research Data Services.*
