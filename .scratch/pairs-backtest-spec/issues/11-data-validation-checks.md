# Data validation checks

Type: grilling
Status: resolved
Assignee: Kevin (claimed 2026-12-08)
Blocked by: 05, 06, 12

## Question

Prof. Conklin stressed testing AI-written data code. Which checks, run on the built panel from [Universe and data recipe](05-universe-and-data-recipe.md), prove it's right, and which ones fail the build rather than just warn?

Candidates to decide on:
- Universe size per ranking date (100 companies) and drop counts per eligibility filter (IPOs/spin-offs and known unlinked securities only; beyond a handful = bug).
- No duplicate `(date, permno)`, and one security per company per ranking date.
- Count of 0%-filled normal-day returns (expect ≈ 0 in large caps), and the list of delisting-return fills (verifying `DlyDelFlg='Y'` rows survive CCM/GICS left joins and use `abs(DlyPrc)`).
- Known events present with sane values: Lehman 2008-09-18 ≈ −60%, Anheuser-Busch 2008-11-18 ≈ +2%, SVB / Signature 2023-03-13 ≈ −99%.
- GICS: every universe member has a sub-industry (`gsubind`) and higher GICS levels on every date, and the 2016 Real Estate and 2018 Communication Services moves show up.
- Spot-check a few `tr_index` series against an independent price source (which one, given WRDS-only?).

## Answer

Resolved by grilling and verified live on `data/processed/panel_2005_2025.parquet`, 2026-12-08.

- **Panel scope.** Keep all S&P 500 securities touching 2005–2025 in `data/processed/panel_2005_2025.parquet` (**3,778,445 rows**, **985 securities**, 46.5 MB, built locally from `data/raw/` with `in_universe` marking each period's 100 active universe securities). Structural, delisting, and known-event assertions run across the entire table (so `SVB` and `Signature Bank` exercise the NULL-delisting-price rule on real data even though neither entered the top-100 universe), while strict completeness checks (no missing GICS, no halt gaps) apply during active `[form_start, trade_end]` universe windows and open trades (avoiding false alarms on multi-year post-exit OTC halt runs like `WM` 2008–2015 or `WFT` 2015–2021, and `BHGE`'s 5-day 2017 merger `gvkey` handoff).
- **Five hard-fail build assertions (stop immediately if any fail):**
  1. **Clean shape:** All 40 semi-annual periods have **exactly 100 companies**, **1 security per company**, **0 duplicate `(date, permno)` rows**, and **0 NULL `ret` or `tr_index` values**.
  2. **Tiny eligibility drops:** At every ranking date, **0** companies drop for missing Compustat links (verified: `0`), **≤ 1** drops for missing GICS history (`Yahoo` only; verified: `0..1`), and **≤ 10** drop as recent IPOs/spin-offs (verified: `0..6`).
  3. **No lost delistings + 4 famous sanity checks:** All **344** raw delisting rows (`DlyDelFlg='Y'`) survive the point-in-time joins, and four real-world benchmarks land on target: **Lehman Brothers** (`2008-09-18`, verified **`−60.00%`**), **Anheuser-Busch** cash buyout (`2008-11-18`, verified **`+2.07%`**), **SVB** (`2023-03-13`, verified **`−98.98%`**), and **Signature Bank** (`2023-03-13`, verified **`−99.81%`**).
  4. **Complete industry labels & 3 historical GICS reshuffles:** Zero missing `gsector`/`ggroup`/`gind`/`gsubind` values inside active universe windows, and the **2016 Real Estate** split (`SPG`, `AMT`: `40 → 60`), **2018 Communication Services** creation (`META`, `GOOG`, `NFLX`, `DIS`: `→ 50`), and **2023 Payments** move (`V`, `MA`: `45 → 40`) all appear.
  5. **Active-window missing-return ceiling:** Zero `NT` halt rows and **≤ 10** normal-day `0%` return fills across all active universe windows (verified: **3** stock-period rows in 20 years).
- **Two logged fill lists (printed on every build):**
  1. Every normal-day `0%` return fill inside active universe windows: `ABBV` (`2013-01-02`, `NS` on `2014H1` `form_start`) and `REGN` (`2015-06-09`, `MP` across `2015H2` and `2016H1`).
  2. Every filled delisting return across all 344 delistings: `SIVB` (`2023-03-13`, `0.40 / 39.37 − 1 = −98.98%`) and `SBNY` (`2023-03-13`, `0.13 / 70.00 − 1 = −99.81%`).
- **Independent `tr_index` spot-check (one-time verification, no extra runtime download):** Verified Apple (`AAPL`, `PERMNO 14593`) across all 252 months of 2005–2025 (including 7:1 and 4:1 splits and 53 cash dividends) against Compustat's independent monthly total-return series (`comp.secm.trt1m`, **`r = 0.99999938`**, median absolute monthly diff `0.0001%`) and daily CRSP distribution records (`max abs diff = 5.5e-7`). No extra price tables are pulled or joined at build time.
