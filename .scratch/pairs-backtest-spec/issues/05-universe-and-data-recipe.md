# Universe and data recipe

Type: grilling
Status: resolved
Assignee: Kevin (claimed 2026-12-07)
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

## Answer

Resolved by grilling, 2026-12-07.

- **Universe source.** Rechecked live: every index-membership table the REST token reaches (`comp.idxcst_his` (all 24,370 rows), `ciq.ciqindexconstituent` (all 50,058 rows), `comp.wrds_idx_cst_current`) lists only today's members, and none has an end date. ETF Global (OEF holdings) can't be filtered via the API. The real Compustat history probably exists behind the Postgres login. **Rule:** if [Check S&P 100 history via WRDS login](10-check-sp100-history-via-wrds-login.md) finds ~100 members on every test date, the universe = **official S&P 100 members** on the ranking date (gvkey → PERMNO via CCM). Otherwise it's the **100 largest eligible S&P 500 companies** (CRSP `dsp500list_v2`), and "top-100-by-cap ≠ official S&P 100" is a documented shortcut. Boundary churn (ranks ~95–105) is accepted: re-ranking is only every 6 months, and pairs are reselected then anyway.
- **When it's ranked.** At every 6-month reselection, on the **last day of the formation window**, using that day's `DlyCap`.
- **Companies, not share classes.** Rank by company cap (sum of `DlyCap` over the PERMCO's PERMNOs). Each company is represented by its **largest-cap PERMNO** on the ranking date. Share classes can never pair with each other, and no exclusion rule is needed. This applies to the official index too (it holds GOOG and GOOGL).
- **Eligible** on a ranking date: (i) in the index, (ii) already trading on the first day of the formation window (excludes IPOs and spin-offs), (iii) a verified CCM link to a GICS history. Filter first. For the fallback, then take the top 100. With the official index, **no top-up**: the universe can be ~97–100. The build prints drop counts per filter at every ranking date. Anything beyond a few recent IPOs signals a bug.
- **CCM.** `ccmxpf_linktable` with `linktype ∈ {LU, LC}`, `linkprim ∈ {P, C}`, valid on the date (`linkdt ≤ d ≤ linkenddt`, NULL end = active). The 3 unlinked PERMNOs are dropped and logged by name.
- **GICS.** The panel carries point-in-time `gsector, ggroup, gind` from `co_hgic` (valid on each date). [Sector mapping rule](06-sector-mapping-rule.md) picks the level.
- **Missing returns.** A NULL `DlyRet` on a normal day = **0%** (price carried forward), logged. The same rule applies in formation and trading. No average-fill, because it invents movement and leaks future information. A NULL **delisting** return = the `Y`-row price / last close − 1 when the row has a price (SVB ≈ −99%). Only with no price: 0% for mergers (`delactiontype MER`), −30% (Shumway) otherwise. Every fill is logged.
- **Panel:** `(date, permno, permco, ticker, gsector, ggroup, gind, ret, tr_index, in_universe, delisted_flag)`. `ret` = `DlyRet` after the fills. `tr_index = cumprod(1+ret)`. `in_universe` replaces `in_sp100` (it may be the fallback). `delisted_flag` = the `DlyDelFlg='Y'` row.
- **Pull.** WRDS REST API. Small tables (`dsp500list_v2`, `stkdelists`, `co_hgic`, `ccmxpf_linktable`) are pulled whole via `next`. `dsf_v2` is pulled one request per PERMNO with `limit=50000`, asserting `rows < limit`, then trimmed to 2005-01-01…2025-12-31. Cached to git-ignored files under `data/raw/`.
- **Documented shortcuts added:** fallback universe (if used), 0% normal-day fill, −30% no-price delisting fill, 3 unlinked PERMNOs dropped.
