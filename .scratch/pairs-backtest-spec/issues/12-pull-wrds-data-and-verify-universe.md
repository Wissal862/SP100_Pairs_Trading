# Pull WRDS data and verify the universe

Type: task
Status: resolved
Assignee: Kevin (claimed 2026-12-08)
Blocked by: 01, 05, 06

## Question

Can we actually download the full 2005–2025 WRDS dataset with our `.env` REST API token (no throttling, truncation, or schema surprises across all ~996 S&P 500 securities), and does the universe recipe from [Universe and data recipe](05-universe-and-data-recipe.md) + [Sector mapping rule](06-sector-mapping-rule.md) produce a clean, sensible 100-company universe across every 6-month ranking date?

Execute and record:
1. Pull and cache the reference tables (`crsp.dsp500list_v2`, `crsp.stkdelists`, `comp.co_hgic`, `crsp.ccmxpf_linktable`) to `data/raw/`.
2. Pull and cache `crsp.dsf_v2` (2005–2025) for every S&P 500 `PERMNO` touching 2005–2025 (`limit=50000` per security, asserting `rows < 50000`), recording pull time, row counts, and any API errors.
3. Build and audit the 40 semi-annual universes (formation windows starting Jan 2005 through Jul 2024, trading Jan 2006 through Dec 2025):
   - Exact drop counts per eligibility filter (trading at formation start, CCM link, GICS history) on every ranking date.
   - Multi-share-class companies (PERMCOs with >1 PERMNO) and which security wins.
   - Spot-check major names across eras (e.g., GE, XOM, MSFT, LEH before Sep 2008, AAPL, META, NVDA) and sub-industry candidate-pair counts per period.
   - Missing-return and delisting-return counts inside the universe.

## Answer

Resolved AFK, 2026-12-08.

- **Full WRDS pull succeeded and is cached in `data/raw/` (git-ignored):** `dsp500list_v2.parquet` (2,084 rows), `stkdelists.parquet` (29,833 rows), `co_hgic.parquet` (46,063 rows), `ccmxpf_linktable.parquet` (92,711 rows), `dsf_v2_sp500_2004_2025.parquet` (**3,973,530 rows**, 84.47 MB, all **996** S&P 500 `PERMNO`s touching 2004–2025, 0 duplicate `(permno, dlycaldt)`, max single-`PERMNO` pull 26,301 < 50,000, ~16 min with 6 workers), plus `universe_40_periods.parquet` (4,000 rows). Includes 2004 so a 24-month formation robustness run needs no new download.
- **Environment trap recorded:** `C:\Python314\python.exe` (`pandas 2.2.3`) segfaults (`0xC0000005`) on `pd.to_datetime()`; use `C:\Users\kzhan\miniconda3\envs\bootcamp_env\python.exe` (Python 3.13.5, `pandas 2.3.2`, `pyarrow 21.0.0`, `scipy`, `statsmodels`).
- **Three universe recipe refinements surfaced and applied in [Universe and data recipe](05-universe-and-data-recipe.md):**
  1. CCM filter widened to `linktype ∈ {LU, LC, LS}`, `linkprim ∈ {P, C, J}`, `usedflag = 1`: rescues **Eaton Corp (`ETN`, `11762`, `$154B`, top-100 in `2023H2..2025H2`)** (`LS` link) and secondary share classes (`GOOG`, `FOX`, `NWS`, `UA`, `DISCK`, `CMCSK`, `J` link), yielding **0 CCM drops across all 40 ranking dates**.
  2. Company cap sums `DlyCap` across all active S&P 500 `PERMNO`s of the `PERMCO` on the ranking date, and eligibility filters run *before* picking a company's largest-cap `PERMNO`: keeps Alphabet in the top 5 via `GOOGL` in `2014H2`–`2015H1` when newly split `GOOG` had larger cap but lacked `form_start` history.
  3. Only **1 company (`YHOO`, `83435`, `gvkey 062634`)** is ever dropped for missing `co_hgic` history (`2006H1..2017H1`, Compustat's 2017 Altaba closed-end-fund overwrite).
- **Universe & return shape across 40 periods (`2006H1..2025H2`):** 100 companies every period (236 distinct `PERMCO`s, 237 `PERMNO`s total; 2008 crisis names `LEH`, `MER`, `WB`, `WM`, `AIG` all present pre-failure). Sub-industry (`gsubind`) produces **65–112 candidate pairs/period** (median **91.5**, with 14–29 isolated stocks). Only 1 mid-window normal-day missing return ever occurs in top-100 windows (`REGN` `2015-06-09`, `MP`), and all 21 mid-trading-period top-100 delistings have non-NULL `DlyRet` (0 delisting imputations fire in the top-100; `SIVB` −98.98% and `SBNY` −99.81% never reached top-100 cap).
- Full audit & numbers: [../research/wrds-pull-and-universe-audit.md](../research/wrds-pull-and-universe-audit.md)
