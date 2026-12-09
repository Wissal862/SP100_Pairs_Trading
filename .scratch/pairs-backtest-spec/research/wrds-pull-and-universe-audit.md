# WRDS Full Data Pull and 40-Period Universe Audit (Ticket 12)

Executed 2026-12-08 against live WRDS REST API using `.env` (`WRDS_TOKEN`).

## 1. Cached Raw Files (`data/raw/`, git-ignored)

All tables pulled cleanly with zero HTTP/auth failures, zero throttling blocks, and zero 50,000-row truncations (`max_raw_rows = 26,301` across all 996 `PERMNO` histories; ~16 min total for `dsf_v2` using 6 threads with HTTP keep-alive):

| File | Source Table | Rows | Size | Coverage / Notes |
|---|---|---:|---:|---|
| `dsp500list_v2.parquet` | `crsp.dsp500list_v2` | 2,084 | 32 KB | All historical S&P 500 intervals through `2025-12-31` (996 unique `PERMNO`s touching 2004–2025; 977 touching 2005–2025) |
| `stkdelists.parquet` | `crsp.stkdelists` | 29,833 | 1.10 MB | Full CRSP CIZ delisting metadata (`delactiontype`, `delreasontype`, `delpaymenttype`, `delret`) |
| `co_hgic.parquet` | `comp.co_hgic` | 46,063 | 539 KB | Compustat historical GICS (`indfrom` 1999-06-30 .. `2026-12-07`) |
| `ccmxpf_linktable.parquet` | `crsp.ccmxpf_linktable` | 92,711 | 1.32 MB | Full CRSP/Compustat Merged link table |
| `dsf_v2_sp500_2004_2025.parquet` | `crsp.dsf_v2` | 3,973,530 | 84.47 MB | All 996 S&P 500 `PERMNO`s (`983` `PERMCO`s), `2004-01-02 .. 2025-12-31`, 0 duplicate `(permno, dlycaldt)` rows; includes 2004 so 24-month formation robustness needs no extra pull |
| `universe_40_periods.parquet` | Derived from above | 4,000 | ~110 KB | Exact 40 semi-annual 100-company universes (`2006H1 .. 2025H2`), ranks, `PERMNO`/`PERMCO`/`gvkey`, GICS levels, and window boundaries |

## 2. Python Environment Trap Discovered

- The machine's default `C:\Python314\python.exe` (Python 3.14.6 + `pandas 2.2.3` + `numpy 2.4.4`) crashes with a Windows Access Violation (`0xC0000005`) on `pd.to_datetime()`.
- Use `C:\Users\kzhan\miniconda3\envs\bootcamp_env\python.exe` (Python 3.13.5 + `pandas 2.3.2` + `numpy 2.2.6` + `pyarrow 21.0.0` + `scipy` + `statsmodels` + `requests`), which passes all operations cleanly.

## 3. Three Recipe Refinements Found on Real Data

1. **CCM link filter (`linktype ∈ {LU, LC, LS}`, `linkprim ∈ {P, C, J}`, `usedflag = 1`):**
   - Restricting `linktype` to `{LU, LC}` falsely dropped **Eaton Corp plc (`ETN`, `PERMNO 11762`, `$153.7B` peak cap, top-100 in `2023H2..2025H2`)** and **Dayforce (`DAY`/`CDAY`, `17700`)**, which use standard primary security link `linktype = 'LS'`.
   - Restricting `linkprim` to `{P, C}` falsely flagged secondary share classes (`GOOG` `14542`, `CMCSK` `89565`, `NWS` `13964`, `FOX` `18421`, `DISCK` `92778`, `UA` `15980`), which use `linkprim = 'J'` ("Joiner secondary issue of a company").
   - With `linktype ∈ {LU, LC, LS}` and `linkprim ∈ {P, C, J}` (`usedflag = 1`, breaking ties `P > C > J`), **`drop_ccm = 0` across all 40 ranking dates** (the only unlinked S&P 500 `PERMNO` in 2005–2025 is `DVMT` `16267`, Dell tracking stock, which was in the index for a single day `2016-09-07`).
2. **Multi-class eligibility ordering (`GOOG` vs `GOOGL` in `2014H2` / `2015H1`):**
   - Alphabet spun out Class C (`GOOG`, `PERMNO 14542`) in April 2014 with slightly higher `DlyCap` than Class A (`GOOGL`, `PERMNO 90319`). On `2014-06-30` and `2014-12-31`, `GOOG` did not yet exist at `form_start` while `GOOGL` did.
   - Rule confirmed: compute `company_cap` by summing `DlyCap` across all active S&P 500 `PERMNO`s of the `PERMCO` on the ranking date, filter to *eligible* securities first (`dlyprc` present on `form_start`, CCM-linked, `co_hgic`-linked), then represent each company by its largest-cap eligible `PERMNO`. Alphabet stays top-5 continuously (`GOOGL` in `2006H2..2015H1` and `2023H2..2025H2`; `GOOG` in `2015H2..2023H1`). Same handles Under Armour (`UA`/`UAA` in `2016H2`–`2017H1`).
