---
title: "Does Cointegration Pairs Trading Still Work on US Large Caps? A Point-in-Time Backtest, 2006–2025"
subtitle: "Hedge Fund Strategies, NYU — Final Project (DRAFT)"
author: "Kevin Zhang and Wissal Barday"
date: "December 2026"
---

> **Draft status.** All sections are written. Every empirical number comes from the final run of `python main.py` on the WRDS data (December 2026), saved in `output/`. The pipeline re-checks the data figures quoted in Sections 3–5 on every run.

## 1. Introduction and research objective

A pairs trade bets that two similar stocks that have drifted apart will move back together. If Coca-Cola has risen much more than PepsiCo, with no change in their businesses to justify it, we sell Coca-Cola, buy PepsiCo and wait for the gap to close. The idea is old and simple, and Gatev, Goetzmann and Rouwenhorst (2006) famously showed that it earned large excess returns in US stocks from 1962 to 2002. Later work found that these profits declined over time: for GGR's top-20 pairs, Do and Faff (2010) report average excess returns of 0.86% a month in 1962–1988, 0.37% in 1989–2002 and 0.24% in 2003–2009.

We investigate whether a standard, literature-based cointegration pairs strategy still earns money on the largest US companies over the last twenty years (2006–2025), once the backtest is built on the right data. We focus less on finding a profitable rule and more on building a backtest we can trust: a strategy can only be judged if the backtest behind it is free of the usual data errors.

In practice this means three things:

1. **No survivorship bias.** We trade only stocks that were actually among the largest companies *at the time*, including those that later went bankrupt (Lehman Brothers) or were acquired (Anheuser-Busch, Merrill Lynch).
2. **No look-ahead bias.** Every decision uses only information available on the day it is made: index membership, industry classification, hedge ratios and trading signals.
3. **No tuning after the fact.** Every strategy constant was fixed from the academic literature *before* we ran a single backtest, and we keep it even if the results are disappointing.

Our first attempt at this project failed on all three counts (Section 5.3). That failure shaped most of the design choices described below.

**Main finding.** Built this way, the strategy does not work. Over 2006–2025 it earns −0.59% a year in excess of T-bills after costs (Sharpe ratio −0.40), and it loses in both decades. Weak pair selection is a plausible contributor: on average about as many pairs pass the cointegration test as pure chance would produce, some selected "pairs" are dominated by a single stock, and more than half of all trades end at the stop-loss. A simple distance-based selection does no worse than the cointegration test in our sample (Section 10.4). None of our seven pre-specified robustness variants has a positive excess return. Neither do the further exploratory experiments, run after the baseline, that follow Prof. Conklin's suggestions on volatility estimation, entry thresholds and size alignment (Sections 9–10).

## 2. Literature review

**Distance and cointegration pairs trading.** Gatev, Goetzmann and Rouwenhorst (2006, "GGR") match stocks by the sum of squared deviations (SSD) between their normalised price paths over a 12-month *formation period*. They then trade the closest 20 pairs over the next 6 months, opening a position when the spread exceeds two historical standard deviations and closing it when prices cross. The cointegration approach (Vidyamurthy, 2004) replaces the distance measure with a statistical test: two non-stationary price series are *cointegrated* if some linear combination of them is stationary, i.e. mean-reverting (Engle and Granger, 1987). Rad, Low and Faff (2016, "RLF") compare distance, cointegration and copula methods on US data from 1962 to 2014 using the same 12-month/6-month design, and report average excess returns of 91 bp a month for the distance method and 85 bp for the cointegration method before transaction costs (38 and 33 bp after costs). Krauss (2017) surveys this literature.

**Decay of profits.** Do and Faff (2010) extend GGR's sample to 2009 and confirm that the profits of the simple distance strategy declined, from 0.86% a month in 1962–1988 to 0.37% in 1989–2002 and 0.24% in 2003–2009. Their attribution suggests that greater market efficiency explains only part of the drop; rising arbitrage risk accounts for up to 70% of it. They also find that the strategy did particularly well in prolonged turbulence, namely the 2000–02 bear market and the 2007–09 financial crisis. Do and Faff (2012) show that after commissions, market impact and short-selling fees, pairs trading remains profitable but at much more modest levels. RLF report that trading opportunities for the distance and cointegration methods fell considerably after 2009. Together these motivate our question of whether the strategy still works, our split of the sample into 2006–2015 and 2016–2025, and our separate look at the GFC and COVID.

**Execution and data.** GGR show that waiting one day between the signal and the trade lowers returns, because part of the apparent profit is bid-ask bounce. We adopt this one-day wait. On the data side, Shumway (1997) shows that ignoring delisting returns biases results, and the −30% default for missing performance-related delisting returns is usually attributed to him (we take this convention from Schwarz, Walter and Weiss, 2026, as the full 1997 text is paywalled). Schwarz, Walter and Weiss (2026) compare CRSP's legacy and new ("CIZ") formats, including how delisting returns are recorded, which we rely on in Section 3.4.

*Citation note:* we read GGR (working-paper version), RLF and the CRSP documentation in full. Do and Faff (2010, 2012) and Shumway (1997) are cited only for statements we confirmed in their published abstracts. Vidyamurthy (2004) is cited for the log-price cointegration framework as described in secondary sources (we did not have access to the book).

## 3. Data collection and preparation

### 3.1 Sources

All data comes from WRDS, through its REST API:

| Data | WRDS table | Use |
|---|---|---|
| Daily stock file (CRSP CIZ format) | `crsp.dsf_v2` | daily total returns, prices, market caps, delisting rows |
| Historical S&P 500 membership | `crsp.dsp500list_v2` | who was in the index on each date |
| Historical GICS codes | `comp.co_hgic` | industry classification on each date |
| CRSP–Compustat link | `crsp.ccmxpf_linktable` | maps CRSP security IDs to Compustat company IDs |
| Delisting details | `crsp.stkdelists` | type of delisting (merger, bankruptcy, …) |
| SPY ETF returns | `crsp.dsf_v2` (PERMNO 84398) | market beta and correlation |
| 1-month T-bill rate | `ff.factors_daily` | risk-free rate |

We downloaded the daily file for every security that was ever in the S&P 500 between 2004 and 2025: 996 securities and 3,973,530 daily rows. Including 2004 lets us run a 24-month formation window as a robustness check without another download.

### 3.2 Identifiers

Prof. Conklin warned us that tickers and CUSIPs change over time, and that firms like Axioma build their own durable company IDs for this reason. We did not need to build one, because CRSP already provides two:

- **PERMNO** identifies one *security* (one share class) and never changes, even when the ticker or name does.
- **PERMCO** identifies one *company*. Alphabet, for example, has one PERMCO but two PERMNOs (GOOGL and GOOG).

We link PERMNOs to Compustat company IDs (GVKEY) through the CRSP–Compustat link table. We keep only verified links (link types LU, LC, LS; primary flags P, C, J). With these filters no company is lost for lack of a link on any ranking date.

### 3.3 Total returns

Pairs trading compares how much two stocks *returned*, including dividends, so price changes alone are not enough. CRSP's daily return `DlyRet` already includes dividends, splits and other distributions. From it we build a total-return index for each stock:

$$
I_{k,t} = \prod_{s \le t} (1 + r_{k,s}),
$$

where $r_{k,s}$ is the daily return of stock $k$ on day $s$. This index answers the question "how much would \$1 invested in the stock at the start be worth today, with dividends reinvested?". The base date does not matter for us, because we work with $\ln I_{k,t}$ in a regression with an intercept, which absorbs any constant scaling. As a one-time check, Apple's monthly total returns built this way matched Compustat's independent series with a correlation of 0.9999994.

Missing returns are rare among large caps. When a normal trading day has no return, we set it to 0%, i.e. we carry the price forward. This invents no price movement and uses no future information. Inside the windows of the stocks we actually consider, this happens on only 2 stock-dates in 20 years (ABBV on 2 January 2013 and REGN on 9 June 2015).

