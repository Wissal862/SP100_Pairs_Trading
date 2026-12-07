# Universe and data recipe

Type: grilling
Status: open
Blocked by: 01, 04

## Question

What is the exact recipe from WRDS tables to one clean daily panel `(date, PERMNO, PERMCO, ticker, sector, tr_index, in_sp100, delisted_flag)`?

Decide:
- Universe source: S&P 100 point-in-time membership (if ticket 01 found it) or the top-100-of-S&P-500 fallback. Updated at membership-change dates or annually?
- Joins: constituents (gvkey/iid) → CCM link (which linktype/linkprim filters) → PERMNO → CIZ daily.
- Multiple share classes (same PERMCO): keep one, or keep both but never pair them?
- The pull itself: one SQL query per table, saved to local parquet (git-ignored).