3. **Single `co_hgic` gap (`YHOO`, `PERMNO 83435`, `gvkey 062634`):**
   - Across all 40 ranking dates, `drop_gics` fires on **1 single company**: Yahoo! Inc. (`2006H1..2017H1`, 23 periods). After Yahoo sold its operating business to Verizon in June 2017 and became closed-end fund Altaba Inc., Compustat retained only a `2018-10-01..2019-10-07` row for `062634` in `co_hgic`. Consistent with our "no hand-built data patches" principle, `YHOO` is dropped by the GICS eligibility filter and recorded as a documented shortcut.

## 4. 40-Period Universe Audit (`2006H1 .. 2025H2`)

- **Trading calendar:** 5,283 CRSP trading days (`2005-01-03 .. 2025-12-31`); 40 semi-annual trading cohorts (`2006H1` formed on Jan–Dec 2005 through `2025H2` formed on Jul 2024–Jun 2025).
- **Universe breadth:** 100 companies on every ranking date; **236 distinct `PERMCO`s** (`237` distinct `PERMNO`s) ever enter the top-100 over the 20 years. Eligible S&P 500 pool per ranking date ranges from **492 to 498 companies** (`0–6` recent IPO/spin-off drops + `0` CCM drops + `0–1` GICS drop).
- **Survivorship check (2008 financial crisis names present pre-failure):**
  - `LEH` (`80599`, Lehman Brothers): in top-100 for 5 periods (`2006H1..2008H1`, peak rank #70; fell below top-100 cap by `2008-06-30`, though open `2008H1` trades could still carry into Sep 2008).
  - `MER` (`52919`, Merrill Lynch): in top-100 for 7 periods (`2006H1..2009H1`), delists mid-period on `2009-01-02` (`+5.81%` stock merger into `BAC`).
  - `WB` (`36469`, Wachovia): in top-100 for 6 periods (`2006H1..2008H2`), through `2008-12-31` (`Y` row `2009-01-02`).
  - `WM` (`81593`, Washington Mutual): in top-100 for 4 periods (`2006H1..2007H2`).
  - `AIG` (`66800`), `C` (`70519`), `BAC` (`59408`), `GS` (`86868`), `MS` (`69032`), `JPM` (`47896`): all present throughout 2006–2008.
- **Candidate pair counts per 100-company universe (min / median / max across 40 periods):**
  - **Sub-industry (`gsubind`, headline):** **65 / 91.5 / 112** candidate pairs (`14` to `29` isolated companies per period, median `21`).
  - **Industry (`gind`):** **105 / 135.5 / 176**.
  - **Industry group (`ggroup`):** **233 / 280.0 / 351**.
  - **Sector (`gsector`):** **540 / 622.5 / 750**.

## 5. Missing Returns & Delistings Inside the Universe

- **Normal-day NULL returns inside active `[form_start .. trade_end]` windows of top-100 members:** only **3 stock-period rows** across 20 years (~1.5M rows):
  1. `ABBV` (`13721`) on `2013-01-02` (`DlyRetMissFlg = 'NS'`, first regular-way trading day on `2014H1`'s `form_start`).
  2. `REGN` (`76614`) on `2015-06-09` (`DlyRetMissFlg = 'MP'`, missing price for 1 day; appears in `2015H2` formation and `2016H1` formation; CRSP compounds the 2-day return onto `2015-06-10`, so `0%` fill on `2015-06-09` keeps `tr_index` exact).
  - Zero `NT` (halt/suspension) placeholder rows occur inside any selected top-100 member's `[form_start .. trade_end]` window.
- **Delistings (`DlyDelFlg = 'Y'`):**
  - 344 `Y` rows across all 996 S&P 500 `PERMNO`s in 2005–2025; only 2 have NULL `DlyRet`: `SIVB` (`11786`, `2023-03-13`, `abs(0.40)/abs(39.37) - 1 = -98.984%`) and `SBNY` (`90090`, `2023-03-13`, `abs(0.13)/abs(70.00) - 1 = -99.814%`). Neither `SIVB` nor `SBNY` ever entered the top-100 by cap.
  - **21 mid-trading-period delistings** occur among top-100 members (e.g., `BUD` `2008-11-18` `+2.07%`, `MER` `2009-01-02` `+5.81%`, `WYE`, `SGP`, `BNI`, `XTO`, `AGN`, `KRFT`, `TWC`, `EMC`, `RAI`, `DOW`, `DD`, `TWX`, `AET`, `FOXA`, `CELG`); **all 21 are `MER` with non-NULL `DlyRet`** (plus `LEH` `-60.0%` on `2008-09-18` if any `2008H1` trade remained open). Zero delisting-return imputations fire inside the top-100 universe.