### 3.4 Delistings, mergers and bankruptcies

This was the issue we worried about most at the start. In the CIZ format, CRSP adds one extra row on the trading day after a stock's last trade, flagged `DlyDelFlg = 'Y'`. Its return is the *delisting return*: the cash paid in a cash takeover, the value of the acquirer's shares in a stock merger, or the over-the-counter recovery value after a bankruptcy. For example:

| Event | Date of 'Y' row | Delisting return |
|---|---|---|
| Lehman Brothers bankruptcy | 2008-09-18 | −60.00% |
| Anheuser-Busch \$70 cash takeover | 2008-11-18 | +2.07% |
| SVB Financial failure | 2023-03-13 | −98.98% (price-implied, see below) |
| Signature Bank failure | 2023-03-13 | −99.81% (price-implied) |

Two pitfalls are easy to fall into here, and both are documented bugs in public research code:

1. **Double counting.** The legacy CRSP files kept delisting returns in a separate table, which researchers had to add to the last return. In CIZ the delisting return is *already* in `DlyRet` on the 'Y' row, so adding `stkdelists.delret` on top would count the loss twice. We never do this.
2. **Silently dropping the 'Y' row.** The 'Y' row is dated *after* the last trading day. Joining identifiers with a date filter (e.g. "link valid on this date") can therefore throw it away. We avoid this by looking up identifiers at the earlier of the row date and the last trading date.

When CRSP reports no delisting return (SVB and Signature Bank, neither of which ever entered our top-100 universe), we use the price on the 'Y' row relative to the last close. We take absolute values because CRSP stores bid-ask midpoints as negative prices. Only if that price is missing too do we fall back to 0% for mergers or −30% otherwise (Shumway, 1997). Inside our top-100 universes this fallback never fires: all 21 delistings of universe members during a trading period have a CRSP delisting return.

### 3.5 Data checks

Prof. Conklin advised us to have AI-written data code checked with "proper data tests and unit tests". Our pipeline therefore stops with an error unless all of the following hold (spec §4.2):

1. Exactly 100 companies, one security per company, in each of the 40 universes; no duplicate rows; no missing or infinite returns; no missing trading day for any universe member during its formation and trading windows.
2. At every ranking date, no company is dropped for a missing CRSP–Compustat link, at most one is dropped for missing GICS history (Yahoo, see §5.2), and at most ten as recent IPOs.
3. Every delisting row survives (344 rows since 2005), and the four benchmark events above match to within 5 basis points.
4. The 2016 Real Estate, 2018 Communication Services and 2023 payments GICS reclassifications appear on the right dates.
5. No trading halts and at most 10 zero-filled returns inside active windows.

**Results.** We downloaded the WRDS tables again through the WRDS REST API (`download_wrds.py`) and rebuilt everything from them. The download reproduces our earlier data audit: 2,084 index-membership intervals, 996 securities, 3,973,530 daily rows, no duplicates, and coverage from 2 January 2004 to 31 December 2025. The only difference is one extra row in the Compustat GICS history (46,064 rows against 46,063), a later WRDS revision. The rebuilt universes also match the audit: 236 companies (237 securities) enter the top 100 at some point, the number of candidate pairs per cohort ranges from 65 to 112 (median 91.5), and 21 universe members are delisted during a trading period, all of them in mergers with a CRSP delisting return.

| Check | Result |
|---|---|
| 1. Universe shape, duplicates, finite returns, complete histories | 40 × 100 companies; 0 duplicates; 0 non-finite returns; 0 missing member-days |
| 2. Eligibility drops per ranking date | at most 6 recent IPOs, 0 missing CCM links, at most 1 missing GICS (Yahoo, to 2017H1) |
| 3. Delisting rows and benchmarks | all 355 delisting rows since 2004 kept (344 since 2005, as in the audit); Lehman −60.00%, Anheuser-Busch +2.07%, SVB −98.98%, Signature Bank −99.81% |
| 4. GICS reclassifications | all 12 expected transitions found on the right dates |
| 5. Halts and zero-filled returns in active windows | 0 halts; 3 stock-period rows (2 stock-dates: AbbVie's first trading day, 2 January 2013, and Regeneron on 9 June 2015, which falls in two cohorts' windows) |

All checks pass (`output/data_checks/validation_checks.csv`). One check first failed because the GICS reshuffle list in our specification gave the wrong PERMNO for American Tower (85914, which is Best Buy). We verified all twelve PERMNOs by ticker and corrected this one to 86111; no rule or threshold changed.

## 4. Historical investment universe construction

### 4.1 Why not the official S&P 100?

We initially aimed to use the historical constituents of the S&P 100 index. However, every index-membership table available through NYU's WRDS subscription (Compustat and Capital IQ, via both the REST API and the PostgreSQL login) lists only *current* members, with no end dates. Using them would bring back the survivorship bias we are trying to remove. To address this limitation, we use the CRSP S&P 500 membership history, which *is* point-in-time, and take its 100 largest companies on each ranking date. This proxy is our own choice. Prof. Conklin told us that documented shortcuts in the data construction are acceptable ("that's totally fair"), but he did not review this specific proxy. Our universe is therefore "the 100 largest S&P 500 companies", which is close to, but not identical with, the S&P 100. The index committee also weighs factors other than size, and our boundary around rank 100 differs slightly.

### 4.2 Construction on each ranking date

We rebuild the universe every six months, on the last trading day of each formation window (the *ranking date*), in five steps:

1. Take all securities in the S&P 500 on that date that trade with a positive market cap.
2. Compute each **company's** market cap as the sum over its share classes, so that Alphabet is ranked at its full size.
3. Keep *eligible* securities: those that already traded on the first day of the formation window (excluding IPOs and spin-offs that lack a full year of prices), that have a verified link to Compustat, and that have historical GICS codes on that date.
4. Represent each company by its largest eligible share class. Filtering before choosing matters for Alphabet in 2014: the newly issued GOOG class was slightly larger than GOOGL but had no formation history, so GOOGL represents Alphabet until GOOG has a full year of prices.
5. Keep the 100 largest companies.

Over the 40 cohorts this gives 236 distinct companies. Each universe includes the companies that were large *at that time*, so in 2006–2008 the universe contains Lehman Brothers, Merrill Lynch, Wachovia, Washington Mutual and AIG.

![Figure 0. Timeline of one cohort: 12-month formation window, ranking date, 6-month trading period.](figures/fig0_cohort_timeline.png)

## 5. Addressing survivorship and look-ahead bias

### 5.1 Survivorship bias

A stock enters our universe only if it was large on the ranking date. Whether it later survived plays no role. If it delists while we hold it, we book its CRSP delisting return. One example shows why this matters. Lehman was in our universe from 2006H1 to 2008H1, peaking at rank 70. By 30 June 2008 its share-price collapse had pushed it below the top-100 cutoff, so it was not in the 2008H2 universe. Any open 2008H1 trade in Lehman was closed on 30 June 2008, before the September bankruptcy. This is exactly what a trader following our rules at the time would have done. Merrill Lynch and Wachovia, in contrast, stayed in the universe through 2008H2.

### 5.2 Look-ahead bias

- **Membership and size** are measured on the ranking date only.
- **Industry codes** are the GICS codes valid on the ranking date. This matters because GICS was reshuffled three times in our sample: Real Estate was split from Financials in 2016, Communication Services was created in 2018 (moving Alphabet, Meta, Netflix and Disney), and Visa and Mastercard moved to Financials in 2023. Our old project used today's codes for all years, which is look-ahead. We freeze each cohort's codes for its six trading months. One company, Yahoo, has no usable GICS history before 2017 in Compustat (its history was overwritten when it became the fund Altaba). We do not patch data by hand, so Yahoo is excluded in 2006H1–2017H1 and logged.
- **Hedge ratios and spread statistics** are estimated on the formation window only and frozen for the trading period.
- **Trades execute one day after the signal** (Section 7.3).

