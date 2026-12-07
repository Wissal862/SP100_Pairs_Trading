# Universe and data recipe

Type: grilling
Status: open
Blocked by: 01, 04

## Question

What is the exact recipe from WRDS tables to one clean daily panel `(date, PERMNO, PERMCO, ticker, sector, tr_index, in_sp100, delisted_flag)`?

Decide:
- Universe source: ticket 01 found Compustat's S&P 100 history unusable (current members only), so it's the **top-100-by-`DlyCap` of CRSP `dsp500list_v2`** fallback. Ranked when: at each 6-month reselection date, at membership-change dates, or annually? Ranked by PERMNO cap or PERMCO (company) cap?
- Joins: membership is already by PERMNO (no CCM needed for it). CCM (`ccmxpf_linktable`, which linktype/linkprim filters, e.g. `LU`/`LC` + `P`/`C`) is only needed for PERMNO → gvkey → `co_hgic` sector. 3 of 996 PERMNOs have no link: drop them or log them?
- Multiple share classes (same PERMCO): keep one, or keep both but never pair them?
- The pull itself: the WRDS REST API (no SQL). Small tables whole; `dsf_v2` one request per PERMNO with `limit=50000`, assert rows < limit (`count`/`next` lie, see [../research/wrds-access.md](../research/wrds-access.md)). Saved to local parquet (git-ignored).
- NULL delisting returns: ticket 04 says −30% for non-mergers, but the only two cases in the universe (SVB, Signature Bank 2023) carry a `Y`-row price implying ≈ −99%. Keep −30% or use the `Y`-row price when present?
- Optional: if a true point-in-time S&P 100 matters, a WRDS username/password (Postgres, Duo) could check whether Compustat's history is complete there. Otherwise accept the fallback (endorsed by Prof. Conklin) and list it as a documented shortcut.
