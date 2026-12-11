---
title: "Does Cointegration Pairs Trading Still Work on US Large Caps? A Point-in-Time Backtest, 2006–2025"
subtitle: "Hedge Fund Strategies, NYU — Final Project (DRAFT)"
author: "Kevin Zhang and Wissal Barday"
date: "December 2026"
---

> **Draft status.** Sections 1–8 and 11 are written. Every empirical number in Sections 9–10 is marked **[PENDING REAL DATA]** and will be filled in from `output/` once `python main.py` has been run on the WRDS files. Numbers quoted in Sections 3–5 come from our data audit (December 2026); the pipeline re-checks each of them automatically on every run.

## 1. Introduction and research objective

A pairs trade bets that two similar stocks that have drifted apart will move back together. If Coca-Cola has risen much more than PepsiCo, with no change in their businesses to justify it, we sell Coca-Cola, buy PepsiCo and wait for the gap to close. The idea is old and simple, and Gatev, Goetzmann and Rouwenhorst (2006) famously showed that it earned large excess returns in US stocks from 1962 to 2002. Later work found that these profits shrank sharply after the early 2000s (Do and Faff, 2010).

We investigate whether a standard, literature-based cointegration pairs strategy still earns money on the largest US companies over the last twenty years (2006–2025), once the backtest is built on the right data. We focus less on finding a profitable rule and more on building a backtest we can trust. As Prof. Conklin put it in our first meeting, strategies are easy to make, but if the backtest is bad, no one knows whether the strategy is good.

In practice this means three things:

1. **No survivorship bias.** We trade only stocks that were actually among the largest companies *at the time*, including those that later went bankrupt (Lehman Brothers), were acquired (Anheuser-Busch, Merrill Lynch) or failed (SVB).
2. **No look-ahead bias.** Every decision uses only information available on the day it is made: index membership, industry classification, hedge ratios and trading signals.
3. **No tuning after the fact.** Every strategy constant was fixed from the academic literature *before* we ran a single backtest, and we keep it even if the results are disappointing.

Our first attempt at this project failed on all three counts (Section 5.3). That failure shaped most of the design choices described below.

## 2. Literature review

**Distance and cointegration pairs trading.** Gatev, Goetzmann and Rouwenhorst (2006, "GGR") match stocks by the sum of squared deviations (SSD) between their normalised price paths over a 12-month *formation period*. They then trade the closest 20 pairs over the next 6 months, opening a position when the spread exceeds two historical standard deviations and closing it when prices cross. The cointegration approach (Vidyamurthy, 2004) replaces the distance measure with a statistical test: two non-stationary price series are *cointegrated* if some linear combination of them is stationary, i.e. mean-reverting (Engle and Granger, 1987). Rad, Low and Faff (2016, "RLF") compare distance, cointegration and copula methods on US data from 1962 to 2014 using the same 12-month/6-month design, and report that the cointegration method performs about as well as the distance method. Krauss (2017) surveys this literature.

**Decay of profits.** Do and Faff (2010) extend GGR's sample to June 2009 and confirm that the profits of the simple distance strategy declined. Their attribution suggests that greater market efficiency explains only part of the drop; rising arbitrage risk accounts for up to 70% of it. They also find that the strategy did particularly well in prolonged turbulence, namely the 2000–02 bear market and the 2007–09 financial crisis. Do and Faff (2012) show that after commissions, market impact and short-selling fees, pairs trading remains profitable but at much more modest levels. RLF report that trading opportunities for the distance and cointegration methods fell considerably after 2009. Together these motivate our question of whether the strategy still works, our split of the sample into 2006–2015 and 2016–2025, and our separate look at the GFC and COVID.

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

Prof. Conklin stressed that AI-written data code has to be tested. Our pipeline therefore stops with an error unless all of the following hold (spec §4.2):

1. Exactly 100 companies, one security per company, in each of the 40 universes; no duplicate rows; no missing or infinite returns; no missing trading day for any universe member during its formation and trading windows.
2. At every ranking date, no company is dropped for a missing CRSP–Compustat link, at most one is dropped for missing GICS history (Yahoo, see §5.2), and at most ten as recent IPOs.
3. All 344 delisting rows survive, and the four benchmark events above match to within 5 basis points.
4. The 2016 Real Estate, 2018 Communication Services and 2023 payments GICS reclassifications appear on the right dates.
5. No trading halts and at most 10 zero-filled returns inside active windows.