Our test suite checks these properties directly. For example, one test changes all prices *after* the ranking date and confirms that the selected pairs and their parameters do not change.

### 5.3 What went wrong in our first attempt

Our earlier notebook, written before this project's redesign, earned roughly the cash rate (raw Sharpe ratio ≈ 0.02) *despite* several biases that should have flattered it:

- It took today's S&P 100 from Wikipedia and dropped every stock with a missing day, so it only traded survivors.
- It used today's GICS sectors for all years.
- It ran with zero commissions in the headline runs.
- It credited a flat 3% interest on cash, even in the years when T-bill rates were near zero.
- It had a fatal bookkeeping bug. The backtesting library tracked positions per ticker, so when two pairs shared a stock (PepsiCo appeared in three pairs), one pair's trades silently changed the other's position.
- Its parameters were adjusted after looking at the results (entry 2.0 → 2.2, exit 0 → 0.75, several VIX cutoffs, leverage).

We rewrote everything from scratch with independent bookkeeping per pair and fixed every constant in advance.

## 6. Cointegration-based pair selection methodology

### 6.1 Intuition

Two stocks in the same business are exposed to the same demand and costs, so their prices tend to wander together. The prices themselves are not mean-reverting, since each can trend up or down forever. But if the *gap* between them (after scaling one of them) is mean-reverting, the pair is *cointegrated*. We then expect a wide gap to close, and that expected closing is what we trade.

### 6.2 Candidate pairs

Within each cohort's universe, two companies are candidates only if they share the same 8-digit GICS **sub-industry** on the ranking date (e.g. Soft Drinks: Coca-Cola and PepsiCo; Home Improvement Retail: Home Depot and Lowe's). The assignment suggested grouping by sector. Among 100 mega-caps, however, a sector is very broad (Information Technology contains both Apple and Visa until 2023), and the median cohort would have 622 sector-level candidates against 91.5 at sub-industry level. Fewer, closer candidates mean fewer chance discoveries (Section 6.5). We report the industry, industry-group and sector groupings as robustness checks.

### 6.3 Engle–Granger test and hedge ratio

Let $y_{k,t} = \ln I_{k,t}$ be the log total-return index of stock $k$ over the 12-month formation window. For a candidate pair $(A, B)$ we fit, by ordinary least squares,

$$
y_{A,t} = c + \gamma \, y_{B,t} + e_t .
$$

Here $\gamma$ is the **hedge ratio**: a 1% move in B "corresponds" to a $\gamma$% move in A. The intercept $c$ absorbs the difference in levels, and $e_t$ is the **spread**, i.e. how far A is from where B says it should be. The Engle–Granger (1987) test asks whether $e_t$ is stationary, using an augmented Dickey–Fuller test on the residuals with MacKinnon p-values (we use `statsmodels.tsa.stattools.coint`, with the lag length chosen by AIC). A small p-value is evidence that the spread mean-reverts.

The test result depends on which stock is put on the left-hand side. We run it both ways and keep the direction with the smaller p-value; that direction defines A, B and $\gamma$. A pair **qualifies** if $p < 0.05$, $\gamma > 0$ and the spread has positive variance. From the residuals we also keep the formation standard deviation $\sigma = \text{sd}(e_t)$. The residual mean is zero by construction of OLS.

### 6.4 Selecting 20 pairs

We rank qualifying pairs by p-value and keep at most 20 (GGR and RLF also trade 20 pairs). Pair $k$ is assigned to capital slot $k$. If fewer than 20 qualify, the remaining slots stay empty. We apply no half-life filter and no cap per industry, because neither has a standard value in the literature and each would add a parameter for us to choose.

### 6.5 Multiple testing: an honest caveat

In a median cohort we run about 92 tests, so some pairs will pass at 5% purely by chance. Testing both directions and keeping the better p-value makes this worse. We measured this with simulations of pairs that are *not* cointegrated (252 days, 2,000 draws each): independent random walks, random walks with a realistic drift (about 10% a year), and random walks with correlated shocks (correlation 0.6, as for two stocks in the same industry). In all three cases the one-direction test rejects 6–7% of the time, but "the better of two directions" rejects **10–11%** of the time (Monte Carlo standard error about 0.7 points), roughly double the nominal 5%. Across ~92 candidates, that means about 10 pairs per cohort can pass with no true relationship at all. Some of our 20 selected pairs are therefore likely to be false discoveries. This is a common weakness of cointegration pair screens rather than a bug in ours.

We did not change the locked method after finding this. Instead we report, for each cohort, the number of qualifying pairs against the number expected by chance. Because the smaller of two p-values is not itself a valid p-value, any false-discovery correction must first correct for the two directions. We use the Bonferroni pair p-value $p_{\text{pair}} = \min(1,\ 2\min(p_{ij}, p_{ji}))$, which the same simulations show brings the false-positive rate back to 5–6%. We then apply the Benjamini–Hochberg (1995) procedure within each cohort. We report the resulting q-value of every pair and run two **exploratory** variants that keep the headline screen but demand stronger evidence: (E1) only pairs with q < 5%, and (E2) only pairs with $\min(p_{ij},p_{ji}) < 1\%$. They are saved separately from the locked robustness table and are not alternative headline results.

The simulation is re-run with the main pipeline (2,000 draws of independent random walks; `output/eg_null_size_simulation.csv`). It gives a false-positive rate of 6.0% for one direction, 10.7% for the better of two directions, and 5.7% for the Bonferroni pair p-value. On our data an average cohort has 89.6 candidate pairs, of which 9.7 qualify, against 9.6 expected by chance. Only 16 of the 389 selected pairs over the 40 cohorts have a q-value below 5% (`output/multiple_testing_by_cohort.csv`). Section 9.8 discusses what this means for the results.

## 7. Trading strategy and portfolio construction

### 7.1 The trading signal

During the 6-month trading period we keep $c$, $\gamma$ and $\sigma$ fixed at their formation values and compute each day's standardised spread, the **z-score**:

$$
z_t = \frac{\ln I_{A,t} - \gamma \ln I_{B,t} - c}{\sigma}.
$$

$z_t = 2$ means A is two formation standard deviations "too expensive" relative to B.

### 7.2 Rules

| Situation | Signal at today's close | Action at tomorrow's close |
|---|---|---|
| Flat and $-4 < z_t \le -2$ | A is cheap relative to B | **Long the spread**: buy A, sell B |
| Flat and $2 \le z_t < 4$ | A is expensive relative to B | **Short the spread**: sell A, buy B |
| Long and $z_t \ge 0$ / short and $z_t \le 0$ | spread has converged | close (profit exit) |
| Long and $z_t \le -4$ / short and $z_t \ge 4$ | spread has kept widening | close (stop-loss) and **retire** the pair until the cohort ends |
| Either leg delists today | — | close both legs **today**, booking CRSP's delisting return |
| Last day of the trading period | — | close any open position **today** |

The entry (2) and exit (0) levels are GGR's and RLF's. The stop at 4 is our own pre-committed choice: twice the entry distance, fixed before testing. Neither paper uses a stop. Retiring a stopped-out pair stops us from immediately re-entering a relationship that has apparently broken. We never open a trade that would have no holding day before the period ends.

### 7.3 Execution timing

