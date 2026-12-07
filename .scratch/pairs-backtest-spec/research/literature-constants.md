# Strategy constants from the pairs-trading literature

Answers [issues/03-literature-constants.md](../issues/03-literature-constants.md). Every value below is fixed before any backtest and is never tuned.

## Sources actually read

- **GGR**: Gatev, E., Goetzmann, W. N. & Rouwenhorst, K. G. (2006). "Pairs Trading: Performance of a Relative-Value Arbitrage Rule." *Review of Financial Studies* 19(3), 797–827. Read in full as Yale ICF Working Paper 08-03 (Feb 2006 version). Quotes are from §2 "Methodology".
- **RLF**: Rad, H., Low, R. K. Y. & Faff, R. (2016). "The profitability of pairs trading strategies: distance, cointegration and copula methods." *Quantitative Finance* 16(10), 1541–1558. doi:10.1080/14697688.2016.1164337. Read in full (§4.1 distance, §4.2 cointegration).
- **Krauss**: Krauss, C. (2017). "Statistical arbitrage pairs trading strategies: Review and outlook." *Journal of Economic Surveys* 31(2), 513–545. Read only through a slide summary of the paper, so it is cited only for what other papers did.
- **Do & Faff**: Do, B. & Faff, R. (2010). "Does Simple Pairs Trading Still Work?" *Financial Analysts Journal* 66(4), 83–95; Do, B. & Faff, R. (2012). "Are Pairs Trading Profits Robust to Trading Costs?" *Journal of Financial Research* 35(2), 261–287. **Not read in full** (paywalled). Their details come from the abstracts and from Krauss.
- **Vidyamurthy**: Vidyamurthy, G. (2004). *Pairs Trading: Quantitative Methods and Analysis*. Wiley. **Not re-read.** The claim that it uses log prices is from memory: medium confidence.
- **EG**: Engle, R. F. & Granger, C. W. J. (1987). "Co-integration and Error Correction." *Econometrica* 55(2), 251–276.

## Recommended constants

### 1. Formation window: **12 months (252 trading days)**
- GGR §2: "We form pairs over a twelve-month period (formation period) and trade them in the next six-month period (trading period). Both twelve months and six months are chosen arbitrarily and have remained our horizons since the beginning of the study."
- RLF §4.1: "The formation period is chosen to be 12 months." They use the same window for the cointegration method. Do & Faff (2010, 2012) keep GGR's design.
- Why: it is the literature's default. Using it means we did not pick the window ourselves.
- **Consequence for the map:** with 12 months, the first formation window is 2005 and the first trades start in Jan 2006. map.md currently says "2005–06 is the first formation window", which assumes a 2-year window. That line needs a decision. I did not edit it.

### 2. Reselection cadence / trading period: **every 6 months, non-overlapping**
- GGR §2: 6-month trading period. GGR and RLF also start a new portfolio *every month*, so six overlapping portfolios are open at once (GGR §2.3: "six different traders whose formation and trading periods are staggered by one month").
- Why: 6 months is the standard horizon. Running one non-overlapping cohort is the same as running one of GGR's six staggered traders. That keeps it simple, and the averaging over overlaps isn't needed.

### 3. Cointegration test and threshold: **Engle–Granger two-step, MacKinnon p < 0.05, run in both directions and keep the direction with the lower p-value**
- EG (1987) is the two-step test. RLF §4.2.2: "We use the two-step Engle-Granger approach (Engle and Granger 1987) to test for the existence of cointegration." Vidyamurthy (2004) uses an adapted EG test (via Krauss).
- 5%: Caldeira & Moura (2013) use EG at 5% (via Krauss). The RLF sections I read do not state their significance level.
- Asymmetry: in finite samples, the EG residual-ADF result depends on which leg is the dependent variable. Running both orderings and keeping the lower p-value is symmetric and needs no arbitrary choice of leg. The chosen ordering also sets which leg is "A" and which γ is used.
- Cost: taking the minimum of two p-values makes the effective test size slightly above 5%. This barely matters because we rank and cap the pairs anyway (§10).
- Use EG/MacKinnon critical values (`statsmodels.tsa.stattools.coint`), not plain ADF critical values on the residual.

### 4. Hedge ratio γ: **OLS of log A on log B (with intercept), using log of the total-return index over the formation window**
- Spread: s_t = log A_t − γ·log B_t − c.
- Vidyamurthy (2004) works in log prices (medium confidence, from memory). RLF use OLS on cumulative-return (normalised-price) *levels*, each scaled to $1 at the start of formation (§4.1–4.2).
- Why logs: the total-return index `cumprod(1+DlyRet)` has an arbitrary base date. In logs, rescaling only shifts the intercept, so γ does not depend on the base date and no per-window renormalisation is needed. In levels, γ changes with the base date unless you rescale each window as RLF do.
- Position: long $1 of A against short $γ of B, or the reverse. This matches RLF's dollar construction in §4.2.2.

