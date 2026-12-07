# Strategy constants from the literature

Type: research
Status: resolved
Blocked by: none

## Question

What values does the pairs-trading literature use (and justify) for each constant below? We fix them up front from these sources rather than tuning them on our backtest.

| Constant | Old project | Need from literature |
|---|---|---|
| Formation window | 2 years | e.g. Gatev, Goetzmann & Rouwenhorst (2006) use 12 months |
| Reselection cadence / trading period | quarterly | GGR use a 6-month trading period; quarterly vs. semi-annual vs. annual |
| Cointegration test & threshold | Engle-Granger, p < 0.05 | confirm EG is standard; which leg is regressed on which (EG is asymmetric) |
| Hedge ratio γ | OLS on prices | OLS on log prices or levels of the total-return index? |
| Spread σ estimate | 30-day rolling | formation-window σ (fixed at entry) vs. rolling vs. EWMA |
| Exit z | 0 (also tried 0.75) | 0 vs. 0.25; what's standard |
| Half-life filter | 5–90 days | is a half-life filter standard? what bounds? |
| Entry z | 2 (fixed by us) | just confirm it's conventional |
| Stop z | 4 (fixed by us) | just confirm it's reasonable |
| Pair ranking / cap | top 15 by p-value | how papers pick top-N pairs (GGR: top 20 by min SSD) |

For each, give the chosen value, the citation, and a one-line justification. Primary sources preferred: GGR 2006, Do & Faff (2010, 2012), Vidyamurthy (2004), Krauss (2017 survey), Rad, Low & Faff (2016) for cointegration vs. distance.

## Answer

| Constant | Value | Main source |
|---|---|---|
| Formation window | 12 months (252 trading days) | GGR 2006 §2; Rad, Low & Faff 2016 §4.1 |
| Reselection / trading period | every 6 months, non-overlapping | GGR 2006 §2 (6-month trading period) |
| Cointegration test | Engle-Granger two-step, MacKinnon p < 0.05; run both orderings, keep the lower p | Engle & Granger 1987; RLF 2016 §4.2.2 |
| Hedge ratio γ | OLS of log A on log B (with intercept) on the total-return index, formation window | Vidyamurthy 2004 (logs); RLF use levels |
| Spread mean and σ | formation-window residual mean and std, fixed (so frozen at entry) | GGR 2006 §2.2; RLF 2016 §4.2.2 |
| Exit z | 0 | GGR (next crossing); RLF ("spread returns to zero") |
| Half-life filter | none | not used in GGR, Do & Faff, RLF |
| Entry z | 2 (confirmed conventional) | GGR, RLF, Do & Faff |
| Stop z | 4 (reasonable; no literature value) | GGR and RLF have no stop, only a period-end close |
| Pair cap | top 20 by lowest EG p-value among same-sector pairs passing; fewer if fewer pass | GGR, RLF, Caldeira & Moura 2013 (N = 20) |

Open points: (a) map.md's "2005–06 first formation window" conflicts with a 12-month window. (b) Ticket 07 should decide on a 6-month max holding period, which matches the literature's implicit time stop, and on executing the day after the signal (GGR's one-day wait). Robustness candidates and full citations: [../research/literature-constants.md](../research/literature-constants.md)
