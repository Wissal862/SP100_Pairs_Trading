# How CRSP CIZ handles delistings

Type: research
Status: resolved
Blocked by: none

## Question

In CRSP's CIZ (Stock Version 2) daily data, how do delistings show up, and can we book a dying leg's final value from `DlyRet` alone?

Confirm from CRSP/WRDS documentation:
1. Is the delisting return folded into `DlyRet` on the last trading day (unlike legacy `dsf` + `dsedelist`)? Which flag marks it (`DlyDelFlg`)?
2. **Cash buyout**: does the delisting return reflect the cash paid?
3. **Stock merger**: does it reflect the value of acquirer shares received? (Our rule: don't follow into the acquirer.)
4. **Bankruptcy / performance delisting** (Lehman 2008): what happens when no post-delisting price exists? Is the return missing (`DlyRetMissFlg`)? What's the standard fill: Shumway (1997) −30%, or −100%?
5. Any double-counting risk if we also pulled legacy delisting tables? (We plan not to.)

Output: the exact rule the backtest uses to value a delisted leg, with doc citations.

## Answer

- CIZ puts the delisting return in `DlyRet` on an extra row with `DlyDelFlg = 'Y'`, dated the trading day after the last trade. It covers cash buyouts, stock-merger consideration and OTC/bankruptcy values alike. Use `dsf_v2.DlyRet` only. Never also compound `stkdelists.DelRet` or `dsedelist`: that double-counts.
- Rule: the pair dies on the leg's first `Y` row (date D). Book that leg's `DlyRet` on D, book the other leg's `DlyRet` on D and close it. Never follow into the acquirer.
- If the `Y`-row return is NULL: fill 0 for merger/exchange delistings and −30% (Shumway 1997) for anything else. Log each fill.
- Trap: date-bounded joins to `stksecurityinfohist` drop the `Y` row. Join on `min(date, securityenddt)`.
- Details, sources and the WRDS checks for ticket 01: [../research/crsp-ciz-delisting.md](../research/crsp-ciz-delisting.md)
