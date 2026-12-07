# How CRSP CIZ handles delistings

Type: research
Status: open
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
