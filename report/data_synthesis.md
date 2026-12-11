# What our data tell us about why the strategy lost money

*A short synthesis for team discussion. It draws on the locked baseline (`output/`), the post-review experiments (`output/post_review/`) and the data diagnostics (`diagnostics_out/`, details in `data_diagnostics_review.md`). No new strategy was run.*

Each point is labelled:
- **[Confirmed]**: measured directly in our outputs.
- **[Plausible]**: an explanation that fits the evidence but is not proven.
- **[Limitation]**: what we cannot conclude.

## 1. What our data are, and what makes them special

- **What we use.** Daily CRSP stock data in the new CIZ format for 2005–2025, together with:
  - historical S&P 500 membership;
  - point-in-time GICS industry codes from Compustat;
  - the CRSP–Compustat link;
  - SPY and T-bill returns.
- **Universe.** Every six months we take the 100 largest S&P 500 companies as they were on that date, which gives 40 cohorts.
- **What makes these data unusual.** They are about the "cleanest" stocks in the world: very large, very liquid, with almost no missing returns. That makes it a hard place to find mispricing. If simple pairs trading still worked anywhere, its costs would be lowest here, but so would the room for any lasting mispricing.
- **The candidate pool is small.** About 21 of the 100 companies have no peer in their sub-industry, so they can never be paired. The remaining ones give only 65–112 candidate pairs per cohort. About half of all candidate pairs come from just five sub-industries: pharmaceuticals (19% on its own), semiconductors, aerospace & defense, diversified banks and biotechnology. [Confirmed, D01 and our universe file]

## 2. How the data shaped our preparation choices

| Feature of the data | Our decision |
|---|---|
| A pair is compared on what an investor earns, dividends included | Total-return index built from CRSP's `DlyRet`, rather than prices |
| In CIZ, the delisting return already sits on the 'Y' row | Use it once; never add `stkdelists` returns on top, to avoid double counting |
| Companies with several share classes (e.g. Alphabet) | Rank companies on their combined market cap; trade one share class |
| Industries and index membership change over time | Point-in-time GICS and S&P membership, to avoid look-ahead bias |
| Recent IPOs have no formation history | Must already trade on the first day of the formation window |
| Rare missing returns | Set to 0 and logged; only 3 such cases fall inside trading windows |

**[Confirmed]** The independent reviewer's script rebuilt our universe from the raw files and matched ours exactly in every cohort, so these choices are implemented consistently.

## 3. What we found in the data

**Volatility.** [Confirmed, D03]
- The typical stock moves about 24% a year, but this varies a lot over time: cohort medians run from 17% to 55%, peaking in the 2008–09 crisis.
- Daily returns have fat tails: excess kurtosis is 5–30 across cohorts, against 0 for a normal distribution.
- What this means for the strategy: a spread's "normal" size measured in one year can be a poor guide to the next. Under fat tails, ±2σ and ±4σ thresholds are crossed more often than a normal-distribution intuition suggests.

**Correlation.** [Confirmed, D06]
- Same-sub-industry peers are clearly the most correlated: a daily correlation of 0.58, against 0.35 across sectors.
- After removing the market, the correlation is 0.35 within a sub-industry and about 0 across sectors.
- These levels are just as high in the following six months as in the formation year. GICS sub-industries really do group stocks that move together.

**Stationarity.** [Confirmed result; the interpretation needs care, D07]
- Only 5.6% of stocks reject a unit root in their log total-return index, about what we would expect if all prices had one. Their returns are clearly stationary.
- We read this as prices *behaving like* random-walk-type series. It is not proof: over one year the ADF test has little power, so a slowly mean-reverting price would usually not be rejected either.
- The few stocks that do reject a unit root matter. A stock that happened to trade sideways can pass the pair test almost on its own, which is how we got "pairs" with γ close to 0 (e.g. INTC/QCOM, γ = 0.002).

**Economic comparability.** [Confirmed, D09 and post-review]
- Same-industry peers are not automatically comparable positions. The median pair differs in size by a factor of about 1.7 (|log size gap| ≈ 0.53).
- With a very small γ, one leg dominates. Pairs with 0 < γ ≤ 0.25 carry a median net market beta of 0.68, against 0.17 for 0.5 < γ ≤ 1.
- Hedge ratios are unstable. For pairs that recur, γ moves by a median of 0.33 between cohorts, even though consecutive cohorts share half of their formation data. It even turns negative at some point for 65% of them (C3).

