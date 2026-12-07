# Strategy constants from the literature

Type: research
Status: open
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