[PENDING REAL DATA: results table from `output/data_checks/validation_checks.csv`, and the reconciliation of our rebuild with the panel built earlier in the project.]

## 4. Historical investment universe construction

### 4.1 Why not the official S&P 100?

We initially aimed to use the historical constituents of the S&P 100 index. However, every index-membership table available through NYU's WRDS subscription (Compustat and Capital IQ, via both the REST API and the PostgreSQL login) lists only *current* members, with no end dates. Using them would bring back the survivorship bias we are trying to remove. To address this limitation, we use the CRSP S&P 500 membership history, which *is* point-in-time, and take its 100 largest companies on each ranking date. Prof. Conklin agreed this was a reasonable, documented shortcut. Our universe is therefore "the 100 largest S&P 500 companies", which is close to, but not identical with, the S&P 100. The index committee also weighs factors other than size, and our boundary around rank 100 differs slightly.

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

We did not change the locked method after finding this. Instead we report, for each cohort, the number of qualifying pairs against the number expected by chance. Because the smaller of two p-values is not itself a valid p-value, any false-discovery correction must first correct for the two directions. We use the Bonferroni pair p-value $p_{\text{pair}} = \min(1,\ 2\min(p_{ij}, p_{ji}))$, which the same simulations show brings the false-positive rate back to 5–6%. We then apply the Benjamini–Hochberg (1995) procedure within each cohort. We report the resulting q-value of every pair and run two **exploratory** variants that keep the headline screen but demand stronger evidence: (E1) only pairs with q < 5%, and (E2) only pairs with $\min(p_{ij},p_{ji}) < 1\%$. They are saved separately from the locked robustness table and are not alternative headline results. [PENDING REAL DATA: multiple-testing table.]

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

One subtlety. When $\gamma \neq 1$ an open slot is not dollar-neutral: it is net long or short $\text{pos}\cdot(w_A - w_B)$ dollars. If that imbalance is financed at the risk-free rate, the exact excess return of the slot has an extra term $-\text{pos}\cdot(w_A - w_B)\, r_{f,t}$, which our locked formula (spec §6.4) leaves out. We keep the locked formula for the headline and report, as a check, the Sharpe ratio and CAGR with this financing term included. [PENDING REAL DATA: size of the difference.]

Every pair has its own book, even when two pairs share a stock. In the real fund the two positions in the shared stock would simply be netted; keeping them separate changes no returns and makes the bookkeeping impossible to corrupt.

## 8. Walk-forward backtesting framework


The backtest is a chain of 40 self-contained cohorts, labelled 2006H1 to 2025H2. For cohort 2006H1, the formation window is January–December 2005. The universe is ranked and the pairs are selected on 30 December 2005, and trading runs from 3 January to 30 June 2006. The next cohort forms on July 2005–June 2006 and trades in July–December 2006, and so on. Every cohort starts flat and ends flat, so no position, parameter or pair carries over. The 40 trading periods cover every trading day from 3 January 2006 to 31 December 2025 exactly once.

GGR run six overlapping portfolios, each starting one month apart. We run a single chain, which is equivalent to following one of GGR's six traders and keeps the accounting simple.

Our code has four stages, each tested separately: (1) data checks and universe construction; (2) pair screening on formation data only; (3) the trading engine; (4) evaluation. Two accounting identities are checked on every run: trade-level P&L must add up to the portfolio's daily P&L, and the number of portfolio days must equal the number of trading days. Our validation report (`VALIDATION.md`) lists every test and its hand-calculated expected value.

## 9. Empirical results and performance evaluation

> **[PENDING REAL DATA]** — Every number below will come from `output/` after running `python main.py` on the WRDS data. We will not change any rule after seeing these results.

### 9.1 Headline performance (2006–2025)

