# Sector mapping rule

Type: grilling
Status: open
Assignee: Kevin (claimed 2026-12-07)
Blocked by: 01

## Question

Which GICS level defines "same sector" for pair candidates, and as of which date?

- Level: sector (11 groups, more pairs, looser economics) vs. industry group (~25, tighter, fewer pairs) vs. industry. With ~100 stocks, how many candidate pairs does each level give?
- Point-in-time: GICS from `comp.co_hgic` as of the formation date, never today's. (Ticket 01: accessible; `indfrom` starts 1999-06-30; all 993 linked S&P 500 PERMNOs have a history; reached via CCM PERMNO → gvkey.)
- The panel already carries `gsector, ggroup, gind` as of each date ([Universe and data recipe](05-universe-and-data-recipe.md)), so this only picks a column.
- Kevin wants to compare levels: besides the headline level, which other levels go into the end-of-study robustness table ([Evaluation and tear sheet](08-evaluation-and-tear-sheet.md))? They are reported only, never used to choose the headline.
- Handle the 2018 GICS reshuffle (Communication Services created; GOOGL/META/NFLX moved), and the 2016 Real Estate split from Financials.