### 5. Spread mean and σ: **mean and std of the formation-window residual, fixed for the whole cohort (and so frozen at entry)**
- GGR §2.2: open when prices diverge "by more than two historical standard deviations, as estimated during the pairs formation period."
- RLF §4.2.2: "calculate the spread's mean μe and standard deviation σe, with the data of the formation period. These parameters are used in the trading period as trades' open and close triggers"; z = (spread − μe)/σe.
- Why: this is the literature's rule. It is simpler than a rolling or EWMA σ, it matches the map's "frozen at entry" rule automatically, and it has no extra window length to choose. The old project's 30-day rolling σ is a different, adaptive signal with an extra free parameter.

### 6. Exit z: **0**
- GGR §2.2: "We unwind the position at the next crossing of the prices."
- RLF §4.2.2: "We close both positions once the spread returns to zero, which translates into the pair returning to their long-term equilibrium."
- Why: both baseline papers use full reversion to the mean. 0.25 or 0.75 appear only in tuned variants.

### 7. Half-life filter: **none**
- GGR, RLF and Do & Faff (as summarised) do not use one. Do & Faff's selection refinements are industry matching plus the number of zero-crossings in formation (via Krauss), not half-life.
- Half-life of an AR(1)/OU fit is a practitioner tool. It is usually attributed to Chan (2013), *Algorithmic Trading*, Wiley; I did not check that against the text. I found no canonical bounds, so 5–90 days would be our own invention.
- Why: the EG test at 5% already requires mean reversion. A second filter would only add two numbers we chose ourselves.

### 8. Entry z: **2: conventional, confirmed**
- GGR §2.2 (quoted above). RLF §4.2.2: "open ... long and short positions when the normalized spread diverges beyond 2." Do & Faff use the same GGR rule.
- GGR fn. 7: "The optimal trigger point in terms of profitability may actually be much higher than 2 standard deviations". They did not tune it, so neither do we.

### 9. Stop z: **4: reasonable, but not from the literature**
- GGR has no stop-loss: positions open at the end of the trading period "are calculated at the end of the last trading day" (§2.2). RLF also close unconverged trades at period end and only note that "a stop-loss measure, can potentially limit the extreme losses" (§5.3), without using one.
- Why 4 is fine: it is a round number, twice the entry distance, set before testing. I found no literature value to replace it.
- **Note for ticket 07:** in GGR and RLF the end of the trading period acts as an implicit *time stop* (at most 6 months). Our design lets trades run past reselection, so a trade that neither converges nor hits |z| = 4 could stay open indefinitely. A max holding period of 6 months (one trading period) is the literature-faithful backstop. That is a ticket-07 decision; it is not decided here.

### 10. Pair ranking / cap: **top 20 by lowest EG p-value among same-sector pairs with p < 0.05; trade fewer if fewer pass**
- 20 pairs is the convention: GGR "top 5 and 20 pairs", RLF "20 cointegrated pairs", Caldeira & Moura (2013) top 20 (via Krauss).
- Ranking by the EG statistic: Dunis et al. (2010) find that in-sample EG/ADF t-statistics have some predictive power for out-of-sample information ratios (via Krauss). RLF instead rank by SSD first and keep the first 20 that pass EG. That needs a second (distance) metric, so it is listed as a robustness variant.
- Why: a single criterion that does both the test and the ranking, with the literature's N. The old cap of 15 has no source.

## Robustness table candidates (reported once, never used to choose)

1. **Formation 24 months**: the old project's value. EG has low power on 252 observations, so this is the most obvious challenge to item 1.
2. **Quarterly reselection** (3-month trading period): the old project's cadence, against the 6-month GGR period.
3. **RLF-style selection**: rank same-sector pairs by SSD of normalised prices and take the first 20 that pass EG at 5%. This tests whether our p-value ranking matters.

## Not constants, but found along the way (for ticket 07)

- GGR also report a "one-day waiting" variant: trade on the day after the signal, to remove bid-ask bounce. Monthly excess returns drop by about 30–55 bp on fully-invested capital (§3.1). GGR use the one-day wait for all later results. Executing the day after the signal is the honest choice.
- GGR and RLF close a pair on delisting using the CRSP delisting return. This matches the map's existing rule.