| Metric | Net of costs | Before costs |
|---|---|---|
| Excess CAGR | [PENDING] | [PENDING] |
| Annualised volatility | [PENDING] | [PENDING] |
| Sharpe ratio | [PENDING] | [PENDING] |
| Maximum drawdown (peak, trough, recovery) | [PENDING] | |
| Longest drawdown (trading days) | [PENDING] | |
| CAGR including T-bill return | [PENDING] | |
| SPY beta / correlation / annual alpha (t-stat) | [PENDING] | |

*Figure 1: growth of \$1 (net, gross, and including T-bills). Figure 2: drawdown.*

### 9.2 Trading activity

Trades, trades per year, average number of selected pairs, slot utilisation, hit rate, mean and median trade return, and mean and median holding period. [PENDING]

### 9.3 Where does the P&L come from? Exit reasons

Profit exits, stop-losses, end-of-period closes and delistings, each with its trade count, hit rate and summed P&L contribution. Together the four rows add up exactly to the portfolio's total P&L. [PENDING] *Figure 4.*

This table answers a specific question: do the steady gains from converging spreads survive the losses on spreads that never converge?

### 9.4 Diversification across the 20 slots

Average slot Sharpe ratio, mean pairwise correlation between slots ($\bar\rho$), and predicted portfolio Sharpe $\overline{SR}\sqrt{20/(1+19\bar\rho)}$ versus the realised one. [PENDING]

### 9.5 Delistings during open trades

[PENDING: table of every trade closed by a delisting, with the CRSP delisting type and its effect on the portfolio.]

### 9.6 Has pairs trading decayed? 2006–2015 vs 2016–2025

[PENDING: sub-period table and Figure 3 (return of each of the 40 cohorts).]

### 9.7 Crises: GFC (2008–09) and COVID (2020)

[PENDING: regime table.] This is our indirect answer to the assignment's question about a "shutoff signal". If the strategy loses mostly in crises, a volatility shutoff might help; if it earns its money in crises (as Do and Faff, 2010, found for turbulent markets), a shutoff would hurt. We deliberately did not build such a filter, because choosing its threshold after seeing the crisis results would be exactly the overfitting our old project suffered from.

## 10. Robustness analysis

We change **one** design choice at a time and keep everything else identical, including costs, thresholds and the 2006–2025 evaluation window. These runs are reported once; they are not used to choose a better strategy.

| # | Variant | Single change | Avg candidates | Avg selected | Trades | Slot use | Hit rate | Stop rate | Excess CAGR | Vol | Sharpe | MaxDD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Headline | — | [P] | | | | | | | | | |
| 2 | GICS industry | group by 6-digit code | [P] | | | | | | | | | |
| 3 | GICS industry group | 4-digit code | [P] | | | | | | | | | |
| 4 | GICS sector | 2-digit code (assignment's wording) | [P] | | | | | | | | | |
| 5 | 24-month formation | longer estimation window | [P] | | | | | | | | | |
| 6 | Quarterly reselection | 80 three-month cohorts | [P] | | | | | | | | | |
| 7 | RLF distance ranking | rank qualifying pairs by SSD instead of p | [P] | | | | | | | | | |


*Exploratory multiple-testing sensitivity (separate from the locked table, `exploratory_multiple_testing.csv`):*

| # | Variant | Change | Avg selected | Trades | Hit rate | Excess CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|---|---|---|
| 1 | Headline | — | [P] | | | | | |
| E1 | BH-FDR | qualify only if BH q < 5% on $2\min(p_{ij},p_{ji})$ | [P] | | | | | |
| E2 | Stricter p | qualify only if $\min(p_{ij},p_{ji}) < 1\%$ | [P] | | | | | |

## 11. Limitations and assumptions

We list every shortcut we took deliberately (Prof. Conklin: *"write down whatever you deliberately don't handle — that's totally fair"*):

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

## 12. Conclusion

[PENDING REAL DATA — to be written after the results.] We will answer: (i) does the locked strategy earn a positive excess return after costs over 2006–2025; (ii) is there evidence of decay between the two decades; (iii) how did it behave in the GFC and COVID; (iv) are the conclusions robust to the grouping level, formation length, reselection frequency and ranking rule. Whatever the answer, the main contribution of the project is a transparent, bias-free backtest whose every number can be traced back to point-in-time data and a pre-committed rule.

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