All signals are observed at the close of day $t$ and executed at the close of day $t+1$ (GGR's "one-day wait"). Trading at the same close that generates the signal would assume we can act on a price at the instant it is printed, and it rewards bid-ask bounce. The only same-day actions are forced closes on a delisting day and on the last day of the period.

### 7.4 Position sizing and returns

Each slot holds \$1 of gross exposure split between the legs in the hedge ratio:

$$
w_A = \frac{1}{1+\gamma}, \qquad w_B = \frac{\gamma}{1+\gamma}.
$$

With $\gamma = 1$, this means \$0.50 long and \$0.50 short. The daily return of slot $k$ while a position $\text{pos}\in\{+1,-1\}$ is open is

$$
r_{k,t} = \text{pos} \cdot (w_A \, r_{A,t} - w_B \, r_{B,t}),
$$

minus transaction costs of 5 basis points per leg on the day of each entry and exit (10 bp of slot capital per round trip). Because $w_A r_A - w_B r_B \approx (\Delta \ln I_A - \gamma \, \Delta \ln I_B)/(1+\gamma)$, the slot's P&L moves with the spread we watch. Our old project violated this: it traded 50/50 dollar-neutral legs while watching a $\gamma$-weighted spread.

### 7.5 The portfolio

The fund has 20 equal slots of 5% each (GGR's "committed capital"). Idle slots, either empty or not currently trading, earn nothing *in excess of* the risk-free rate. The daily portfolio return is

$$
R_{p,t} = \frac{1}{20}\sum_{k=1}^{20} r_{k,t}.
$$

Economically, the fund keeps its capital in T-bills and runs self-financing long-short books on top. $R_{p,t}$ is therefore already an **excess return**. The Sharpe ratio is simply $\overline{R_p}/\text{sd}(R_p)\cdot\sqrt{252}$, with no risk-free rate subtracted a second time. For comparison we also report the total return including the actual T-bill rate, $R_{p,t} + r_{f,t}$, instead of the flat 3% our old project assumed.

One subtlety. When $\gamma \neq 1$ an open slot is not dollar-neutral: it is net long or short $\text{pos}\cdot(w_A - w_B)$ dollars. If that imbalance is financed at the risk-free rate, the exact excess return of the slot has an extra term $-\text{pos}\cdot(w_A - w_B)\, r_{f,t}$, which our locked formula (spec §6.4) leaves out. We keep the locked formula for the headline and report, as a check, the Sharpe ratio and CAGR with this financing term included. On our data the term is negligible. It adds 0.0004 percentage points a year to the excess return and changes the Sharpe ratio from −0.3995 to −0.3993, because positions are open only 14% of the time and T-bill rates were close to zero for much of the period.

Every pair has its own book, even when two pairs share a stock. In the real fund the two positions in the shared stock would simply be netted; keeping them separate changes no returns and makes the bookkeeping impossible to corrupt.

## 8. Walk-forward backtesting framework


The backtest is a chain of 40 self-contained cohorts, labelled 2006H1 to 2025H2. For cohort 2006H1, the formation window is January–December 2005. The universe is ranked and the pairs are selected on 30 December 2005, and trading runs from 3 January to 30 June 2006. The next cohort forms on July 2005–June 2006 and trades in July–December 2006, and so on. Every cohort starts flat and ends flat, so no position, parameter or pair carries over. The 40 trading periods cover every trading day from 3 January 2006 to 31 December 2025 exactly once.

GGR run six overlapping portfolios, each starting one month apart. We run a single chain, which is equivalent to following one of GGR's six traders and keeps the accounting simple.

Our code has four stages, each tested separately: (1) data checks and universe construction; (2) pair screening on formation data only; (3) the trading engine; (4) evaluation. Two accounting identities are checked on every run: trade-level P&L must add up to the portfolio's daily P&L, and the number of portfolio days must equal the number of trading days. Our validation report (`VALIDATION.md`) lists every test and its hand-calculated expected value.

## 9. Empirical results and performance evaluation

Every number in this section comes from the final run of `python main.py` on the WRDS data. The tables are in `output/`, formatted by `report/results_tables.py`. We changed no rule after seeing them.

### 9.1 Headline performance (2006–2025)

| Metric | Net of costs | Before costs |
|---|---|---|
| Excess CAGR | −0.59% | −0.47% |
| Annualised volatility | 1.45% | 1.45% |
| Sharpe ratio | −0.40 | −0.32 |
| Maximum drawdown | −13.46% | −11.92% |
| Drawdown peak / trough / recovery | 28 Jan 2009 / 12 Feb 2025 / not recovered | |
| Longest drawdown | 4,258 trading days | |
| Total excess return, 2006–2025 | −11.12% | |
| CAGR including the T-bill return | +1.09% | |
| Beta / correlation with SPY | −0.001 / −0.02 | |
| Annual alpha vs SPY (t-statistic) | −0.57% (−1.74) | |

The locked strategy lost money relative to T-bills. After costs, one dollar of committed capital fell to about \$0.89 in excess-return terms over the 20 years (Figure 1). Including the T-bill return, it grew to about \$1.24 (1.09% a year), which is less than T-bills alone would have earned.

The losses are small in size because most of the capital sits idle (Section 9.2): annual volatility is only 1.45%.

*Statistical significance.* If daily returns were independent, the Sharpe ratio of −0.40 over 5,031 days would correspond to a t-statistic of −1.79. Newey–West standard errors, which allow for autocorrelation and changing volatility, give t-statistics between −1.86 (5 lags) and −2.03 (40 lags). The approximate 95% confidence interval for the Sharpe ratio runs from about −0.80 to 0.00. The loss is therefore borderline significant: it sits just above or just below the 5% threshold, depending on how the standard error is computed. What we can say firmly is that there is no evidence of a positive return (`output/post_review/inference.csv`).

*Allocated versus deployed capital.* The headline divides profits by all 20 slots, even though only 9.7 pairs were selected on average and positions were open only 14% of the time. The return per dollar depends strongly on the denominator (`output/post_review/capital_definitions.csv`):

| Capital measure | Definition | Annual excess return |
|---|---|---|
| Allocated (headline) | 20 slots of 5%, used or not | −0.58% |
| Selected pairs (GGR's "committed capital") | \$1 per pair selected in the cohort | −0.73% |
| Pairs that traded (GGR's "employed capital") | \$1 per pair that opened at least once | −0.77% |
| Deployed | \$1 of gross position, counted only on days a position is open | −4.15% |

These figures are arithmetic averages (mean daily return × 252), so the headline appears as −0.58% rather than the compounded −0.59%. GGR measure returns per \$1 long *and* \$1 short, which is \$2 of gross position per pair, while we measure per \$1 of gross position, so our figures must be doubled before comparing them with GGR's. The deployed figure is the fairest measure of the trades themselves, but it overstates what an investor would earn, because a fund cannot hold capital only on the days it trades.

*Market neutrality.* At the portfolio level the strategy is market neutral (beta −0.001, correlation −0.02). This is an aggregate statement. Individual positions are not always balanced. With leg weights 1/(1+γ) and γ/(1+γ), a pair with γ = 0.1 is 91% in one stock and 9% in the other, so that position is mostly a bet on a single stock. These single-stock exposures cancel out across positions and over time, which is why the portfolio beta is close to zero (Section 9.8).

Transaction costs are not the reason for the losses. They cost 0.12% a year, and the strategy loses 0.47% a year even before costs. The equity curve peaked in January 2009 and never recovered. Losses built up steadily from 2012 onward, with a large step in the first half of 2019 (Figure 2).

![Figure 1. Growth of \$1 of committed capital: excess return before and after costs, and total return including the T-bill rate.](figures/fig1_equity_curve.png)

![Figure 2. Drawdown of the after-cost excess-return equity curve.](figures/fig2_drawdown.png)

### 9.2 Trading activity

| Statistic | Value |
|---|---|
| Trades | 461 (23.1 per year) |
| Pairs selected per cohort (average) | 9.7 of 20 slots |
| Slot utilisation (share of slot-days with an open position) | 14.0% |
| Hit rate (share of trades with a positive return) | 44.0% |
| Mean / median trade return | −0.50% / −0.88% |
| Mean / median holding period | 30.5 / 23 trading days |
| Share of trades closed by the stop-loss | 51.2% |

Two facts stand out. First, on average only 9.7 pairs qualified, so about half of the 20 slots stayed empty. The slots that were filled held a position only part of the time, so on an average day only 14% of committed capital was at work. This is why both the volatility and the losses are small. Second, more than half of all trades ended at the ±4 stop-loss.

### 9.3 Where does the P&L come from? Exit reasons

| Exit reason | Trades | Share | Hit rate | Mean trade return | Mean holding days | Summed P&L (% of capital) |
|---|---|---|---|---|---|---|
| Profit exit ($z$ crosses 0) | 142 | 30.8% | 100.0% | +5.04% | 30.0 | +35.57% |
| Stop-loss ($\lvert z\rvert \geq 4$) | 236 | 51.2% | 4.2% | −4.31% | 23.1 | −51.05% |
| End of trading period | 81 | 17.6% | 61.7% | +0.83% | 52.6 | +3.71% |
| Delisting | 2 | 0.4% | 50.0% | +2.06% | 38.5 | +0.21% |
| **All trades** | **461** | | **44.0%** | **−0.50%** | **30.5** | **−11.57%** |

The four rows add up to −11.57% of capital. This is a simple sum, so it differs slightly from the compounded total excess return of −11.12%.

So do the steady gains from converging spreads survive the losses on spreads that never converge? They do not. Convergence pays when it happens, at +5.0% per profit exit. But 236 spreads diverged to the stop-loss, against 142 that converged, and the stop-losses cost more than all profit exits earned (Figure 4). A pair whose spread keeps drifting away instead of reverting behaves exactly like a pair that was never cointegrated (Section 9.8).

![Figure 4. Summed P&L contribution of each exit reason, as a share of initial capital.](figures/fig4_exit_reasons.png)

### 9.4 Diversification across the 20 slots

The average slot has a Sharpe ratio of −0.14, and the slots are almost uncorrelated: the mean pairwise correlation is $\bar\rho = 0.014$ (0.031 within the same cohort). Diversification therefore works as designed, but it diversifies a negative average. The formula $\overline{SR}\sqrt{20/(1+19\bar\rho)}$ predicts a portfolio Sharpe ratio of −0.56, against a realised −0.40. The formula assumes 20 slots of equal activity. In our portfolio the higher-numbered slots are rarely filled, so it overstates the number of independent bets and is only a rough guide here.

### 9.5 Delistings during open trades

| Cohort | Pair | Delisted stock | CRSP delisting | Entry → exit | Trade return | Portfolio P&L |
|---|---|---|---|---|---|---|
| 2010H1 | XTO / DVN | XTO Energy (A leg) | merger, paid in stock | 17 Mar → 28 Jun 2010 | +5.24% | +0.26% |
| 2015H1 | MRK / AGN | Allergan (B leg) | merger, paid in cash and stock | 9 Mar → 17 Mar 2015 | −1.13% | −0.06% |

Only two open trades were ended by a delisting. Both delistings were mergers for which CRSP reports a delisting return: ExxonMobil's all-stock acquisition of XTO Energy, and Actavis's acquisition of Allergan. We checked the XTO/DVN trade by hand from the raw CRSP returns and obtained the same +5.24%. All 21 delistings of universe members during a trading period were mergers. No universe member went bankrupt during a trading period: Lehman Brothers was in our universe until 2008H1 but had dropped out of the top 100 by the June 2008 ranking date.

### 9.6 Has pairs trading decayed? 2006–2015 vs 2016–2025

| Period | Excess CAGR | Volatility | Sharpe | Max drawdown | Trades | Hit rate | Stop rate |
|---|---|---|---|---|---|---|---|
| 2006–2015 | −0.53% | 1.36% | −0.38 | −7.91% | 229 | 45.9% | 48.5% |
| 2016–2025 | −0.65% | 1.54% | −0.42 | −6.86% | 232 | 42.2% | 53.9% |

Within our sample we find no difference between the two decades. The strategy lost at almost the same rate in both decades. The second decade is slightly worse, with more stop-losses and a lower hit rate, but the difference is small compared with the variation across cohorts. Figure 3 shows that 26 of the 40 cohorts lost money and that the losses are spread across the whole period, not concentrated in a few episodes. The two worst cohorts, 2019H1 (−3.17%) and 2012H1 (−2.27%), were both dominated by stop-losses (13 of 19 and 12 of 19 trades). Because our sample starts in 2006, we cannot say whether this strategy was profitable earlier and then decayed; we can only say that it did not make money in either half of our sample.

![Figure 3. Excess return of each of the 40 six-month cohorts, after costs.](figures/fig3_cohort_returns.png)

### 9.7 Crises: GFC (2008–09) and COVID (2020)

| Window | Days | Excess return (annualised) | Volatility | Sharpe | Max drawdown | Trades | Hit rate | Stop rate |
|---|---|---|---|---|---|---|---|---|
| GFC 2008–2009 | 505 | −0.72% | 1.94% | −0.36 | −3.48% | 51 | 47.1% | 47.1% |
| COVID 2020 | 253 | +0.72% | 1.51% | +0.48 | −1.22% | 27 | 44.4% | 51.9% |
| All other years | 4,273 | −0.65% | 1.38% | −0.47 | −11.23% | 383 | 43.6% | 51.7% |

The strategy lost at about its normal rate during the financial crisis, earned a small positive return in 2020, and lost most of its money in the calmer years. The early 2009 cohort contains both some of the best trades of the whole sample (JPM/C +18.6% and JPM/BAC +15.0% at profit exits) and some of the worst (JPM/C −15.5% and SGP/LLY −14.1% at the stop-loss). Turbulent markets created both opportunity and risk, but no net gain.

This is our indirect answer to the assignment's question about a "shutoff signal". The losses are not concentrated in crises, so a volatility shutoff would not have rescued the strategy. Switching off in 2008–09 and 2020 would have removed one losing and one winning episode and left the −0.65% a year earned in all other years. We deliberately did not build such a filter, because choosing its threshold after seeing these results would be exactly the overfitting our old project suffered from.

### 9.8 Why does the strategy lose?

The evidence points to weak pair selection as a plausible contributor. We cannot establish it as *the* cause: we observe a single history, and other explanations (for example, relationships that genuinely changed during the trading period) would produce similar symptoms.

1. **The screen finds about as many pairs as chance would.** In an average cohort 89.6 candidate pairs are tested and 9.7 qualify. If none of the pairs were cointegrated, our simulations predict that 10.7% of them, or 9.6 pairs, would qualify anyway (Section 6.5). Qualifying pairs exceed this chance level in only 20 of the 40 cohorts (Figure 5). This is an *expected* number of false discoveries under the simulated null. It does not tell us which of the selected pairs are actually false, or exactly how many; it says only that the number of passes is about what pure chance would produce. After correcting for the two test directions and for multiple testing, only 16 of the 389 selected pairs have a Benjamini–Hochberg q-value below 5%.
2. **The selected spreads do not mean-revert out of sample.** This is what we would expect if many selected pairs are false discoveries. More than half of all trades end at the stop-loss, and the stop-losses outweigh the profits from converging spreads (Section 9.3).
3. **Neither costs nor market exposure explain the losses.** The strategy loses before costs as well, and its beta is essentially zero.
4. **Some selected "pairs" are economically unbalanced.** In 46 of the 389 selected pairs, γ is below 0.25, so one stock makes up less than 20% of the position. In 80% of these, stock A *on its own* already looks stationary in the formation window (ADF p < 5%, against 12% for pairs with γ between 0.5 and 1). The test passes because one stock moved sideways, not because the two stocks moved together. These 46 pairs produce 11% of the trades but −6.8 of the −11.6 percentage points of net P&L (59%). Without their five worst trades they still lose 3.1 points. INTC/QCOM in 2017H2 (γ = 0.002) is effectively a 99.8% position in Intel. Large hedge ratios are not a problem: no candidate pair has γ ≥ 4 (`output/post_review/hedge_ratio_buckets.csv`).
5. **In simulations, the screen has little power.** An independent review of our project ran our screen and engine on simulated data, and we reproduced its results. On pairs that are *not* cointegrated, the strategy shows a stop rate (50%), hit rate (43%) and mean trade (−0.36%) close to our actual results (51%, 44% and −0.50%). On truly cointegrated pairs with a 20-day half-life it does clearly better (27% stops, 71% hit rate). With 12 months of data, the selection rule passes such a pair only 23% of the time, against 9% for a non-cointegrated pair. Our results therefore resemble the non-cointegrated case, but these simulations rest on assumed parameters and cannot tell us which of our pairs are real.

We cannot rule out that some selected pairs are genuinely cointegrated. What the data show is that, with 12 months of data on the largest US stocks within a sub-industry, the Engle–Granger screen does not find more pairs than chance would. The exploratory analyses in Sections 10.2 and 10.3 show that neither demanding stronger statistical evidence nor the alternatives suggested by Prof. Conklin changes this picture.

![Figure 5. Pair screening per cohort: candidate pairs, pairs passing the Engle–Granger test (identical to the selected pairs in every cohort, because at most 20 ever qualify), and the number expected to pass by chance alone.](figures/fig5_selection_funnel.png)

## 10. Robustness analysis

This section has four parts that must not be confused. Section 10.1 contains the **pre-specified** robustness variants, fixed in our specification before any backtest. Section 10.2 contains a multiple-testing sensitivity designed before the real-data run. Sections 10.3 and 10.4 contain **post-baseline exploratory** experiments, designed after we had seen the results (10.4 after an independent review). None of them replaces the headline.

### 10.1 Pre-specified robustness variants

We change **one** design choice at a time and keep everything else identical, including costs, thresholds and the 2006–2025 evaluation window. These runs are reported once; they are not used to choose a better strategy.

| # | Variant | Single change | Avg candidates | Avg selected | Trades | Slot use | Hit rate | Stop rate | Excess CAGR | Vol | Sharpe | MaxDD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Headline | — | 89.6 | 9.7 | 461 | 14.0% | 44.0% | 51.2% | −0.59% | 1.45% | −0.40 | −13.5% |
| 2 | GICS industry | group by 6-digit code | 134.6 | 13.8 | 674 | 20.5% | 45.4% | 50.7% | −0.53% | 2.13% | −0.24 | −16.1% |
| 3 | GICS industry group | 4-digit code | 280.9 | 19.8 | 964 | 27.9% | 44.4% | 49.9% | −0.43% | 2.63% | −0.15 | −14.4% |
| 4 | GICS sector | 2-digit code (assignment's wording) | 624.2 | 20.0 | 1,059 | 29.2% | 44.5% | 50.0% | −0.12% | 3.39% | −0.02 | −19.0% |
| 5 | 24-month formation | longer estimation window | 89.7 | 9.3 | 373 | 15.2% | 41.8% | 35.7% | −0.37% | 1.73% | −0.21 | −11.0% |
| 6 | Quarterly reselection | 80 three-month cohorts | 90.1 | 9.5 | 660 | 14.3% | 42.0% | 39.7% | −0.62% | 1.58% | −0.38 | −16.3% |
| 7 | RLF distance ranking | rank qualifying pairs by SSD instead of p | 89.6 | 9.7 | 461 | 14.0% | 44.0% | 51.2% | −0.59% | 1.45% | −0.40 | −13.5% |

No variant earns a positive excess return. Sharpe ratios range from −0.40 to −0.02.

- **Grouping level (rows 2–4).** Broader groups give more candidate pairs, fill more of the 20 slots and roughly double slot utilisation. The loss shrinks from −0.59% to −0.12% a year, but it never turns into a gain, and the maximum drawdown grows. We do not read row 4 as evidence that sector-level pairs work. It was fixed in advance as a robustness check, and its Sharpe ratio is still negative. Moreover, with about 624 candidates our simulated null *expects* about 67 pairs per cohort to pass by chance, more than the 20 available slots. This is an expected number under the null, not a count of actual false discoveries, which we cannot identify pair by pair.
- **24-month formation (row 5).** This variant has fewer stop-losses (35.7% of trades against 51.2%) and a smaller loss (−0.37% a year). A longer window may estimate the relationships a little more reliably, but the result is still negative.
- **Quarterly reselection (row 6).** This variant trades more often with the same outcome as the headline (−0.62% a year).
- **Distance ranking (row 7).** This row is identical to the headline by construction. Ranking only decides which pairs are traded when more than 20 qualify, and at the sub-industry level at most 20 ever qualify (exactly 20 in 2010H1 and 2015H1). We confirmed this directly: no cohort has more than 20 qualifying pairs (`output/pair_selection_diagnostics.csv`).

### 10.2 Multiple-testing sensitivity (exploratory, designed before the real-data run)

These rows are separate from the locked table (`output/exploratory_multiple_testing.csv`) and are not alternative headline results.

| # | Variant | Change | Avg selected | Trades | Hit rate | Stop rate | Excess CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Headline | — | 9.7 | 461 | 44.0% | 51.2% | −0.59% | −0.40 | −13.5% |
| E1 | BH-FDR | qualify only if BH q < 5% on $2\min(p_{ij},p_{ji})$ | 0.4 | 17 | 29.4% | 64.7% | −0.04% | −0.21 | −1.1% |
| E2 | Stricter p | qualify only if $\min(p_{ij},p_{ji}) < 1\%$ | 2.8 | 144 | 45.1% | 50.7% | −0.12% | −0.12 | −7.5% |

Demanding stronger statistical evidence mainly reduces the number of trades, and with it the size of the losses. It does not improve the quality of the trades. Under E2 the hit rate (45.1%) and the stop rate (50.7%) are almost the same as in the headline. E1 trades too rarely (17 trades in 20 years) to support any conclusion.

### 10.3 Post-baseline exploratory experiments: Prof. Conklin's suggestions

After seeing the baseline results, we returned to the advice Prof. Conklin gave in our first meeting. He named an exponentially weighted average or a 90-day window as ways to estimate the spread's standard deviation ("you just got to pick a method"), described the entry threshold (1 to 3 sd) as an arbitrary trade-off to be fixed rather than changed over time, and noted that our proposal already identified pairs by "sector alignment, size alignment". We also wanted to know what stopped-out spreads do after the exit. Each experiment changes one thing relative to the headline, is run once, and is **not** a candidate for a new headline. The details are in the supplementary document `report/exploratory_analysis.md` (code `exploratory.py`, results `output/exploratory/`).

**Assumptions.** The *rolling* sd is the sample standard deviation of the last 90 daily spread values, measured around their own 90-day mean. The *EWMA* sd uses the RiskMetrics daily decay factor λ = 0.94, which gives a half-life of about 11 trading days; the meeting named no value, so we used the standard one. Both use data up to each day's close only, and trades are still executed the next day. The hedge ratio γ, the intercept c and the 2-sd entry rule are unchanged. "Size gap" is |ln(cap_A / cap_B)| on the ranking date. "Half-life" comes from an AR(1) regression on the formation spread. For these two characteristics we split each cohort's qualifying pairs at the median and trade the two halves separately.

| Change (one at a time) | Excess CAGR | Sharpe | Vol | MaxDD | Trades | Hit rate | Stop rate | Capital use |
|---|---|---|---|---|---|---|---|---|
| **Headline (locked)** | **−0.59%** | **−0.40** | **1.45%** | **−13.5%** | **461** | **44.0%** | **51.2%** | **14.0%** |
| Rolling 90-day sd | −0.33% | −0.15 | 2.00% | −11.4% | 553 | 52.8% | 35.3% | 22.7% |
| EWMA sd (λ = 0.94) | −1.01% | −0.50 | 1.98% | −19.2% | 589 | 47.9% | 47.4% | 19.6% |
| Entry 1.0 sd | −1.01% | −0.53 | 1.88% | −22.4% | 748 | 57.1% | 31.7% | 22.4% |
| Entry 1.5 sd | −0.90% | −0.53 | 1.68% | −18.3% | 567 | 48.9% | 41.6% | 18.0% |
| Entry 2.5 sd | −0.22% | −0.18 | 1.19% | −8.0% | 388 | 39.4% | 60.1% | 10.0% |
| Entry 3.0 sd | −0.24% | −0.25 | 0.95% | −6.1% | 323 | 34.4% | 70.6% | 6.6% |
| Top 200 universe | −0.69% | −0.28 | 2.36% | −21.2% | 945 | 44.0% | 50.9% | 28.9% |
| All eligible S&P 500 | −0.85% | −0.33 | 2.51% | −20.0% | 985 | 43.2% | 51.9% | 26.6% |
| Similar-size half of pairs | −0.32% | −0.32 | 1.01% | −7.5% | 236 | 44.1% | 50.8% | 7.7% |
| Dissimilar-size half | −0.27% | −0.28 | 0.93% | −9.0% | 225 | 44.0% | 51.6% | 6.3% |
| Fast-reversion half (short half-life) | −0.29% | −0.26 | 1.07% | −9.1% | 252 | 44.4% | 53.6% | 6.9% |
| Slow-reversion half | −0.30% | −0.33 | 0.89% | −8.5% | 209 | 43.5% | 48.3% | 7.1% |
| No stop-loss (counterfactual only) | −0.42% | −0.15 | 2.56% | −13.1% | 495 | 56.8% | 0.0% | 30.3% |

*Each "half" portfolio trades about half of the headline's pairs, so the two halves should be compared with each other rather than with the headline.*

What we learn:

- **Volatility estimate.** The two alternatives move the result in opposite directions. The rolling sd loses less (−0.33% a year), while the EWMA sd loses more (−1.01%). Neither restores profitability. This does not mean the volatility estimate is irrelevant: it changes the Sharpe ratio noticeably, mostly by changing how often spreads reach the stop-loss. It is simply not what makes our strategy unprofitable.
- **Static entry thresholds.** Prof. Conklin expected a trade-off: a low threshold gives many but poorer trades, a high one few trades of "higher alpha". We see the first part (fewer trades at higher thresholds) but not the second: the hit rate falls and the stop rate rises as the threshold widens. We kept each threshold fixed over time, as he advised. None is profitable, and the wider thresholds lose less mainly because less capital is at work.
- **Why a higher win rate is not more profit.** The 1-sd entry wins 57% of its trades (more than the "55% of the time" mentioned in the meeting) but loses the most. Profit depends on the size of wins and losses as well as on how often we win. Entering at 1 sd, a winning trade captures only about 1 sd of convergence (from 1 to 0), while a losing trade gives up about 3 sd before the stop at 4. Many small wins are outweighed by fewer large losses.
- **Size alignment and mean-reversion speed.** In our sample we find insufficient evidence that either one predicts returns. Across the 389 selected pairs, neither has a |t| above 0.6 in a regression of pair returns that also controls for the p-value, and the two halves of each split perform almost the same. With so few pairs this is not proof that the two characteristics are useless; we simply cannot detect any value in them.
- **Universe size.** The top-200 and all-S&P 500 universes fill every slot but lose more per year. With about 1,400 candidates per cohort, the simulated null *expects* roughly 150 chance passes, far more than the 20 slots. Again, this is an expected number, not an observed count of false pairs.
- **What stopped spreads do next.** After a stop, only 19% of spreads return to zero within the trading period, even though a median of 77 trading days remain. Keeping the position would have earned about zero on average, with gains and losses equally likely. Removing the stop-loss altogether (a counterfactual only; the locked rule is unchanged) still loses money (−0.42% a year) while using twice as much capital.
- **How much to trust these differences.** The simple t-statistic of a Sharpe ratio over 20 years is about $4.5 \times SR$. It assumes independent daily returns. Our daily returns show little first-order autocorrelation (−0.02), but positions stay open for weeks and volatility clusters, so this t-statistic is only approximate. We also ran 13 exploratory variants. With a Bonferroni correction for 13 comparisons, a variant would need |t| above about 2.9 to count as significant. No variant reaches this, in either direction: the largest is t ≈ −2.4 for the 1-sd entry. So none is reliably better than the headline, and none is reliably profitable.

### 10.4 Post-review exploratory analyses: position balance and a distance-based benchmark

After an independent review of our project, we ran two further experiments. Both are **post-baseline exploratory** analyses: they were designed after seeing the results, they are run once, and neither is a candidate for a new headline. The details, including our assessment of each point in the review, are in `report/post_review_analysis.md` (code `post_review.py`, results `output/post_review/`).

1. **Balanced exposure (D1).** We keep only pairs in which each stock makes up at least 20% of the gross position, i.e. 0.25 ≤ γ ≤ 4. The 20% bound is an illustrative economic constraint (a "pair" should not be almost entirely one stock), not a tuned parameter.
2. **Is the cointegration test better than a simpler rule?** Our earlier SSD robustness row only re-ranked pairs that had already passed the cointegration test, so it is not a real distance-based strategy. We therefore compare two versions:
   - **D2, controlled comparison.** We use the same candidates (same sub-industry, top 100), the same log spread, hedge ratio and trading rules, including the stop-loss, and the same number of pairs per cohort as the baseline. Only the selection changes: we take the pairs with the smallest sum of squared differences (SSD) instead of those that pass the Engle–Granger test.
   - **D3, GGR-style strategy.** We follow Gatev, Goetzmann and Rouwenhorst (2006). Each stock in the top-100 universe is matched with the stock whose normalised total-return price path is closest (smallest SSD) over the 12-month formation period, across all industries. We trade the 20 closest pairs for six months. A position opens when the gap between the two normalised prices exceeds two formation standard deviations and closes when the prices cross, at the end of the period or on a delisting. There is no stop-loss, and a pair may reopen. We keep our one-day execution lag (GGR's "wait one day" variant), 5 bp per leg and our 20-slot accounting.

| Strategy | Excess CAGR | Before costs | Sharpe | Vol | MaxDD | Trades | Hit rate | Stop rate | Capital use | Beta | Costs per year |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **Baseline (locked)** | **−0.59%** | **−0.47%** | **−0.40** | **1.45%** | **−13.5%** | **461** | **44.0%** | **51.2%** | **14.0%** | **−0.00** | **0.12%** |
| D1 Balanced exposure (0.25 ≤ γ ≤ 4) | −0.25% | −0.14% | −0.21 | 1.15% | −7.3% | 409 | 45.5% | 49.1% | 12.4% | −0.00 | 0.10% |
| D2 Smallest-SSD pairs, same rules and count | −0.08% | +0.03% | −0.08 | 0.97% | −6.2% | 457 | 45.1% | 41.4% | 16.1% | −0.00 | 0.11% |
| D3 GGR-style distance strategy | −0.35% | −0.05% | −0.10 | 3.06% | −14.4% | 1,190 | 58.5% | — (no stop) | 68.4% | 0.03 | 0.30% |

What we learn:

- **D1 loses less but is still negative.** This improvement was expected, because we removed exactly the group of pairs that the review had already identified as the main source of losses. D1 is therefore not independent evidence that a balance rule works. It shows that even economically sensible pairs did not make money in our sample.
- **The cointegration test did not pick better pairs than a simple distance rule (D2).** Only 80 of D2's 389 pairs were also chosen by the baseline. Yet D2 loses less (−0.08% a year, +0.03% before costs) and has fewer stop-losses (41% against 51%). Neither strategy's return is reliably different from zero (D2's Sharpe ratio of −0.08 corresponds to t ≈ −0.4), and we did not formally test the difference between them, so we do not claim that distance is better. We can only say that the formal test added no visible value here.
- **The GGR-style strategy roughly breaks even before costs and loses after costs (D3).** It trades far more (1,190 trades, 68% capital use), wins 58% of its trades, and pays about 0.30% a year in costs, which turns a gross −0.05% into a net −0.35%. Only 13% of its pairs come from the same GICS sub-industry. GGR report 0.52% a month on committed capital for 1963–2002 with the one-day wait, before explicit costs. Our version uses a different universe (100 mega-caps rather than all liquid stocks), a later period, constant rather than buy-and-hold leg weights, a single cohort chain and explicit costs, so the two results are not directly comparable. Per \$1 of gross position, as here, D3's net figure corresponds to about −0.7% a year in GGR's \$1-long/\$1-short convention.

**Statistical significance versus economic opportunity.** These analyses separate two questions that are easy to confuse. A pair can pass a 5% cointegration test and still be a poor trade. With 12 months of data, the test passes many pairs whose relationship does not persist, and it also passes "pairs" that are essentially one range-bound stock, so the trade carries mostly single-stock risk. Conversely, a strategy can win most of its trades (58% in D3) and still lose money once a few large losses and transaction costs are counted. An economically exploitable opportunity needs a relationship that persists out of sample, a balanced position, and a profit per trade large enough to cover costs. None of the variants we tested, whether pre-specified or exploratory, delivered all three in our universe and period.

## 11. Limitations and assumptions

We list every shortcut we took deliberately. Prof. Conklin told us that documenting such shortcuts is acceptable ("This is what you would do, but I didn't do that because I didn't have time. By the way, that's totally fair."):

1. **Universe ≠ official S&P 100.** It is the top 100 S&P 500 companies by market cap, because point-in-time S&P 100 membership is not available in our WRDS subscription.
2. **Sub-industry pairing** rather than the sector grouping in our proposal (sector is tested in robustness).
3. **Yahoo excluded in 2006H1–2017H1** for missing historical GICS data rather than patched by hand.
4. **Missing normal-day returns set to 0%** (2 stock-dates inside our universes).
5. **Missing delisting returns**: the price-implied value, otherwise 0% for mergers or −30% (Shumway, 1997). This never fires inside our universes.
6. **On delisting, both legs close the same day.** We do not follow a stock into its acquirer.
7. **Constant leg weights** within a trade. The daily rebalancing this implies is assumed free.
8. **Costs**: a flat 5 bp per leg per trade, no market impact, and no short-borrow fee. Mega-caps are usually cheap to borrow, but our costs are still a simplification, and Do and Faff (2012) show costs matter a lot for this strategy.
9. **Net dollar exposure** when $\gamma \neq 1$: the locked return formula ignores the financing of the net long/short dollar amount; we report the size of this omission as a check (Section 7.5).
10. **One cohort chain** instead of GGR's six overlapping portfolios.
11. **Multiple testing** (Section 6.5): the screen lets through more false pairs than its 5% label suggests.
12. **Licensed data.** The submission cannot include the WRDS files, so our results can only be reproduced with WRDS access.
13. **Out of scope.** News/NLP signals, VIX shutoff filters, leverage and parameter optimisation, all excluded to avoid overfitting.
14. **No position-balance rule.** The locked specification accepts any γ > 0, so some positions are almost entirely in one stock (Section 9.8). A balance constraint is tested only as an exploratory experiment (Section 10.4).

## 12. Conclusion

We set out to test whether a standard cointegration pairs strategy, fixed in advance from the literature, still earns money on the largest US companies when the backtest is free of survivorship and look-ahead bias. Our four questions have clear answers.

1. **Profitability.** It does not. Over 2006–2025 the strategy earns −0.59% a year in excess of T-bills after costs and −0.47% before costs, with a Sharpe ratio of −0.40 and no aggregate market exposure. The loss is borderline significant (t between −1.8 and −2.0 depending on the standard errors), and there is no sign of a positive return. Per dollar actually in a position, the loss is about 4% a year.
2. **Decay.** We cannot test long-run decay, because our sample starts in 2006. Within it, the strategy loses at about the same rate in 2006–2015 (−0.53% a year) and 2016–2025 (−0.65%), and 26 of the 40 cohorts lose money.
3. **Crises.** It lost at its normal rate during the GFC and made a small gain in 2020. The losses come mostly from calm years, so a crisis shutoff would not have helped.
4. **Robustness.** None of the seven pre-specified variants is profitable. Pairing within broader GICS groups or using a 24-month formation window reduces the loss but does not remove it. Distance ranking changes nothing, because at most 20 pairs ever qualify.
5. **Prof. Conklin's suggestions (exploratory, after the baseline).** Rolling (90-day) and exponentially weighted (λ = 0.94) volatility estimates, other static entry thresholds (1 to 3 sd), larger universes and splits by size similarity or mean-reversion speed did not restore profitability. The volatility estimate does change the results, in both directions, so it matters; it is just not the cause of the losses. A higher win rate did not mean higher profit, because the extra wins were small and the losses large. We found insufficient evidence in our sample that size alignment or half-life predicts pair returns. No exploratory variant is significantly different from zero once we allow for 13 comparisons.
6. **Post-review analyses (exploratory).** Requiring each stock to make up at least 20% of the position, choosing pairs by price distance instead of the cointegration test, and a GGR-style distance strategy all lose less than the baseline, but none earns a positive excess return after costs. In our sample, the formal cointegration test did not pick better pairs than a simple distance rule.

Weak pair selection is the most plausible contributor we found, although we cannot prove that it is the cause. In 12 months of data on mega-caps within a sub-industry, the Engle–Granger screen passes about as many pairs as our simulated null expects by pure chance. We cannot say which selected pairs are false discoveries, but their behaviour is consistent with many relationships not persisting: more than half of the trades end at the stop-loss, and after a stop only one spread in five returns to its mean within the period. These are disappointing results, but we believe they are honest ones. The opposite conclusion would have required changing the rules after seeing the data, which is the mistake our first attempt made. The main contribution of the project is a transparent, bias-free backtest in which every number can be traced back to point-in-time data and a rule fixed in advance.

## 13. References

- Benjamini, Y. and Hochberg, Y. (1995). Controlling the false discovery rate: a practical and powerful approach to multiple testing. *Journal of the Royal Statistical Society: Series B*, 57(1), 289–300.
- CRSP / Morningstar (2026). *CRSP US Stock Databases: Metadata Guide for Flat File Format 2.0 (CIZ)* and *Calculations and Index Methodologies Guide*.
- Do, B. and Faff, R. (2010). Does simple pairs trading still work? *Financial Analysts Journal*, 66(4), 83–95. doi:10.2469/faj.v66.n4.1
- Do, B. and Faff, R. (2012). Are pairs trading profits robust to trading costs? *Journal of Financial Research*, 35(2), 261–287. doi:10.1111/j.1475-6803.2012.01317.x
- Engle, R. F. and Granger, C. W. J. (1987). Co-integration and error correction: representation, estimation, and testing. *Econometrica*, 55(2), 251–276.
- Gatev, E., Goetzmann, W. N. and Rouwenhorst, K. G. (2006). Pairs trading: performance of a relative-value arbitrage rule. *Review of Financial Studies*, 19(3), 797–827.
- Krauss, C. (2017). Statistical arbitrage pairs trading strategies: review and outlook. *Journal of Economic Surveys*, 31(2), 513–545.
- MacKinnon, J. G. (2010). Critical values for cointegration tests. Queen's Economics Department Working Paper No. 1227.
- Rad, H., Low, R. K. Y. and Faff, R. (2016). The profitability of pairs trading strategies: distance, cointegration and copula methods. *Quantitative Finance*, 16(10), 1541–1558. doi:10.1080/14697688.2016.1164337
- Schwarz, P., Walter, D. and Weiss, P. (2026). Rewriting CRSP's history. *Journal of Financial and Quantitative Analysis*, forthcoming.
- Shumway, T. (1997). The delisting bias in CRSP data. *Journal of Finance*, 52(1), 327–340.
- Vidyamurthy, G. (2004). *Pairs Trading: Quantitative Methods and Analysis*. Wiley.

## Appendix: use of AI tools

We used AI coding assistants (Claude Code) to research data conventions, write and test the pipeline code, and draft parts of this report. Every design decision was fixed in our specification before any backtest. Every piece of code is covered by tests whose expected values we can verify by hand, and every number in this report is produced by our code. Details are in `ai_log/AI_USAGE.md`.