## 4. Why persistent correlation is not persistent mean reversion

- Correlation is about **daily moves**: on most days, both stocks go up or down together. Mean reversion is about **levels**: when one stock gets ahead, it must come back.
- These are different things. Take two stocks that each move 1.65% a day with a correlation of 0.58 (our typical peer pair). The daily difference between them then still moves about 1.5%. If nothing pulls the gap back, those differences add up to a typical drift of about **17% in six months** (1.5% × √126). That is an illustration, not an estimate.
- So high correlation is compatible with two peers drifting permanently apart, for example when one bank's business improves and the other's does not.
- The data show exactly this split [Confirmed, D09b]:
  - which pairs are highly correlated is quite predictable from one year to the next (rank correlation 0.58);
  - which pairs mean-revert more strongly is not (0.04–0.08, for all three ways of building the spread).
- The strategy needs the second property, not the first.

## 5. How these features connect to the losses

**[Confirmed]** The facts, in order:
1. Our 12-month test passes 10.9% of candidates (389 of 3,585). That is about the 10.7% that would pass by chance with independent random walks, given that we test both directions.
2. In formation the selected spreads look strongly mean-reverting, with a half-life of 7.5 days against 16.7 for rejected pairs.
3. Out of sample:
   - the selected spreads cross their formation mean about 3 times in six months, the same as rejected pairs;
   - their volatility rises to 1.45 times the formation estimate;
   - their \|z\| exceeds 4 on a median of 7% of trading days.
4. 51% of trades end at the stop-loss. The 46 pairs with γ < 0.25 account for 58% of the net loss.
5. Costs (0.12% a year) are small next to the gross loss (−0.47% a year), so costs are not the main cause.

**[Plausible]** The chain that links them:
- With a small candidate pool, a test with modest power and noisy, fat-tailed prices, many selected pairs are probably chance passes or relationships that have already ended.
- Their formation σ is too small, because they were chosen for looking tight in that very window. A move of 4 "formation σ" is therefore only about 2.8 of the real trading σ (4 / 1.45), so the stop is much tighter than intended.
- Spreads that do not reliably return to their old mean then hit the stop more often than they converge.
- Unbalanced low-γ pairs add one-stock risk on top.

**[Limitation]** Our simulations show that the *selected pairs as a group* behave like pairs selected on noise. That does **not** show that every selected pair is a false discovery. A mix of a few real pairs and many spurious ones would produce similar medians, and we cannot tell which is which. The simulations also use normal returns with constant volatility, which is simpler than real data.

## 6. What the alternative experiments teach us

| Variant (all post-baseline, exploratory) | Excess return a year | Sharpe |
|---|---|---|
| Baseline (locked) | −0.59% | −0.40 |
| D1: both legs at least 20% of the position | −0.25% | −0.21 |
| D2: same rules, pairs chosen by price distance instead of the test | −0.08% | −0.08 |
| D3: GGR-style distance strategy, no stop-loss | −0.35% (−0.05% before costs) | −0.10 |
| 13 earlier exploratory variants (volatility estimate, universe size, entry threshold, …) | all negative | −0.53 to −0.15 |

- **[Confirmed]** Removing unbalanced pairs (D1) or replacing the test with a simpler distance rule (D2) loses less. Nothing makes money after costs. None of these returns is reliably different from zero, and we did not formally test the differences between variants.
- **[Plausible]** The results agree with the diagnostics. Changing the selection rule, the thresholds or the volatility estimate does not help much, because what is missing is reliable reversion of price gaps in these stocks over six months, whichever way the gap is measured. The distance rule picks smoother pairs, which means fewer stop-losses, but not pairs with an edge.
- **[Limitation]** Our sample starts in 2006, so we cannot say whether this strategy worked earlier and then faded, as the literature reports. We also tested only a few designs, on large caps only and at daily frequency. Other universes, longer formation windows or intraday data might behave differently.

## 7. Bottom line

- Our data are clean and well prepared, and the economic grouping works: peers really do move together.
- The strategy fails at the next step. In these 100 large US companies, being correlated rarely means that a price gap will close within six months.
- Pair selection that looks good in-sample does not carry over, and some "pairs" are really one-stock bets.
- These are well-supported explanations for the loss, not a proof of its cause.

*Calculated (or derived) based on data from CRSP® US Stock Database, Center for Research in Security Prices (CRSP), The University of Chicago Booth School of Business, accessed via Wharton Research Data Services.*
