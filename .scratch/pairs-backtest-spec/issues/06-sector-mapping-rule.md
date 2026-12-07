# Sector mapping rule

Type: grilling
Status: resolved
Assignee: Kevin (claimed 2026-12-07)
Blocked by: 01

## Question

Which GICS level defines "same sector" for pair candidates, and as of which date?

- Level: sector (11 groups, more pairs, looser economics) vs. industry group (~25, tighter, fewer pairs) vs. industry. With ~100 stocks, how many candidate pairs does each level give?
- Point-in-time: GICS from `comp.co_hgic` as of the formation date, never today's. (Ticket 01: accessible; `indfrom` starts 1999-06-30; all 993 linked S&P 500 PERMNOs have a history; reached via CCM PERMNO → gvkey.)
- The panel already carries `gsector, ggroup, gind` as of each date ([Universe and data recipe](05-universe-and-data-recipe.md)), so this only picks a column.
- Kevin wants to compare levels: besides the headline level, which other levels go into the end-of-study robustness table ([Evaluation and tear sheet](08-evaluation-and-tear-sheet.md))? They are reported only, never used to choose the headline.
- Handle the 2018 GICS reshuffle (Communication Services created; GOOGL/META/NFLX moved), and the 2016 Real Estate split from Financials.

## Answer

Resolved by grilling, 2026-12-07.

- **Headline level: GICS sub-industry (`gsubind`).** Two companies may pair only if they share a sub-industry. It is the tightest economic link (KO–PEP, XOM–CVX, HD–LOW, V–MA), and it cuts chance cointegrations: ~70–100 candidate pairs from 100 stocks, against ~560–730 at sector level. Cost: ~20 stocks per period have no partner, and fewer than 20 pairs may pass EG. The existing rule (trade fewer if fewer pass) covers that. This departs from the assignment email's "GICS sector"; the proposal says so.
- **As of the ranking date.** GICS is read from `co_hgic` on the last formation day and frozen for the trading period. A reclassification mid-period doesn't touch open trades; it counts at the next reselection.
- **Reshuffles (2016 Real Estate, 2018 Communication Services, 2023 V/MA):** no special rule; point-in-time GICS absorbs them.
- **Robustness table** (reported only, never used to pick): industry (`gind`) first, then industry group (`ggroup`) and sector (`gsector`).
- **Panel:** add `gsubind` to the GICS columns in [Universe and data recipe](05-universe-and-data-recipe.md).
