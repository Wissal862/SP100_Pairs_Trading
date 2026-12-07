# WRDS access check (ticket 01)

Run 2026-12-07 against live WRDS with the token in `.env`.

## Auth

- `WRDS_TOKEN` is a 40-hex **WRDS REST API token**, not a Postgres password. It is not usable with the `wrds` Python package or a pgpass file (that route needs a WRDS username, password and Duo 2FA; tried 2026-12-07: its S&P 100 history is also today's members only).
- Use it as an HTTP header: `Authorization: Token <WRDS_TOKEN>` against `https://wrds-api.wharton.upenn.edu/data/<schema.table>/`. No Duo prompt. Plain `urllib` works; no extra packages are needed.
- `GET .../data/` lists ~9,900 tables. Every table below returned rows (HTTP 200), so the subscription covers them.

## REST API rules (each one bit us during the check)

1. **Filters are exact-match, and only on fields flagged `filter_field: true`** (see them with `OPTIONS .../<table>/`). Any other query param is **silently ignored**, and you get the whole table back. There are no ranges and no `__gte`.
2. **`count` is wrong.** For `dsf_v2` it is a constant 3531 whatever the filter, and **`next` is computed from it**. So following `next` silently truncates, and `offset` past the first page returns nothing.
3. **What works:** one request per filter value with a big `limit` (AAPL's full 1980–2025 history, 11,355 rows, comes back in one page with `limit=50000` in ~2 s). Assert `len(rows) < limit` to prove nothing was cut.
4. Small tables (`stkdelists` 29.8k, `co_hgic` 46k, `ccmxpf_linktable` 92.7k, `dsp500list_v2` 2.1k) can be pulled whole with no filter. Follow `next`; it works there because the count is right.
5. `comp.idxcst_his`'s `from` column comes back renamed `fromauto_substitution`.

Pull cost for the panel: `dsp500list_v2` has 996 PERMNOs touching 2004–2025. At ~1–4 s per PERMNO via `dsf_v2?permno=…&limit=50000`, that is ≈ 30–60 min, cached once to parquet.

## The four tables

| Need | Table | Result |
|---|---|---|
| Index constituents | `comp.idxcst_his` + `comp.idx_index` | S&P 100 is `gvkeyx = 000664` ("S&P 100-Ltd"). **Not point-in-time:** its 101 rows are today's members, every `thru` is NULL. That gives 38 members on 2005-01-03 and 93 on 2025-12-31. The S&P 500 (`000003`) has the same problem: 503 rows, no `thru`. **Unusable for history.** |
| Fallback membership | `crsp.dsp500list_v2` | **Clean.** `permno, mbrstartdt, mbrenddt` (one index, `indno 1000500`). Members on a date: 500 (2005-01-03), 498 (2008-09-12), 502 (2015-06-30), 503 (2025-12-31). Ends 2025-12-31. |
| Daily stock file | `crsp.dsf_v2` | All the needed columns are present: `permno, permco, dlycaldt, dlyprc, dlyret, dlycap, dlydelflg, dlyretmissflg, ticker` (+ `securitytype`, `sharetype`, `primaryexch`…). Coverage is through 2025-12-31. Filterable: `permno, permco, dlycaldt, hdrcusip, siccd`. |
| Historical GICS | `comp.co_hgic` | `gvkey, gsector, ggroup, gind, gsubind, indfrom, indthru, indtype` (all GICS). `indfrom` starts 1999-06-30, so it covers 2005. Filterable: `gvkey`. |
| CCM link | `crsp.ccmxpf_linktable` | `gvkey, liid, lpermno, lpermco, linkdt, linkenddt, linktype, linkprim, usedflag`. Of the 996 S&P 500 PERMNOs, 993 have an `LU`/`LC` link, and all 993 have a GICS history. |

## Delisting checks (left open by ticket 04)

- **Lehman** (PERMNO 80599): last trade 2008-09-17. A `DlyDelFlg='Y'` row on **2008-09-18** has `DlyRet = −0.600`, `DlyRetMissFlg = NA`. `stkdelists`: `delactiontype GDR`, `delreasontype BKPY`, `delpaymenttype PRCF`, `delret −0.60`. This matches ticket 04's ≈ −60%.
- **Anheuser-Busch, a cash buyout** (PERMNO 59184): the `Y` row on **2008-11-18** has `DlyRet = +0.0207`, which is $70 cash against a last close of $68.58. `stkdelists`: `MER` / `CASH`, `deldivamt 70`.
- **Merger vs. other** comes from `crsp.stkdelists.delactiontype`. The values are `MER` (merger), `GEX` (exchange change), `GDR` (dropped: bankruptcy, failure to meet listing requirements), `GLI` (liquidation), `LOS`. `delpaymenttype` gives the consideration (`CASH`, `STK`, `CST` = cash+stock, `PRCF` = price-based, `UNAV`…).
- **`DlyRetMissFlg` values seen:** `NA` (return present), `NS` (first day, no prior price), `NT`, `MP`, and `DG` (seen on NULL-return delisting rows).
- **NULL delisting returns inside our universe** (S&P 500 PERMNOs, 2005–2025): 2 of 344 delistings. Both are **SVB** (11786) and **Signature Bank** (90090), with `Y` rows on 2023-03-13, `GDR`/`PRCF`, `DlyRetMissFlg = DG`. The `Y` row still carries a price: SVB $0.40 vs. last close $39.37, which is ≈ −99%. Ticket 04's −30% fill would understate this loss. That is for the data-recipe ticket to decide. Every merger delisting in the universe has a return, so the 0% merger fill never fires.
