# Locked Specification: S&P 100 Point-in-Time Pairs-Trading Backtest (2005–2025)

**Status:** Locked pre-implementation specification (all constants fixed from academic literature prior to any backtest run)  
**Sample Window:** Formation starts `2005-01-03`; 40 semi-annual trading **Cohorts** (`2006H1`–`2025H2`, `2006-01-03` through `2025-12-31`, `5,031` trading days)  
**Implementation Stack:** Plain `pandas` / `numpy` / `statsmodels` in `C:\Users\kzhan\miniconda3\envs\bootcamp_env\python.exe`

---

## Ubiquitous Language

Every module, variable name, log table, and tear-sheet label must follow the domain vocabulary defined in `GLOSSARY.md`:

| Term | Exact Definition | Avoid |
|---|---|---|
| **Company** | One issuing corporate entity, identified by its CRSP `PERMCO`. Takes at most one rank in the **Universe** regardless of how many share classes it issues. | firm, stock, name |
| **Universe** | The set of `100` **Companies** from which **Pairs** may be formed for one **Cohort**: the 100 largest **Eligible** S&P 500 companies by market cap, fixed on the last day of the formation period (`rank_date`). | S&P 100 (unless referring to the official index), index, basket |
| **Eligible** | A **Company** (and **Security**) qualified to enter the **Universe** on `rank_date`: active in the CRSP S&P 500 list, already trading on `form_start`, and linked via CCM to a point-in-time Compustat GICS history. | valid, clean |
| **Security** | One tradable share class of a **Company**, identified by its CRSP `PERMNO`. Each **Company** trades through its single largest-cap **Eligible** **Security** on `rank_date`. | ticker, share class, stock |
| **Sub-industry** | The 8-digit GICS sub-industry (`gsubind`) a **Company** belongs to on `rank_date`. Two **Companies** may form a **Pair** only if they share the same **Sub-industry** on `rank_date`. | sector (2-digit GICS), industry (6-digit GICS) |
| **Cohort** | One self-contained cycle of a 12-month formation period (`[form_start .. rank_date]`) followed by a non-overlapping 6-month trading period (`[trade_start .. trade_end]`). **Pairs** are selected on `rank_date`, start flat on `trade_start`, and force-close any still-open trade on `trade_end`. | window, epoch, rebalance period |
| **Pair** | An ordered couple `(A, B)` of same-**Sub-industry** **Securities** passing the bidirectional Engle–Granger screen during formation, tracked in its own independent trading book for one **Cohort**. | couple, combo, ticker pair |
| **Spread** | The formation-fitted log total-return residual `s_t = log(tr_index_{A,t}) - γ · log(tr_index_{B,t}) - c`, standardized by the frozen formation residual standard deviation `σ` into `z_t = s_t / σ`. | ratio, price gap, error |
| **Slot** | One of the `20` fixed equal-capital allocations (`1/20 = 5%` of portfolio capital each) in the portfolio during a **Cohort**, whether occupied by an open trade or sitting idle at `0%` excess return. | bucket, sleeve, slice |

---

## 1. Overview, Spirit & No-Overfitting Contract

### 1.1 Purpose & Engineering Philosophy
This specification defines a clean-room, point-in-time statistical arbitrage backtest on mega-cap US equities from 2005 through 2025. Its purpose is a transparent proof of concept that demonstrates institutional backtesting hygiene:
1. **Zero survivorship bias:** Point-in-time index membership (`crsp.dsp500list_v2`), point-in-time market-cap ranking, and full CRSP CIZ delisting returns (`crsp.dsf_v2` `DlyDelFlg = 'Y'` rows) including 2008 financial-crisis failures and cash/stock M&A buyouts.
2. **Zero look-ahead bias:** Point-in-time Compustat historical GICS (`comp.co_hgic`) frozen on `rank_date`, formation-only cointegration parameters `(γ, c, σ)` frozen for the entire 6-month trading period, and Gatev, Goetzmann & Rouwenhorst (2006) one-day execution lag (signal at `close_t`, fill at `close_{t+1}`).
3. **Simplicity & WRDS delegation:** Where CRSP CIZ already computes total returns (dividends, splits, corporate actions, and delisting consideration in `DlyRet`), use `DlyRet` directly rather than rebuilding corporate-action pipelines. All old code (`Old Project/stat arb proj.ipynb`) is discarded and rewritten from scratch in plain `pandas`.

### 1.2 The No-Overfitting Contract
Every strategy constant — formation length (`12 months`), reselection cadence (`6 months`), cointegration threshold (`p < 0.05`), hedge-ratio estimation (OLS on log total-return index), entry threshold (`|z| ≥ 2`), exit threshold (`z` crosses `0`), stop-loss (`|z| ≥ 4`), maximum active **Pairs** (`20`), execution delay (`1 trading day`), and transaction cost (`5 bps` per leg one-way) — is **locked prior to running any backtest**, sourced from standard pairs-trading literature (Gatev, Goetzmann & Rouwenhorst 2006; Rad, Low & Faff 2016; Engle & Granger 1987; Vidyamurthy 2004).

- No parameter may be altered after inspecting 2006–2025 returns.
- Sensitivity checks are restricted to the **6 single-change robustness variants** pre-specified in Section 7.5. Those variants are executed once at the end of the study for the tear sheet and **never modify the headline specification**.

### 1.3 Explicit Out-of-Scope Exclusions (Lessons from the Old Project Post-Mortem)
An audit of `Old Project/stat arb proj.ipynb` showed that the prior notebook earned approximately the cash rate (`raw Sharpe = 0.02`, `raw CAGR = 3.26%`) despite severe survivorship bias (scraping November 2025 Wikipedia S&P 100 constituents back to 2005 and calling `dropna(axis='columns')` across all 20 years), hindsight GICS mappings, zero commissions in headline runs, and fatal state bugs. To eliminate feature creep, confounded results, and implementation bugs, the following are strictly **out of scope**:

1. **VIX regime filters / volatility shutoffs:** The old project tested multiple ad-hoc VIX cutoffs (`30`, `35`, `35/25` hysteresis) after viewing equity curves. Macro shutoffs add free parameters with no canonical literature constants and prevent testing whether plain cointegration survives market stress (2008 GFC, 2020 COVID), which we evaluate directly via sub-period tables.
2. **NLP / news sentiment overlays:** Orthogonal to testing baseline cointegration pairs trading on point-in-time CRSP/Compustat data; requires external text datasets and adds high overfitting degrees of freedom.
3. **Portfolio leverage (`2x` / `4x`):** Pure scalar multiplication of excess returns that adds zero information to the Sharpe ratio while obscuring unlevered drawdown (`−69.6%` at `4x` in the old notebook) and requiring margin-financing spread assumptions.
4. **Parameter grid search / walk-forward `z`-tuning / half-life bounds / early exits (`0.75`) / time stops (`45d`) / per-sector caps (`max 5`):** Post-hoc tuning in the old project underperformed fixed `|z| ≥ 2.0` out of sample, introduced sign bugs (its `0.75` exit waited until *after* crossing zero), and contradicted its own half-life bounds. Concentration is measured diagnostically via pairwise **Slot** correlation `ρ̄` rather than capped via arbitrary constants.
5. **`backtrader` framework:** `backtrader` tracks positions per underlying ticker (`getposition(d0)`, `order_target_percent(d0, ...)`). Whenever two active **Pairs** shared a **Security** (e.g., `PEP` appeared in 3 pairs simultaneously), one pair's entry or exit corrupted or closed the other pair's leg. Replacing `backtrader` with independent per-**Pair** accounting in plain `pandas` eliminates shared-leg collisions by construction.

---

## 2. Environment & Cached Local Data Inventory

### 2.1 Mandatory Python Environment
- **Required interpreter:** `C:\Users\kzhan\miniconda3\envs\bootcamp_env\python.exe`
  - Verified environment: Python `3.13.5`, `pandas 2.3.2`, `numpy 2.2.6`, `pyarrow 21.0.0`, `scipy`, `statsmodels`, `requests`.
- **Prohibited interpreter:** **NEVER** invoke `C:\Python314\python.exe` (Python `3.14.6` + `pandas 2.2.3` crashes with a Windows Access Violation `0xC0000005` inside `pd.to_datetime()`).

### 2.2 Local Cached Data Inventory (`data/raw/` and `data/processed/`)
All WRDS tables have already been downloaded and verified on disk (git-ignored under `data/`). The backtest and tear sheet run **100% offline** from these cached parquet files without making network calls at runtime.

| Path | WRDS Source | Rows | Size | Purpose |
|---|---|---:|---:|---|
| `data/raw/dsp500list_v2.parquet` | `crsp.dsp500list_v2` | `2,084` | `0.03 MB` | Point-in-time CRSP S&P 500 constituent intervals (`permno`, `mbrstartdt`, `mbrenddt`) through `2025-12-31` (`996` unique `permno`s touching 2004–2025; `985` in 2005–2025 `dsf_v2`). |
| `data/raw/stkdelists.parquet` | `crsp.stkdelists` | `29,833` | `1.08 MB` | CRSP CIZ delisting metadata (`delactiontype`, `delreasontype`, `delpaymenttype`, `delistingdt`, `deldlydt`). Used **only** for delisting classification and fallback type lookup — **never** compounded onto `dlyret`. |
| `data/raw/co_hgic.parquet` | `comp.co_hgic` | `46,063` | `0.53 MB` | Compustat historical GICS intervals (`gvkey`, `indfrom`, `indthru`, `gsector`, `ggroup`, `gind`, `gsubind`) from `1999-06-30`. |
| `data/raw/ccmxpf_linktable.parquet` | `crsp.ccmxpf_linktable` | `92,711` | `1.29 MB` | CRSP/Compustat Merged link history (`gvkey`, `lpermno`, `lpermco`, `linkdt`, `linkenddt`, `linktype`, `linkprim`, `usedflag`). |
| `data/raw/dsf_v2_sp500_2004_2025.parquet` | `crsp.dsf_v2` | `3,973,530` | `84.47 MB` | Daily CRSP CIZ security data (`2004-01-02 .. 2025-12-31`) for all `996` S&P 500 `permno`s touching 2004–2025 (`2004` included so the 24-month formation robustness variant needs no extra download). |
| `data/raw/universe_40_periods.parquet` | Derived from `data/raw/` | `4,000` | `0.11 MB` | Pre-built 40 semi-annual 100-**Company** **Universes** (`2006H1`–`2025H2`, `40 × 100 = 4,000` rows) with cohort boundary timestamps, market caps, CCM `gvkey`, and frozen GICS codes. |
| `data/raw/spy_2004_2025.parquet` | `crsp.dsf_v2` (`permno=84398`) | `5,535` | `0.68 MB` | Daily CRSP CIZ series for SPDR S&P 500 ETF (`SPY`, `2004-01-02 .. 2025-12-31`, `5,031` rows in 2006–2025) for market-beta and correlation diagnostics. |
| `data/raw/ff_factors_daily_2004_2025.parquet` | `ff.factors_daily` | `5,744` | `0.07 MB` | Fama–French daily factors (`2004-01-02 .. 2026-10-30`) providing daily 1-month T-bill rate `rf` for SPY excess returns and the companion collateralized total-return CAGR line. |
| `data/processed/panel_2005_2025.parquet` | Derived from `data/raw/` | `3,778,445` | `46.54 MB` | Clean daily panel (`2005-01-03 .. 2025-12-31`, `5,283` trading days, `985` unique `permno`s) used directly by the headline backtest and GICS/quarterly/RLF robustness runs. |

#### Exact Raw Schema & Dtype Casting Rules for Auxiliary Files
Because WRDS REST JSON responses serialize certain numeric fields as strings, builders reading raw parquet files **must** respect the exact on-disk column names and dtypes below:

1. **`data/raw/dsp500list_v2.parquet`:**
   - `permno` (`int64`), `indno` (`int64`, constant `1000500`), `indfam` (`int64`, `1100500`), `mbrflg` (`object`, `'NORM'`), `mbrstartdt` (`object`, `'YYYY-MM-DD'`), `mbrenddt` (`object`, `'YYYY-MM-DD'`).
2. **`data/raw/ccmxpf_linktable.parquet`:**
   - `gvkey` (`object`, 6-char zero-padded string e.g. `'005047'`), `liid` (`object`), `lpermno` (`float64`, nullable — cast non-null rows to `int64`), `lpermco` (`float64`, nullable), `linkdt` (`object`, `'YYYY-MM-DD'`), `linkenddt` (`object`, `'YYYY-MM-DD'`, nullable where `NaN`/`None` = still active), `linktype` (`object`), `linkprim` (`object`), `usedflag` (`float64`, filter `== 1.0`).
3. **`data/raw/co_hgic.parquet`:**
   - `gvkey` (`object`), `indtype` (`object`, `'GICS'`), `indfrom` (`object`, `'YYYY-MM-DD'`), `indthru` (`object`, `'YYYY-MM-DD'`, nullable where `NaN`/`None` = still active), `gsector` (`object`, 2-char e.g. `'20'`), `ggroup` (`object`, 4-char e.g. `'2010'`), `gind` (`object`, 6-char e.g. `'201010'`), `gsubind` (`object`, 8-char e.g. `'20101010'`).
4. **`data/raw/stkdelists.parquet`:**
   - `permno` (`int64`), `delistingdt` (`object`, `'YYYY-MM-DD'`, last trading date), `deldlydt` (`object`, `'YYYY-MM-DD'`, date of the `DlyDelFlg = 'Y'` row in `dsf_v2`), `delactiontype` (`object`: `'MER'`, `'GEX'`, `'GDR'`, `'GLI'`, `'LOS'`), `delreasontype` (`object`), `delpaymenttype` (`object`), `delstatustype` (`object`), `delretmisstype` (`object`), `delret` (`object`, nullable string — **do not add to `dsf_v2.dlyret`**).
5. **`data/raw/dsf_v2_sp500_2004_2025.parquet`:**
   - `permno` (`int64`), `permco` (`int64`), `dlycaldt` (`object`, `'YYYY-MM-DD'`), `ticker` (`object`, nullable), `securitytype` (`object`), `securitysubtype` (`object`), `sharetype` (`object`), `usincflg` (`object`), `primaryexch` (`object`), `tradingstatusflg` (`object`), `dlyprc` (`float64`, nullable), `dlyprcflg` (`object`), `dlyret` (`float64`, nullable), `dlyretmissflg` (`object`), `dlyretx` (`float64`, nullable), `dlycap` (`float64`, nullable, in `$ thousands`), `dlycapflg` (`object`), `dlydelflg` (`object`, `'N'` or `'Y'`), `dlyvol` (`float64`, nullable), `shrout` (`float64`, nullable).
6. **`data/raw/spy_2004_2025.parquet` (Dtype trap — strings for numeric columns):**
   - `permno` (`int64`, `84398`), `dlycaldt` (`object`, `'YYYY-MM-DD'`), `dlyret` (**`object` string**, e.g. `'-0.000449'` — **must cast `.astype(float)`**, already in decimal daily units).
7. **`data/raw/ff_factors_daily_2004_2025.parquet` (Dtype & unit trap — strings, already decimal):**
   - `date` (`object`, `'YYYY-MM-DD'`), `rf` (**`object` string**, e.g. `'0.00020'` — **must cast `.astype(float)`**; **already in decimal daily units**, e.g. `0.00020` = `2 bps/day` ≈ `5%/yr`, so **never divide by 100**), plus `mktrf`, `smb`, `hml`, `umd` (`object` strings, decimal daily units).

### 2.3 WRDS REST API Re-Pull Rules & Traps (Reference Only)
If `data/raw/` ever needs to be regenerated from scratch using `.env`:
1. **Authentication:** `.env` holds `WRDS_TOKEN=<40-hex-token>`. This is a **WRDS REST API token** (not a PostgreSQL/`wrds`-package password and requires no Duo 2FA). Pass HTTP header `Authorization: Token <WRDS_TOKEN>` to `https://wrds-api.wharton.upenn.edu/data/<schema.table>/?format=json`.
2. **Trap 1 — Exact-match filters only:** Query parameters work **only** as exact equality matches on fields marked `filter_field: true` in `OPTIONS .../data/<schema.table>/`. Range filters (`__gte`, `__lte`) and unwhitelisted parameters are **silently ignored**, returning the unfiltered table.
3. **Trap 2 — Broken `count` and `next` pagination on `crsp.dsf_v2`:** On `crsp.dsf_v2`, the API reports a bogus constant `count = 3531` regardless of filter and computes `next` from it, silently truncating multi-page pulls.
   - **Mandatory workaround:** Pull `crsp.dsf_v2` via **one GET request per `permno`** (`?permno=<P>&limit=50000`), immediately assert `len(results) < 50000` (max across all 996 S&P 500 `permno`s is `26,301`), and trim locally to `dlycaldt >= '2004-01-01'` and `dlycaldt <= '2025-12-31'`.
4. **Small tables:** `crsp.dsp500list_v2`, `crsp.stkdelists`, `comp.co_hgic`, `crsp.ccmxpf_linktable`, and `ff.factors_daily` have accurate `count`/`next` metadata and are pulled whole by following `next` with `limit=10000`.

---

## 3. Universe & Daily Panel Recipe

### 3.1 Why the Top-100 CRSP S&P 500 Universe Is Used
Both the WRDS REST API and direct WRDS PostgreSQL access were tested for historical S&P 100 (`gvkeyx = '000664'`) membership in Compustat (`comp.idxcst_his`, `comp.wrds_idx_cst_current`) and Capital IQ (`ciq.ciqindexconstituent`). In NYU's WRDS subscription, every index-constituent table stores **only current members with `NULL` end dates** (yielding only 38 back-projected S&P 100 members on `2005-01-03`).

Per our locked fallback rule (endorsed by Prof. Conklin and recorded as a documented shortcut in Section 8), the **Universe** for each **Cohort** is the **100 largest Eligible S&P 500 Companies** from CRSP's point-in-time `crsp.dsp500list_v2` table, ranked on `rank_date`.

### 3.2 Trading Calendar & 40 Semi-Annual Cohorts (`2006H1`–`2025H2`)
Let `𝒞` be the sorted list of unique trading dates (`dlycaldt`) in `crsp.dsf_v2` from `2005-01-03` through `2025-12-31` (`|𝒞| = 5,283` trading days; `5,031` trading days in `2006-01-03 .. 2025-12-31`).

There are **40 non-overlapping semi-annual Cohorts**, labeled `YYYYH1` and `YYYYH2` for `YYYY ∈ {2006, ..., 2025}`:
- For `YYYYH1`:
  - `form_start`: first trading day in `𝒞` on or after `(YYYY - 1)-01-01`
  - `rank_date`: last trading day in `𝒞` on or before `(YYYY - 1)-12-31`
  - `trade_start`: first trading day in `𝒞` on or after `YYYY-01-01`
  - `trade_end`: last trading day in `𝒞` on or before `YYYY-06-30`
- For `YYYYH2`:
  - `form_start`: first trading day in `𝒞` on or after `(YYYY - 1)-07-01`
  - `rank_date`: last trading day in `𝒞` on or before `YYYY-06-30`
  - `trade_start`: first trading day in `𝒞` on or after `YYYY-07-01`
  - `trade_end`: last trading day in `𝒞` on or before `YYYY-12-31`

Examples from `data/raw/universe_40_periods.parquet`:
- First **Cohort** (`2006H1`): formation `2005-01-03 .. 2005-12-30`, trading `2006-01-03 .. 2006-06-30`.
- Second **Cohort** (`2006H2`): formation `2005-07-01 .. 2006-06-30`, trading `2006-07-03 .. 2006-12-29`.
- Final **Cohort** (`2025H2`): formation `2024-07-01 .. 2025-06-30`, trading `2025-07-01 .. 2025-12-31`.

### 3.3 Point-in-Time CCM & Historical GICS Joins (Preserving Delisting `'Y'` Rows)
For each `permno` in `dsf_v2`, define `last_trading_dt(permno)` as the maximum `dlycaldt` with `dlydelflg == 'N'`. Because CRSP CIZ places a security's delisting row (`dlydelflg == 'Y'`) on the trading day *after* `last_trading_dt`, any naive date-bounded join on `d` silently drops delisting rows whose link or metadata closed on `last_trading_dt`.

Therefore, for every daily row `(permno, d)`, define the effective lookup date:
$$d_{\text{eff}} = \min\big(d,\ \text{last\_trading\_dt}(\text{permno})\big)$$

1. **CCM `permno → gvkey` point-in-time join (`ccmxpf_linktable.parquet`):**
   - Filter `ccmxpf_linktable` to verified links:
     - `linktype ∈ {'LU', 'LC', 'LS'}`
     - `linkprim ∈ {'P', 'C', 'J'}`
     - `usedflag == 1`
   - Match rows where `lpermno == permno` and `linkdt <= d_eff <= COALESCE(linkenddt, '9999-12-31')`.
   - If multiple links match `(permno, d_eff)`, break ties deterministically by `linkprim` priority `'P' > 'C' > 'J'`, then lowest `gvkey`.
   - *Why `LS` and `J` are required:* Including `LS` retains primary security-specific links such as Eaton Corp (`ETN`, `permno=11762`, top-100 in `2023H2..2025H2`) and Dayforce (`17700`); including `J` retains secondary share classes (`GOOG` `14542`, `FOX`, `NWS`, `UA`, `DISCK`, `CMCSK`), yielding **`0` CCM link drops across all 40 ranking dates**.
2. **Historical GICS `gvkey → (gsector, ggroup, gind, gsubind)` left join (`co_hgic.parquet`):**
   - Filter `co_hgic` to `indtype == 'GICS'`.
   - Left-join via the matched `gvkey` where `indfrom <= d_eff <= COALESCE(indthru, '9999-12-31')` (if multiple rows overlap a boundary date, pick the row with the latest `indfrom`).
   - Across all 40 ranking dates, only **one** CCM-linked S&P 500 **Company** lacks pre-2017 `co_hgic` rows: **Yahoo! Inc.** (`YHOO`, `permno=83435`, `gvkey='062634'`), whose operating GICS history was overwritten in Compustat when Yahoo became closed-end fund Altaba Inc. in 2017. Per our "no hand-built data patches" rule, `YHOO` fails the GICS eligibility check in `2006H1..2017H1`, is logged on each affected `rank_date`, and is listed in Section 8.

### 3.4 Exact Order of Operations for Cohort Universe Selection on `rank_date`
On each **Cohort**'s `rank_date`, construct its 100-**Company** **Universe** in this exact five-step order:

1. **Active S&P 500 pool on `rank_date`:** Select all **Securities** (`permno`s) present in `dsp500list_v2` with `mbrstartdt <= rank_date <= mbrenddt` that have a row in `dsf_v2` on `rank_date` with `dlydelflg == 'N'` and non-NULL `dlycap > 0`.
2. **Total Company market cap (`company_cap`):** Group all active S&P 500 **Securities** from Step 1 by `permco` and compute:
   $$\text{company\_cap}(\text{permco}, \text{rank\_date}) = \sum_{p \in \text{active S\&P 500}(\text{permco})} \text{dlycap}(p, \text{rank\_date})$$
   *(Summing across all active S&P 500 share classes of the `permco` before filtering individual securities ensures multi-class companies like Alphabet are ranked at their true corporate market cap.)*
3. **Security-level Eligibility filter:** Filter the Step 1 **Securities** to those satisfying all three conditions:
   - **Trading at formation start:** the `permno` has a row in `dsf_v2` on `form_start` with `dlydelflg == 'N'` and non-NULL `dlyprc` (excludes mid-formation IPOs, spin-offs, and newly issued share classes).
   - **Verified CCM link:** the `permno` has a valid CCM `gvkey` on `rank_date` under Section 3.3.
   - **Point-in-time GICS history:** the linked `gvkey` has non-NULL `(gsector, ggroup, gind, gsubind)` on `rank_date` under Section 3.3.
   - *Logging requirement:* Print company-level drop counts on every `rank_date` sequentially for (a) missing `form_start` price (`drop_ipo`), (b) missing CCM link (`drop_ccm`), and (c) missing `co_hgic` GICS (`drop_gics`).
4. **One representative Security per Company:** For each **Company** (`permco`) that has at least one **Eligible** **Security** after Step 3, select its **single Eligible Security with the largest `dlycap` on `rank_date`** (break exact ties by lowest `permno`).
   - *Why Step 3 precedes Step 4:* In April 2014 Alphabet issued Class C (`GOOG`, `permno=14542`), which had slightly larger `dlycap` than Class A (`GOOGL`, `permno=90319`) on `2014-06-30` and `2014-12-31` (`2014H2` and `2015H1`), but lacked `form_start` trading history. Filtering to **Eligible** securities before picking the largest-cap security keeps Alphabet continuously in the top 5 via `GOOGL` in `2014H2`–`2015H1` (and via `GOOG` once `GOOG` has 12 months of history in `2015H2`), while guaranteeing two share classes of the same **Company** can never pair with each other.
5. **Top-100 rank cut:** Sort the remaining **Eligible** **Companies** by descending `company_cap` (break exact ties by lowest `permco`) and keep ranks `cap_rank = 1, 2, ..., 100`.

### 3.5 Missing-Return Fill Rules, Delisting Returns & Total-Return Index (`tr_index`)
Build `panel_2005_2025.parquet` across all `985` S&P 500 `permno`s present in `dsf_v2` during `2005-01-03 .. 2025-12-31` using **only** `dsf_v2` daily rows (sorted by `(permno, dlycaldt)`):

1. **Delisting flag:** `delisted_flag = (dlydelflg == 'Y')`. (If a security ever had multiple `'Y'` rows, keep only the first `'Y'` row and discard any rows after it; in our 985-security dataset every delisted security has at most one `'Y'` row, `344` total.)
2. **Normal trading rows (`dlydelflg == 'N'`):**
   - If `dlyret` is non-NULL: `ret = float(dlyret)`.
   - If `dlyret` is NULL: fill **`ret = 0.0`** (carries the total-return index flat with zero invented price movement and zero future-return leakage; applied identically in formation and trading) and log `(date, permno, ticker, dlyretmissflg)`.
3. **Delisting rows (`dlydelflg == 'Y'`):**
   - CRSP CIZ already embeds cash merger payouts, acquirer stock consideration, and post-delisting OTC/bankruptcy recovery into `dlyret` on the `dlydelflg == 'Y'` row. **Never add or compound `stkdelists.delret` on top of `dsf_v2.dlyret`.**
   - If `dlyret` is non-NULL: `ret = float(dlyret)`.
   - If `dlyret` is NULL:
     1. **Price-implied delisting return (primary fallback):** Let `last_close_prc` be the last non-NULL `dlyprc` on a prior `dlydelflg == 'N'` row for that `permno`. If the `'Y'` row carries a non-NULL `dlyprc != 0` and `last_close_prc` exists (`!= 0`), set:
        $$\text{ret} = \frac{|\text{dlyprc}_Y|}{|\text{last\_close\_prc}|} - 1$$
        *(Taking `abs()` is mandatory because CRSP encodes bid-ask midpoints as negative prices. On 2023-03-13 this prices SVB Financial `11786` at `0.40 / 39.37 - 1 = -98.9840%` and Signature Bank `90090` at `0.13 / 70.00 - 1 = -99.8143%`, rather than understating both bank failures at `−30%`.)*
     2. **Code-based delisting fallback (only when `'Y'`-row `dlyprc` is also NULL):** Look up `permno` in `stkdelists.parquet`. If `delactiontype ∈ {'MER', 'GEX'}` (merger or exchange conversion), set `ret = 0.0`; otherwise (performance/bankruptcy/liquidation drop, e.g. `'GDR'`, `'GLI'`, `'LOS'`), set **`ret = -0.30`** (Shumway 1997 NYSE/large-cap convention).
     3. Log every NULL-delisting fill. *(Inside the 40 top-100 **Universes**, `0` delisting imputations fire because all 21 mid-period top-100 delistings carry non-NULL CRSP `dlyret`.)*
4. **Total-return index (`tr_index`):** Within each `permno` sorted ascending by `date` (`2005-01-03 .. 2025-12-31`), compute:
   $$\text{tr\_index}_{k,t} = \prod_{s \le t} (1 + \text{ret}_{k,s})$$
   *(Because `Spread` regressions run in logs with an intercept, any constant base-date scaling factor cancels out of `γ` and shifts only `c`.)*
5. **`in_universe` flag:** Boolean column set to `True` if and only if `date` falls inside `[trade_start .. trade_end]` of the **Cohort** `c` covering `date` (`2006-01-03 .. 2025-12-31`) **and** `permno` is one of the 100 selected **Securities** of **Cohort** `c` in `universe_40_periods.parquet` (`False` on all 2005 rows and for non-selected securities).
6. **Ticker cleanup:** Forward-fill any NULL `ticker` within `permno` (or backward-fill if leading) so `ticker` is non-NULL on every panel row (`PERMNO` remains the sole join/identity key everywhere).

### 3.6 Exact Schemas of Derived Parquet Tables on Disk

#### A. `data/processed/panel_2005_2025.parquet` (`3,778,445` rows, `985` unique `permno`s, `5,283` trading days)
| Column | Pandas Dtype | Nulls | Description |
|---|---|---:|---|
| `date` | `object` (`str`) | `0` | Trading calendar date in ISO `'YYYY-MM-DD'` format (`'2005-01-03'` .. `'2025-12-31'`). |
| `permno` | `int64` | `0` | CRSP **Security** identifier (primary security key). |
| `permco` | `int64` | `0` | CRSP **Company** identifier. |
| `ticker` | `object` (`str`) | `0` | Point-in-time exchange ticker symbol (display only; never used as an ID). |
| `gsector` | `object` (`str`) | `10,408` | 2-digit point-in-time GICS Sector (e.g. `'45'`); `0` nulls inside active **Cohort** intervals. |
| `ggroup` | `object` (`str`) | `10,408` | 4-digit point-in-time GICS Industry Group (e.g. `'4520'`); `0` nulls inside active **Cohort** intervals. |
| `gind` | `object` (`str`) | `10,408` | 6-digit point-in-time GICS Industry (e.g. `'452020'`); `0` nulls inside active **Cohort** intervals. |
| `gsubind` | `object` (`str`) | `10,408` | 8-digit point-in-time GICS **Sub-industry** (e.g. `'45202010'`); `0` nulls inside active **Cohort** intervals. |
| `ret` | `float64` | `0` | Daily total return in decimal units after Section 3.5 fill rules (includes delisting return on `'Y'` row). |
| `tr_index` | `float64` | `0` | Cumulative total-return index `cumprod(1 + ret)` per `permno` starting from its first row in `2005–2025`. |
| `in_universe` | `bool` | `0` | `True` during `[trade_start .. trade_end]` for the 100 selected **Securities** of that **Cohort** (`501,637` `True` rows). |
| `delisted_flag` | `bool` | `0` | `True` on the CRSP `DlyDelFlg == 'Y'` delisting row (`344` `True` rows across the panel). |

#### B. `data/raw/universe_40_periods.parquet` (`4,000` rows = `40` Cohorts × `100` Companies)
| Column | Pandas Dtype | Nulls | Description |
|---|---|---:|---|
| `period_id` | `object` (`str`) | `0` | **Cohort** label `'2006H1'` through `'2025H2'`. |
| `cap_rank` | `int64` | `0` | **Company** market-cap rank `1 .. 100` on `rank_date` (`1` = largest). |
| `permno` | `int64` | `0` | Selected representative **Eligible** **Security** for this **Company** in this **Cohort**. |
| `permco` | `int64` | `0` | CRSP **Company** identifier (`100` distinct `permco`s per `period_id`). |
| `ticker` | `object` (`str`) | `0` | Display ticker of `permno` on `rank_date`. |
| `gvkey` | `object` (`str`) | `0` | Matched Compustat `gvkey` on `rank_date`. |
| `gsector` | `object` (`str`) | `0` | Frozen 2-digit GICS Sector on `rank_date`. |
| `ggroup` | `object` (`str`) | `0` | Frozen 4-digit GICS Industry Group on `rank_date`. |
| `gind` | `object` (`str`) | `0` | Frozen 6-digit GICS Industry on `rank_date`. |
| `gsubind` | `object` (`str`) | `0` | Frozen 8-digit GICS **Sub-industry** on `rank_date` (headline pairing key). |
| `dlycap` | `float64` | `0` | Representative **Security**'s market cap on `rank_date` (`$ thousands`). |
| `company_cap` | `float64` | `0` | Summed `dlycap` across all active S&P 500 securities of `permco` on `rank_date` (`$ thousands`). |
| `form_start` | `datetime64[ns]` | `0` | First trading date of the 12-month formation period (convert via `.dt.strftime('%Y-%m-%d')` when matching `panel.date`). |
| `rank_date` | `datetime64[ns]` | `0` | Final trading date of the 12-month formation period / **Universe** ranking date. |
| `trade_start` | `datetime64[ns]` | `0` | First trading date of the 6-month trading period. |
| `trade_end` | `datetime64[ns]` | `0` | Final trading date of the 6-month trading period. |

---

## 4. Data Validation Checklist

### 4.1 Validation Scope Rule
`panel_2005_2025.parquet` intentionally retains all `985` S&P 500 **Securities** touching 2005–2025 so delisting benchmarks like `SIVB` and `SBNY` are tested on real data even though neither reached top-100 market cap.
- **Full-panel scope (`3,778,445` rows):** Primary-key uniqueness, zero NULL `ret`/`tr_index`, survival of all `344` delisting rows, and the 4 named delisting return benchmarks.
- **Active-Cohort interval scope:** For each of the `4,000` `(period_id, permno)` entries in `universe_40_periods.parquet`, define its active interval `[form_start .. min(trade_end, delist_date)]` (where `delist_date` is its `delisted_flag == True` date if one occurs before `trade_end`). Strict GICS completeness, dense daily calendar coverage, and missing-return ceilings apply on these active intervals (avoiding false alarms on multi-year post-index-exit OTC halt runs such as `WM` 2008–2015 or `WFT` 2015–2021, and `BHGE`'s 5-day July 2017 merger `gvkey` handoff outside top-100 active intervals).

### 4.2 Five Hard-Fail Build Assertions (Raise Exception Immediately on Any Failure)
Every panel build (and a startup validation pass before running the backtest) **must** assert all five checks below:

1. **Clean Shape & Dense Active Histories:**
   - Exactly `40` distinct `period_id`s in `universe_40_periods.parquet`, each containing **exactly `100` distinct `permco`s** and **exactly `100` distinct `permno`s** (`1` **Security** per **Company**).
   - **Zero** duplicate `(date, permno)` rows in `panel_2005_2025.parquet`.
   - **Zero** NULL or `NaN`/`±inf` values in `ret` or `tr_index`, and `tr_index > 0` everywhere (unless `ret == -1.0`).
   - **Zero** missing trading days in `[form_start .. rank_date]` and `[trade_start .. min(trade_end, delist_date)]` for all `4,000` selected `(period_id, permno)` cohort members (verified: `0` missing rows).
2. **Bounded Eligibility Drops on Every `rank_date`:**
   - Across every one of the 40 `rank_date`s:
     - `drop_ccm == 0` (verified: `0` across all 40 periods),
     - `drop_gics <= 1` and any dropped `permno` must be `83435` (`YHOO`; verified: `1` in `2006H1..2017H1`, `0` thereafter),
     - `drop_ipo <= 10` (verified: `0 .. 6` recent IPOs/spin-offs per period).
3. **Zero Lost Delistings & Four Benchmark Event Assertions:**
   - Count of `delisted_flag == True` rows in `panel_2005_2025.parquet` equals the exact count of `dlydelflg == 'Y'` rows in `dsf_v2_sp500_2004_2025.parquet` for `2005–2025` (**`344 == 344`**).
   - Four historical corporate-event returns match within `±0.0005` (`5 bps`):
     - **Lehman Brothers** (`permno=80599`, `date='2008-09-18'`, `delisted_flag=True`): `ret == -0.6000` (`−60.00%` OTC bankruptcy recovery).
     - **Anheuser-Busch** (`permno=59184`, `date='2008-11-18'`, `delisted_flag=True`): `ret ≈ +0.020706` (`+2.07%`, `$70` cash buyout vs. `$68.58` close).
     - **SVB Financial** (`permno=11786`, `date='2023-03-13'`, `delisted_flag=True`): `ret ≈ -0.989840` (`−98.98%`, `0.40 / 39.37 - 1` price-implied fill).
     - **Signature Bank** (`permno=90090`, `date='2023-03-13'`, `delisted_flag=True`): `ret ≈ -0.998143` (`−99.81%`, `0.13 / 70.00 - 1` price-implied fill).
4. **Complete Active-Window GICS & Three Historical GICS Reshuffles:**
   - **Zero** NULL values in `gsector`, `ggroup`, `gind`, or `gsubind` across all active `[form_start .. min(trade_end, delist_date)]` rows of all `4,000` cohort members.
   - Point-in-time `gsector` transitions reflect all three major S&P/MSCI GICS restructurings:
     - **2016 Real Estate split from Financials:** Simon Property Group (`SPG`, `permno=80100`) and American Tower (`AMT`, `permno=85914`) have `gsector == '40'` on `2016-06-30` and `gsector == '60'` on `2016-12-30`.
     - **2018 Communication Services creation:** Meta (`META`, `permno=13407`), Alphabet (`GOOGL`, `permno=90319`), Netflix (`NFLX`, `permno=89393`), and Disney (`DIS`, `permno=26403`) transition to `gsector == '50'` by `2018-12-31` (from `'45'` or `'25'` on `2018-06-29`).
     - **2023 Transaction & Payment Processing move:** Visa (`V`, `permno=92611`) and Mastercard (`MA`, `permno=91233`) have `gsector == '45'` on `2022-12-30` and `gsector == '40'` on `2023-06-30`.
5. **Active-Window Missing-Return & Halt Ceiling:**
   - Across all active `[form_start .. min(trade_end, delist_date)]` rows of all `4,000` cohort members:
     - **Zero** trading-halt placeholder rows (`dlyretmissflg == 'NT'`; verified: `0`),
     - **`≤ 10`** normal-day (`dlydelflg == 'N'`) `0%`-filled NULL-return stock-period rows across the entire 20-year sample (verified: **`3`** stock-period rows total).

### 4.3 Two Mandatory Logged Fill Lists (Printed on Every Panel Build)
1. **Active-window normal-day `0%` return fills:** Print `(period_id, date, permno, ticker, dlyretmissflg)` for every normal-day NULL `dlyret` inside active cohort intervals. Verified exact list (2 unique security-dates, 3 stock-period appearances):
   - `ABBV` (`permno=13721`, `2013-01-02`, `dlyretmissflg='NS'`, first regular-way trading day on `2014H1`'s `form_start`).
   - `REGN` (`permno=76614`, `2015-06-09`, `dlyretmissflg='MP'`, 1-day missing price appearing in `2015H2` and `2016H1` formation periods; CRSP compounds the 2-day move onto `2015-06-10`, so `0%` on `2015-06-09` preserves `tr_index` exactly).
2. **Full-panel delisting return fills:** Print `(date, permno, ticker, delactiontype, fill_method, filled_ret)` for every NULL `dlyret` on a `dlydelflg == 'Y'` row across all `344` delistings. Verified exact list (2 rows total, neither in the top-100 **Universe**):
   - `SIVB` (`permno=11786`, `2023-03-13`, `GDR`, `price_ratio`, `-0.989840`).
   - `SBNY` (`permno=90090`, `2023-03-13`, `GDR`, `price_ratio`, `-0.998143`).

### 4.4 One-Time Independent `tr_index` Verification (Completed — No Runtime Download)
To verify that compounding `dsf_v2.dlyret` accurately captures stock splits and reinvested cash dividends without corporate-action errors, Apple Inc. (`AAPL`, `permno=14593`)'s monthly compounded `tr_index` returns across all `252` months of `2005-01` through `2025-12` (spanning its 7-for-1 split in June 2014, 4-for-1 split in August 2020, and 53 cash dividends) were cross-checked one time against Compustat's independent monthly total-return series (`comp.secm.trt1m`):
- Pearson correlation **`r = 0.99999938`**, median absolute monthly difference **`0.0001%`** (`0.01 bps`), and max daily discrepancy against manual CRSP split/dividend reconstruction **`5.5 × 10⁻⁷`**.
- **Rule:** Do **not** download or join `comp.secm` or CRSP distribution tables at build or runtime.

---

## 5. Pair Candidate Grouping Rule

1. **Headline Grouping Level — 8-Digit GICS Sub-industry (`gsubind`):**
   - In each **Cohort**, two **Securities** `{i, j}` in that **Cohort**'s 100-**Company** **Universe** are candidate partners if and only if they share the exact same 8-digit GICS **Sub-industry** (`gsubind`) in `universe_40_periods.parquet` (read from `comp.co_hgic` on `rank_date`).
   - **Rationale:** Within a 100-company mega-cap universe, 8-digit **Sub-industry** isolates direct economic peers (e.g., `KO`–`PEP` in Soft Drinks, `XOM`–`CVX` in Integrated Oil & Gas, `HD`–`LOW` in Home Improvement Retail, `V`–`MA` in Transaction & Payment Processing) and eliminates spurious cross-industry cointegrations. Empirically across our 40 **Cohorts**, `gsubind` produces **`65` to `112` candidate pairs per Cohort** (median **`91.5`**, with `14` to `29` isolated companies having no sub-industry peer), compared with `540` to `750` (median `622.5`) at 2-digit GICS Sector (`gsector`).
   - **Explicit Disclosure:** Using 8-digit `gsubind` as the headline level departs deliberately from the assignment prompt's broad "same GICS sector" phrasing; 6-digit `gind`, 4-digit `ggroup`, and 2-digit `gsector` are reported side-by-side in the Section 7.5 robustness table.
2. **Frozen on `rank_date`:**
   - A **Cohort**'s `gsubind` assignments are frozen on `rank_date` for the entire 6-month trading period `[trade_start .. trade_end]`.
   - Mid-period GICS reclassifications (including the 2016 Real Estate, 2018 Communication Services, and 2023 Payments restructurings) never terminate or alter open **Cohort** trades; the updated point-in-time `gsubind` takes effect automatically on the next **Cohort**'s `rank_date`.

---

## 6. Complete Trading Strategy Rulebook

### 6.1 Locked Strategy Constants & Literature Sources

| Parameter | Locked Value | Primary Literature Source |
|---|---|---|
| Formation period | `12` calendar months (`~252` trading days) | Gatev, Goetzmann & Rouwenhorst (2006) §2; Rad, Low & Faff (2016) §4.1 |
| Trading period / reselection | `6` calendar months (`~126` trading days), non-overlapping, self-contained | Gatev, Goetzmann & Rouwenhorst (2006) §2; Rad, Low & Faff (2016) §4.1 |
| Candidate grouping | Same 8-digit GICS **Sub-industry** (`gsubind`) on `rank_date` | Do & Faff (2010, 2012) industry-matched pairs refinement |
| Cointegration test | Bidirectional two-step Engle–Granger on `log(tr_index)`, MacKinnon `p < 0.05` & `γ > 0` | Engle & Granger (1987); Rad, Low & Faff (2016) §4.2.2; Caldeira & Moura (2013) |
| Hedge ratio `γ` & intercept `c` | OLS `log(tr_index_A) = c + γ · log(tr_index_B) + e` on formation period, frozen | Vidyamurthy (2004) (log prices); Rad, Low & Faff (2016) §4.2.2 |
| **Spread** scale `σ` | Formation OLS residual sample std `std(e, ddof=1)`, frozen (`μ_e = 0` by OLS) | Gatev, Goetzmann & Rouwenhorst (2006) §2.2; Rad, Low & Faff (2016) §4.2.2 |
| Half-life filter / sub-industry cap | **None** | Gatev, Goetzmann & Rouwenhorst (2006); Rad, Low & Faff (2016) |
| **Pair** ranking & cap (`N_max`) | Top `20` qualifying **Pairs** by lowest EG *p*-value (`M ≤ 20` if fewer pass) | Gatev, Goetzmann & Rouwenhorst (2006); Rad, Low & Faff (2016); Dunis et al. (2010) |
| Entry threshold | `|z_t| ≥ 2.0` (and `< 4.0`, so not already past stop) | Gatev, Goetzmann & Rouwenhorst (2006) §2.2; Rad, Low & Faff (2016) §4.2.2 |
| Convergence profit exit | `z_t` crosses `0.0` (`z_t ≥ 0` from long **Spread**; `z_t ≤ 0` from short **Spread**) | Gatev, Goetzmann & Rouwenhorst (2006) §2.2; Rad, Low & Faff (2016) §4.2.2 |
| Stop-loss & retirement | `|z_t| ≥ 4.0` (`z_t ≤ -4` for long; `z_t ≥ +4` for short); **Pair** retires for rest of **Cohort** | Pre-committed risk backstop (`2×` entry distance; locked pre-test) |
| Maximum holding period | Implicit `6-month` cap via mandatory force-close at `trade_end` | Gatev, Goetzmann & Rouwenhorst (2006) §2.2; Rad, Low & Faff (2016) §4.2.2 |
| Execution timing | 1-day wait: signal at `close_t`, execute at `close_{t+1}` (same-day only on delisting & `trade_end`) | Gatev, Goetzmann & Rouwenhorst (2006) §2.2 & §3.1 ("one-day waiting" rule) |
| Leg weights within an active **Slot** | Fixed gross weights `w_A = 1 / (1 + γ)`, `w_B = γ / (1 + γ)` (`w_A + w_B = 1`) | Rad, Low & Faff (2016) §4.2.2 (`$1` vs `$γ` hedge ratio) |
| Portfolio capital allocation | `20` fixed committed-capital **Slots** (`1/20 = 5%` each; idle **Slots** earn `0%` excess return) | Gatev, Goetzmann & Rouwenhorst (2006) §2.3 ("committed capital") |
| Transaction & borrow costs | Flat `5 bps` (`0.0005`) per leg per one-way trade (`10 bps` round-trip/slot); `0 bps` borrow fee | Institutional mega-cap general-collateral baseline (locked pre-test) |

### 6.2 Cohort Schedule & Self-Contained Lifecycle
1. Iterate sequentially over the 40 **Cohorts** `c ∈ {2006H1, ..., 2025H2}` using `form_start`, `rank_date`, `trade_start`, and `trade_end` from `universe_40_periods.parquet` (converted to `'YYYY-MM-DD'` strings).
2. Every **Cohort** starts **100% flat** on `trade_start` and force-closes any still-open positions at the close of `trade_end`. No positions, orders, or pair parameters ever carry across `trade_end` into the next **Cohort**. Because pairs are non-overlapping across `[trade_start .. trade_end]`, the 40 **Cohorts** partition all `5,031` trading days of `2006-01-03 .. 2025-12-31` cleanly with zero overlap and zero gaps.

### 6.3 Formation-Period Bidirectional Engle–Granger Screen & Top-20 Selection
For a given **Cohort** `c`:
1. **Enumerate unordered candidate pairs:** From the 100 rows of `universe_40_periods.parquet` for `period_id == c`, form all unordered couples `{i, j}` (`permno_i < permno_j`) with `gsubind_i == gsubind_j`.
2. **Extract formation log total-return series:** Let `𝒯_form` be the trading dates in `panel_2005_2025.parquet` satisfying `form_start <= date <= rank_date`. For each security `k` in the **Cohort**'s **Universe**, compute:
   $$y_{k,t} = \ln(\text{tr\_index}_{k,t}), \qquad t \in \mathcal{T}_{\text{form}}$$
3. **Bidirectional two-step Engle–Granger test:** Because the residual-ADF test in finite samples depends on which variable is the dependent leg, test **both** directions for every candidate `{i, j}` using `statsmodels`:
   ```python
   from statsmodels.tsa.stattools import coint

   _, p_ij, _ = coint(y_i, y_j, trend="c", autolag="aic")
   _, p_ji, _ = coint(y_j, y_i, trend="c", autolag="aic")
   ```
   - Select the ordered direction `(A, B)` with the strictly smaller MacKinnon *p*-value:
     - If `p_ij <= p_ji` (note `<=` breaks exact ties deterministically by `permno_i < permno_j`), set `(A, B) = (i, j)` and `p = float(p_ij)`.
     - Else (`p_ji < p_ij`), set `(A, B) = (j, i)` and `p = float(p_ji)`.
4. **Formation OLS regression & frozen parameters:** For the winning ordered direction `(A, B)`, fit ordinary least squares with an intercept over `t ∈ 𝒯_form`:
   $$y_{A,t} = c + \gamma \cdot y_{B,t} + e_t$$
   Concretely:
   - Slope `γ = Cov(y_A, y_B) / Var(y_B)` and intercept `c = mean(y_A) - γ * mean(y_B)` (e.g., `np.polyfit(y_B, y_A, 1)` or `statsmodels.api.OLS(y_A, sm.add_constant(y_B)).fit()`).
   - Residuals `e_t = y_{A,t} - (c + γ · y_{B,t})` (whose sample mean is `0` identically by OLS normal equations).
   - Frozen **Spread** standard deviation:
     $$\sigma = \sqrt{\frac{1}{|\mathcal{T}_{\text{form}}| - 1} \sum_{t \in \mathcal{T}_{\text{form}}} e_t^2} \quad (\text{i.e., } \texttt{np.std(e, ddof=1)})$$
5. **Qualification filter:** Keep `(A, B)` if and only if all three hold:
   $$p < 0.05, \qquad \gamma > 0, \qquad \sigma > 0$$
   *(Do **not** apply any half-life filter or per-sub-industry cap.)*
6. **Top-20 ranking & Slot assignment:**
   - Sort all qualifying **Pairs** in ascending order of `(p, min(permno_A, permno_B), max(permno_A, permno_B))`.
   - Keep the top `M = min(len(qualifying), 20)` **Pairs** and assign the `k`-th ranked **Pair** (`k = 1, ..., M`) permanently to **`Slot k`** for this **Cohort**. If `M < 20`, **`Slot M+1` through `Slot 20`** remain unselected (`r_{slot,k,t} = 0.0` for all `t` in the **Cohort**).
   - Freeze `(permno_A, permno_B, γ, c, σ, w_A, w_B)` for the entire trading period `[trade_start .. trade_end]`, where:
     $$w_A = \frac{1}{1 + \gamma}, \qquad w_B = \frac{\gamma}{1 + \gamma} \qquad (w_A > 0,\ w_B > 0,\ w_A + w_B = 1,\ w_A : w_B = 1 : \gamma)$$

### 6.4 Trading-Period Spread, Per-Pair Independent Book & Daily Execution Loop
Let `𝒯_trade = [t_0, t_1, ..., t_{K-1}]` be the sorted trading dates of **Cohort** `c` in `panel_2005_2025.parquet` (`t_0 = trade_start`, `t_{K-1} = trade_end`, `K ≈ 126`).

Each selected **Pair** `k ∈ {1, ..., M}` runs in its **own completely isolated state machine** (two **Pairs** sharing a `permno` never net positions, share state, or block each other). For **Pair** `(A, B)`:
- On any day `t ∈ 𝒯_trade` where both `A` and `B` have rows in `panel_2005_2025.parquet` and neither leg has `delisted_flag == True`:
  $$s_t = \ln(\text{tr\_index}_{A,t}) - \gamma \cdot \ln(\text{tr\_index}_{B,t}) - c, \qquad z_t = \frac{s_t}{\sigma}$$
- Position state `pos ∈ {-1, 0, +1}`:
  - `pos == +1` (**Long Spread**): long `+w_A` gross notional of Leg `A`, short `-w_B` gross notional of Leg `B`.
  - `pos == -1` (**Short Spread**): short `-w_A` gross notional of Leg `A`, long `+w_B` gross notional of Leg `B`.
  - `pos == 0` (**Flat**): zero exposure (`0.0` daily excess return).
- Transaction cost per one-way trade on a **Slot**: flat `5 bps` (`0.0005`) per leg on dollar notional traded:
  $$\text{cost}_{\text{one-way}} = 0.0005 \cdot w_A + 0.0005 \cdot w_B = 0.0005 \cdot (w_A + w_B) = 0.0005 \quad (\text{10 bps round-trip per Slot})$$

#### Exact Five-Step Daily Loop (Per Selected Pair `k`)
Initialize prior to `t_0` (`trade_start`):
- `pos = 0`
- `pending_order = None` (holds target `pos ∈ {-1, 0, +1}` queued at `t-1` close)
- `pending_reason = None` (holds `'entry'`, `'profit_exit'`, or `'stop_loss'`)
- `pending_retire = False`
- `retired = False`

For each day index `idx ∈ {0, 1, ..., K - 1}` (`t = 𝒯_trade[idx]`):

1. **Step 1 — Book daily gross mark-to-market return from overnight position `pos`:**
   - If `pos != 0`:
     $$r_{\text{slot},k,t} = \text{pos} \cdot \big(w_A \cdot \text{ret}_{A,t} - w_B \cdot \text{ret}_{B,t}\big)$$
     *(Both `ret_{A,t}` and `ret_{B,t}` exist on day `t` because any delisting fires on the leg's `delisted_flag == True` row dated `t`, after which the pair immediately closes and retires in Step 2.)*
   - Else (`pos == 0`):
     $$r_{\text{slot},k,t} = 0.0$$

2. **Step 2 — Same-day Delisting Override (`delisted_flag == True` on either leg on day `t`):**
   - Check whether `delisted_flag_{A,t} == True` or `delisted_flag_{B,t} == True`.
   - If **True**:
     - If `pos != 0`: subtract exit transaction cost `0.0005` from `r_{slot,k,t}` (`r_{slot,k,t} -= 0.0005`), record trade close with `exit_date = t` and `exit_reason = 'delisting'`, and set `pos = 0`. *(Note: Step 1 already booked the delisting leg's CRSP delisting return `ret` on day `t` and the surviving leg's return `ret` on day `t`; we never follow into an acquirer.)*
     - Discard any queued order (`pending_order = None`, `pending_reason = None`, `pending_retire = False`), set `retired = True`, and **continue to `idx + 1`** (skip Steps 3–5; for all subsequent days `t' > t` in this **Cohort**, `pos == 0` and `retired == True`, so `r_{slot,k,t'} = 0.0`).

3. **Step 3 — Fill Queued `t - 1` Order at `close_t` (GGR One-Day Execution Wait):**
   - If `pending_order is not None`:
     - Subtract one-way transaction cost `0.0005` from `r_{slot,k,t}` (`r_{slot,k,t} -= 0.0005`).
     - If `pos == 0` and `pending_order in (-1, +1)`: record trade open with `entry_date = t` (fill date), `direction = pending_order`, and `entry_signal_date = 𝒯_trade[idx - 1]`.
     - If `pos != 0` and `pending_order == 0`: record trade close with `exit_date = t` (fill date) and `exit_reason = pending_reason` (`'profit_exit'` or `'stop_loss'`).
     - Set `pos = pending_order`, `pending_order = None`, `pending_reason = None`.
     - If `pending_retire == True`: set `retired = True` and `pending_retire = False` (permanently retiring this **Pair** for the remainder of the **Cohort** so it cannot re-enter a broken spread).

4. **Step 4 — Same-Day Cohort-End Force-Close (`idx == K - 1`, i.e., `t == trade_end`):**
   - If `idx == K - 1`:
     - If `pos != 0`: subtract exit transaction cost `0.0005` from `r_{slot,k,t}` (`r_{slot,k,t} -= 0.0005`), record trade close with `exit_date = t` and `exit_reason = 'period_end'`, and set `pos = 0`.
     - **Finish Cohort** for this **Pair** (do not run Step 5).

5. **Step 5 — Observe `z_t` at `close_t` to Queue Order for `close_{t+1}` (Runs Only When `idx < K - 1` and `not retired`):**
   - Compute `z_t = (ln(tr_index_{A,t}) - γ · ln(tr_index_{B,t}) - c) / σ`.
   - **If `pos == +1` (currently Long Spread):**
     - If `z_t >= 0.0`: queue `pending_order = 0`, `pending_reason = 'profit_exit'`.
     - Else if `z_t <= -4.0`: queue `pending_order = 0`, `pending_reason = 'stop_loss'`, `pending_retire = True`.
   - **Else if `pos == -1` (currently Short Spread):**
     - If `z_t <= 0.0`: queue `pending_order = 0`, `pending_reason = 'profit_exit'`.
     - Else if `z_t >= +4.0`: queue `pending_order = 0`, `pending_reason = 'stop_loss'`, `pending_retire = True`.
   - **Else (`pos == 0`, currently Flat):**
     - **Minimum 1-day holding guard:** Only allow new entry orders when **`idx <= K - 3`** (i.e., `t < 𝒯_trade[K - 2]`, so filling at `close_{t+1}` leaves at least one mark-to-market holding day `t+2 <= trade_end` rather than filling at `close` of `trade_end` and immediately force-closing on the exact same timestamp for an automatic `-10 bps` round-trip fee).
     - When `idx <= K - 3`:
       - If `-4.0 < z_t <= -2.0`: queue `pending_order = +1`, `pending_reason = 'entry'`.
       - Else if `+2.0 <= z_t < +4.0`: queue `pending_order = -1`, `pending_reason = 'entry'`.

### 6.5 Portfolio Capital Slots & Daily Excess Return Aggregation
On every trading day `t ∈ [2006-01-03 .. 2025-12-31]` (`T = 5,031` days), let `c(t)` be the active **Cohort** containing `t`:
- For `k ∈ {1, ..., M_{c(t)}}`, `r_{slot,k,t}` is given by Section 6.4.
- For unselected **Slots** `k ∈ {M_{c(t)} + 1, ..., 20}`, set `r_{slot,k,t} = 0.0`.
- Daily portfolio self-financing excess return across the `20` committed-capital **Slots** (`5%` each) is:
  $$R_{p,t} = \frac{1}{20} \sum_{k=1}^{20} r_{\text{slot},k,t}$$

*Economic interpretation:* Think of the fund as holding `$1` of Treasury-bill collateral earning `rf_t` and committing `1/20 = $0.05` of gross long-short notional authority to each of the 20 **Slots**. Active **Slots** earn their long-short return net of transaction costs; flat or unselected **Slots** sit in T-bills earning `0%` *excess* return over `rf_t`. Thus `R_{p,t}` is already an **excess return over the risk-free rate** (preventing the old project's flat-3%-cash Sharpe inflation), while total collateralized return on any day `t` is simply `R_{p,t} + rf_t`.

---

## 7. Evaluation & Tear Sheet Specification

### 7.1 Headline Portfolio Metrics & Market-Neutrality Regression
Evaluate across the complete out-of-sample trading calendar `t ∈ [2006-01-03 .. 2025-12-31]` (`T = 5,031` trading days):

1. **Cumulative Excess Equity Curve (`E_t`, base `1.0` prior to `2006-01-03`):**
   $$E_t = \prod_{s \le t} (1 + R_{p,s})$$
2. **Excess Compound Annual Growth Rate (Excess CAGR):**
   $$\text{CAGR}_{\text{ex}} = E_T^{252 / T} - 1$$
3. **Annualized Volatility:**
   $$\sigma_{\text{ann}} = \text{std}(R_{p,t},\ \text{ddof}=1) \cdot \sqrt{252}$$
4. **Annualized Sharpe Ratio (No Double `rf_t` Subtraction):**
   $$\text{SR} = \frac{\text{mean}(R_{p,t})}{\text{std}(R_{p,t},\ \text{ddof}=1)} \cdot \sqrt{252}$$
   *(Because `R_{p,t}` is already a self-financing excess return, **never** subtract `rf_t` from `R_{p,t}`.)*
5. **Maximum Drawdown & Drawdown Dates:**
   $$\text{DD}_t = \frac{E_t}{\max_{s \le t} E_s} - 1, \qquad \text{MaxDD} = \min_{t} \text{DD}_t$$
   Report `MaxDD`, the peak date (`argmax_{s <= t*} E_s`), the trough date (`t* = argmin_t DD_t`), and the recovery date (first `t > t*` with `E_t >= E_{peak}`, or `'Unrecovered as of 2025-12-31'`).
6. **Companion Collateralized Total-Return CAGR (`R_{p,t} + rf_t`):**
   - Join `data/raw/ff_factors_daily_2004_2025.parquet` on `date` (`rf_t = ff['rf'].astype(float)`, already decimal daily units; verified `100%` date match on all `5,031` days).
   - Compute `E_T^{\text{tot}} = \prod_{t=1}^{T} (1 + R_{p,t} + rf_t)` and report:
     $$\text{CAGR}_{\text{tot}} = \big(E_T^{\text{tot}}\big)^{252 / T} - 1$$
   - Report this single companion CAGR line so readers can compare total collateralized return against the old project's "Raw + 3% Cash" line using actual historical T-bill rates (near `0%` in 2009–2015 and 2020–2021; `~4–5%` in 2006–2007 and 2023–2025). All Sharpe ratios remain strictly on `R_{p,t}`.
7. **Market Neutrality (`SPY` Beta, Alpha & Correlation):**
   - Load `data/raw/spy_2004_2025.parquet` (`permno == 84398`), cast `dlyret_SPY = spy['dlyret'].astype(float)`, join on `dlycaldt == date` across `2006-01-03 .. 2025-12-31` (verified `100%` match on all `5,031` days), and form daily SPY excess return:
     $$R_{\text{SPY},t}^{\text{ex}} = \text{dlyret}_{\text{SPY},t} - rf_t$$
   - Fit OLS with intercept:
     $$R_{p,t} = \alpha_{\text{daily}} + \beta_{\text{SPY}} \cdot R_{\text{SPY},t}^{\text{ex}} + u_t$$
   - Report `β_SPY`, annualized alpha `α_ann = 252 · α_daily` (with OLS *t*-statistic), and Pearson correlation `corr(R_{p,t}, R_{SPY,t}^{ex})`.

### 7.2 Trade-Level Accounting, Exit-Reason P&L Decomposition & Tail Attribution
Notice an exact structural property of the Section 6.4 state machine: when an open trade exits on day `t` (in Step 2, Step 3, or Step 4), at earliest a *new* entry signal is observed in Step 5 at `close_t` and fills at `close_{t+1}`. Consequently, **an exit fill and a new entry fill on the same Slot never occur on the same calendar day `t`**, and every non-zero `r_{slot,k,t}` day belongs uniquely to **one** trade `τ` spanning `[t_{\text{entry}}(\tau) .. t_{\text{exit}}(\tau)]` (where `r_{slot,k,t_entry} = -0.0005` is the entry-fill cost, intermediate days carry daily gross returns, and `r_{slot,k,t_exit}` carries the exit-day gross return minus `-0.0005`).

For every closed trade `τ`:
- **Compounded Net Slot Return:**
  $$R_{\text{trade}}(\tau) = \prod_{t = t_{\text{entry}}(\tau)}^{t_{\text{exit}}(\tau)} \big(1 + r_{\text{slot},k,t}\big) - 1$$
- **Additive Portfolio P&L Contribution (exact partition of `Σ_t R_{p,t}`):**
  $$\text{PnL}_{\text{port}}(\tau) = \frac{1}{20} \sum_{t = t_{\text{entry}}(\tau)}^{t_{\text{exit}}(\tau)} r_{\text{slot},k,t} \qquad \left(\text{so } \sum_{\text{all trades } \tau} \text{PnL}_{\text{port}}(\tau) \equiv \sum_{t=1}^{T} R_{p,t}\right)$$
- **Holding Period (trading days):** number of mark-to-market holding days `idx(t_exit) - idx(t_entry)` (`≥ 1`, or `0` only in the hypothetical case a security delisted the very next morning after an entry fill).

Report in the Tear Sheet:
1. **Aggregate Trade Summary:**
   - Total closed trades, average selected **Pairs** per **Cohort** (`M̄`), active **Slot** utilization (`%` of the `20 × 5,031 = 100,620` slot-days with mark-to-market exposure, i.e., `t ∈ (t_entry .. t_exit]`), overall hit rate (`%` of trades with `R_trade(τ) > 0`), mean & median `R_trade(τ)`, and mean & median holding period in trading days.
2. **Exit-Reason Breakdown Table (`4` mutually exclusive reasons):**
   - Rows: (1) `profit_exit` (`z` crosses `0`), (2) `stop_loss` (`|z| ≥ 4`), (3) `period_end` (`trade_end` force-close), (4) `delisting` (`delisted_flag == True`).
   - Columns: trade count, `%` of total trades, hit rate (`%` with `R_trade > 0`), mean `R_trade`, median `R_trade`, and sum of additive portfolio P&L contribution `Σ PnL_port(τ)` (in percentage points of initial capital, summing across the 4 rows to `Σ_t R_{p,t}`). This directly diagnoses whether steady `z = 0` convergence gains are eroded by `|z| ≥ 4` stop-outs or unconverged 6-month closes.
3. **Top 10 Best & Top 10 Worst Individual Trades Table:**
   - Ranked by `R_trade(τ)`, reporting: `period_id`, `Slot k`, `ticker_A / ticker_B` (`permno_A / permno_B`), `gsubind`, `γ`, `entry_date`, `exit_date`, holding days, `exit_reason`, `R_trade(τ)`, and `PnL_port(τ)`.

### 7.3 20-Slot Diversification Check (`SR̄ · √(20 / (1 + 19ρ̄))`)
Because specific stock **Pairs** rotate every 6 months, portfolio diversification is evaluated across the **`N = 20` continuous daily Slot return series** `r_{slot,1,t}, ..., r_{slot,20,t}` (`t = 1, ..., 5,031`), whose equal-weighted average `(1/20) Σ_{k=1}^{20} r_{slot,k,t}` equals `R_{p,t}` identically:

1. **Per-Slot Annualized Sharpe (`SR_k`):** For each `k ∈ {1, ..., 20}`, compute `SR_k = (mean(r_{slot,k}) / std(r_{slot,k}, ddof=1)) * √252` (if `std == 0`, set `SR_k = 0.0`), and compute the cross-slot average:
   $$\overline{\text{SR}} = \frac{1}{20} \sum_{k=1}^{20} \text{SR}_k$$
2. **Slot Correlation Matrix & Mean Off-Diagonal Correlation (`ρ̄`):** Compute the `20 × 20` Pearson correlation matrix `C_{j,k} = corr(r_{slot,j}, r_{slot,k})` over `t = 1, ..., 5,031`, and take the mean across all `20 × 19 / 2 = 190` distinct off-diagonal pairs `(1 <= j < k <= 20)` (treating any zero-variance pair correlation as `0.0`):
   $$\bar{\rho} = \frac{1}{190} \sum_{1 \le j < k \le 20} C_{j,k}$$
3. **Predicted vs. Realized Portfolio Sharpe:** Report side-by-side:
   $$\text{SR}_{\text{pred}} = \overline{\text{SR}} \cdot \sqrt{\frac{20}{1 + 19 \cdot \bar{\rho}}} \qquad \text{vs.} \qquad \text{SR}_{\text{realized}} = \text{SR}$$
   *(Note: Exact equality holds under equal slot volatilities; any gap between `SR_pred` and `SR_realized` reflects cross-slot volatility dispersion across p-value ranks `1 .. 20`.)*
4. **Within-Cohort Active-Pair Concentration Diagnostic (`ρ̄_cohort`):** Within each **Cohort** `c`, take all selected **Slots** `k ∈ {1, ..., M_c}` that traded at least once (`std(r_{slot,k,t ∈ c}) > 0`); if at least 2 such **Slots** exist, compute their mean off-diagonal daily correlation within **Cohort** `c`, and report the average `ρ̄_cohort` across **Cohorts**.

### 7.4 Delisting Table ("The Lehman Story")
1. **Open Trades Closed by Delisting:** Print a complete table of every trade with `exit_reason == 'delisting'`, enriched by left-joining the delisted `permno` onto `data/raw/stkdelists.parquet`:
   - Columns: `period_id`, `Slot k`, `ticker_A (permno_A)`, `ticker_B (permno_B)`, delisted leg (`A` or `B`), `exit_date` (`Y`-row date), `delactiontype` (`MER`, `GDR`, etc.), `delreasontype`, `delpaymenttype` (`CASH`, `STK`, `CST`, `PRCF`), delisting-day `ret_A` and `ret_B`, full-trade `R_trade(τ)`, and portfolio impact `PnL_port(τ)`. (If zero open trades happen to be active on a delisting day, print the empty table explicitly alongside the universe delisting count.)
2. **Documented Empirical Context Required in the Tear Sheet Narrative:**
   - Across all 40 top-100 **Universes**, **21 mid-Cohort delistings** occur among selected **Universe** members (`BUD`, `MER`, `WYE`, `SGP`, `BNI`, `XTO`, `AGN`, `KRFT`, `TWC`, `EMC`, `RAI`, `DOW`, `DD`, `TWX`, `AET`, `FOXA`, `CELG`, etc.), all with non-NULL CRSP `DlyRet`.
   - **Why Lehman Brothers (`LEH`, `permno=80599`) exits on `2008-06-30` rather than `2008-09-18`:** `LEH` is present in our point-in-time top-100 **Universe** for 5 consecutive **Cohorts** (`2006H1` through `2008H1`, peaking at rank `#70`). By the `2008H2` ranking date (`2008-06-30`), `LEH`'s pre-bankruptcy share-price collapse had already pushed its market cap below the top-100 cutoff, and under self-contained 6-month **Cohorts** any open `2008H1` `LEH` trade force-closes on `2008-06-30` prior to `LEH`'s `2008-09-18` (`−60.00%`) bankruptcy delisting row. By contrast, **Merrill Lynch (`MER`, `permno=52919`)** and **Wachovia (`WB`, `permno=36469`)** remain inside the top-100 **Universe** through `2008H2` (`MER` delists mid-cohort on `2009-01-02` at `+5.81%` in `2009H1`).

### 7.5 Sub-Periods, Secular Decay & Crisis Regime Splits
To answer the assignment prompt's questions on post-2000 statistical arbitrage decay and crisis resilience without VIX filters:

1. **Secular Decay Table (`2006–2015` vs. `2016–2025`):**
   - Split the daily portfolio return series `R_{p,t}` into two equal 10-calendar-year halves (`2006-01-03 .. 2015-12-31` vs. `2016-01-04 .. 2025-12-31`) and report side-by-side: Excess CAGR, `σ_ann`, Sharpe `SR`, `MaxDD` (computed within each sub-period's re-based equity curve), `β_SPY`, trade count, active **Slot** utilization, hit rate, and `|z| ≥ 4` stop-loss rate (`%` of closed trades exiting via `stop_loss`).
2. **40-Cohort Time-Series Chart & Table (`2006H1`–`2025H2`):**
   - A 40-bar per-**Cohort** chart and companion table reporting for each **Cohort** `c`: compounded 6-month **Cohort** excess return `Π_{t ∈ c} (1 + R_{p,t}) - 1`, within-cohort annualized Sharpe, selected **Pair** count `M_c`, closed trade count, and `stop_loss` count.
3. **Crisis vs. Calm Regime Table (`3` date subsets of `R_{p,t}`):**
   - **GFC (`2008-01-01 .. 2009-12-31`)**
   - **COVID Shock (`2020-01-01 .. 2020-12-31`)**
   - **All Other Years (`2006–2007`, `2010–2019`, `2021–2025`)**
   - For each regime `𝒮` (with `T_𝒮` trading days), report annualized geometric excess return `(Π_{t ∈ 𝒮} (1 + R_{p,t}))^(252 / T_𝒮) - 1`, `σ_ann`, `SR`, within-regime `MaxDD` (on the contiguous slices; for "All Other Years", maximum drawdown across its three contiguous blocks), hit rate, and `stop_loss` rate of trades exiting inside `𝒮`.

### 7.6 End-of-Study Single-Change Robustness Table (7 Rows — Reported Once, Never Used to Tune)
Run the following **6 single-change variants**, altering **only one specification dimension at a time** from the Headline rules while keeping every other rule, cost (`5 bps`/leg), threshold (`2 / 0 / 4`), and out-of-sample evaluation window (`2006-01-03 .. 2025-12-31`, `T = 5,031` days) identical. Report one 7-row comparison table (`Variant`, `Avg Candidate Pairs`, `Avg Selected M`, `Total Trades`, `Slot Util %`, `Hit Rate %`, `Stop Rate %`, `Excess CAGR`, `Ann Vol`, `Sharpe`, `MaxDD`):

| Row | Variant Name | Exact Single Change from Headline |
|---:|---|---|
| **1** | **Headline (`gsubind`, 12m/6m, EG *p*-rank)** | None (Section 6 baseline). |
| **2** | **GICS Industry (`gind`)** | Group candidate pairs on `rank_date` by 6-digit `gind` (`105–176` candidates/cohort, median `135.5`) instead of `gsubind`. |
| **3** | **GICS Industry Group (`ggroup`)** | Group candidate pairs on `rank_date` by 4-digit `ggroup` (`233–351` candidates/cohort, median `280.0`) instead of `gsubind`. |
| **4** | **GICS Sector (`gsector`)** | Group candidate pairs on `rank_date` by 2-digit `gsector` (`540–750` candidates/cohort, median `622.5`; assignment prompt baseline). |
| **5** | **24-Month Formation Period** | Extend each **Cohort**'s formation period to trailing **24 calendar months** (`form_start` shifted back 12 additional calendar months: e.g., `2004-01-02 .. 2005-12-30` for `2006H1`; `2004-07-01 .. 2006-06-30` for `2006H2`). Build an in-memory `2004–2025` panel from `data/raw/dsf_v2_sp500_2004_2025.parquet` using the **exact** Section 3.3–3.5 recipe, requiring **Eligibility** (`dlyprc` non-NULL) on the 24-month `form_start` when selecting the top-100 **Universe** on each `rank_date`. |
| **6** | **Quarterly Reselection (`80` 3-Month Cohorts)** | Replace the 40 semi-annual **Cohorts** with **80 non-overlapping quarterly Cohorts** `2006Q1 .. 2025Q4`. For quarter `q ∈ {Q1, Q2, Q3, Q4}` starting in month `m_0 ∈ {1, 4, 7, 10}` of year `Y`: `form_start` = first trading day in `panel_2005_2025.parquet` on/after `(Y-1)-m_0-01`; `rank_date` = last trading day strictly before `Y-m_0-01`; `trade_start` = first trading day on/after `Y-m_0-01`; `trade_end` = last trading day of month `m_0 + 2` in year `Y`. Re-select the top-100 **Universe** from `panel_2005_2025.parquet` / `data/raw/` on each quarterly `rank_date` using Section 3.4, and force-close open trades on each quarterly `trade_end`. |
| **7** | **RLF (2016) Distance-Ranked Cointegration** | Keep the exact same 40 `gsubind` **Cohorts** and bidirectional Engle–Granger qualification screen (`p < 0.05`, `γ > 0`, `σ > 0`), but rank qualifying **Pairs** by **ascending Sum of Squared Deviations (SSD)** of formation-start-normalized total-return indices over `t ∈ 𝒯_form`: let `Ĩ_{k,t} = tr_index_{k,t} / tr_index_{k,form_start}` (`= 1.0` on `form_start`) and `SSD(A, B) = Σ_{t ∈ 𝒯_form} (Ĩ_{A,t} - Ĩ_{B,t})^2` (Rad, Low & Faff 2016 §4.1–4.2). Select the top `M ≤ 20` qualifying **Pairs** with smallest `SSD(A, B)` and trade them using their OLS `(γ, c, σ)` log-spread rules. |

---

## 8. Assumptions & Documented Shortcuts

Per Prof. Conklin's guidance (*"write down whatever you deliberately don't handle — that's totally fair"*), the proposal and presentation slides must explicitly list these **10 documented shortcuts and assumptions**:

1. **Top-100-by-Cap S&P 500 Fallback Universe (`≠` Official S&P 100 Index):** NYU's WRDS subscription (`comp.idxcst_his` `gvkeyx=000664` and `ciq.ciqindexconstituent`, tested via both REST and Postgres) stores only current S&P 100 members with `NULL` end dates. We therefore define the **Universe** at each `rank_date` as the 100 largest **Eligible** S&P 500 **Companies** in CRSP `dsp500list_v2` by summed `PERMCO` market cap, accepting minor rank-100 boundary churn against S&P's discretionary index committee.
2. **8-Digit GICS Sub-industry (`gsubind`) Headline Pairing (vs. Assignment Prompt's 2-Digit Sector):** We tighten candidate pairing from 2-digit `gsector` to 8-digit `gsubind` on `rank_date` to enforce close economic substitutability (`~92` vs. `~623` candidate pairs per **Cohort**), and report `gind`, `ggroup`, and `gsector` in the robustness table.
3. **Single Company (`YHOO`, `gvkey 062634`) Dropped for Overwritten Pre-2017 Compustat GICS:** After Yahoo! Inc. sold its operating business in 2017 and became closed-end fund Altaba Inc., Compustat `co_hgic` retained only post-2018 rows for `062634`. Rather than hand-patching historical GICS codes from external sources, `YHOO` is excluded by the automated GICS eligibility filter (`2006H1..2017H1`) and logged.
4. **`0%` Normal-Day Missing-Return Fill:** Any NULL `DlyRet` on a normal trading day (`DlyDelFlg = 'N'`) is filled with `0.0` (price carried forward without inventing drift or leaking future data). Across 20 years of active top-100 **Cohort** windows, this fires on only `2` unique security-dates (`ABBV` `2013-01-02` `NS`; `REGN` `2015-06-09` `MP`).
5. **NULL Delisting-Return Fallback (`abs(Y-row DlyPrc)/abs(last close) - 1`, else `0%` Merger / `−30%` Shumway):** When CRSP reports a NULL `DlyRet` on a `DlyDelFlg = 'Y'` row, we compute the return from the `'Y'` row's OTC/distribution price (`abs(DlyPrc)` handling negative bid-ask midpoints), and fall back to `0%` (`MER`/`GEX`) or `−30%` (Shumway 1997) only if no price exists. Inside the top-100 **Universe**, `0` delisting imputations fire (`all 21` mid-cohort top-100 delistings have non-NULL CRSP `DlyRet`); across the broader 985-security S&P 500 panel, the price-ratio rule prices `SIVB` (`−98.98%`) and `SBNY` (`−99.81%`) accurately.
6. **Same-Day Close on Delisting Without Following Into Acquirer Stock:** When either leg hits its CRSP `DlyDelFlg = 'Y'` delisting date `D`, both legs book their date-`D` `ret` (which includes cash or acquirer-share merger consideration on the delisted leg), pay `5 bps` exit cost, and close permanently rather than tracking post-merger acquirer `PERMNO`s.
7. **Constant Formation Leg Weights Within an Open Trade (No Intra-Trade Drift Rebalancing):** Each open trade books daily gross return `pos * (w_A * ret_A - w_B * ret_B)` at fixed initial weights `w_A = 1/(1+γ)` and `w_B = γ/(1+γ)`. This treats the spread book as daily weight-held without charging daily micro-rebalancing commissions or letting leg weights drift far from `1 : γ`.
8. **Flat `5 bps` One-Way Transaction Cost & `0 bps` Short-Borrow Fee:** Market impact, bid-ask spread, and commissions are modeled via a constant `5 bps` per leg per one-way trade (`10 bps` round-trip per **Slot**), plus GGR's 1-day execution wait to avoid bid-ask bounce. Short-stock borrow fees are assumed to be `0 bps` because top-100 US mega-caps trade as general collateral (rebate `≈ rf_t`).
9. **Zero Financing Spread on Net-Dollar Imbalance When `γ ≠ 1`:** Because `w_A + w_B = 1` fixes gross exposure while net dollar exposure is `±(w_A - w_B) = ±(1 - γ)/(1 + γ)`, any non-zero net cash debit or credit when `γ ≠ 1` is assumed to borrow or lend at `rf_t` with zero financing spread.
10. **Single Non-Overlapping Cohort Chain (vs. GGR's 6 Staggered Monthly Portfolios):** Rather than running 6 overlapping portfolios staggered every month as in GGR (2006), we run one clean chain of 40 self-contained non-overlapping 6-month **Cohorts** (`2006H1`–`2025H2`), equivalent to tracking one GGR trader with zero cross-cohort accounting overlap.

---

## 9. Literature & Data Documentation References

### Academic Literature
- **Caldeira, J. F. & Moura, G. V. (2013).** "Selection of a Portfolio of Pairs Based on Cointegration: A Statistical Arbitrage Strategy." *Brazilian Review of Finance* 11(1), 49–80. *(5% Engle–Granger screen and top-20 cointegrated pair cap.)*
- **Do, B. & Faff, R. (2010).** "Does Simple Pairs Trading Still Work?" *Financial Analysts Journal* 66(4), 83–95. *(Post-2002 secular decay of pairs trading and industry-matched pair formation.)*
- **Do, B. & Faff, R. (2012).** "Are Pairs Trading Profits Robust to Trading Costs?" *Journal of Financial Research* 35(2), 261–287. *(Impact of realistic commissions and execution frictions on pairs-trading profitability.)*
- **Dunis, C. L., Giorgioni, G., Laws, J. & Rudy, J. (2010).** "Statistical Arbitrage and High-Frequency Data with an Application to Eurostoxx 50 Equities." *Liverpool Business School Working Paper*. *(Ranking qualifying pairs by in-sample Engle–Granger / ADF test strength.)*
- **Engle, R. F. & Granger, C. W. J. (1987).** "Co-Integration and Error Correction: Representation, Estimation, and Testing." *Econometrica* 55(2), 251–276. *(Two-step residual cointegration test.)*
- **Gatev, E., Goetzmann, W. N. & Rouwenhorst, K. G. (2006) [GGR].** "Pairs Trading: Performance of a Relative-Value Arbitrage Rule." *Review of Financial Studies* 19(3), 797–827. *(12-month formation, 6-month trading period, `2σ` entry, `0` crossing exit, period-end close, top-20 committed-capital slots, one-day execution wait.)*
- **Krauss, C. (2017).** "Statistical Arbitrage Pairs Trading Strategies: Review and Outlook." *Journal of Economic Surveys* 31(2), 513–545. *(Comprehensive taxonomy of distance, cointegration, time-series, and stochastic-control pairs frameworks.)*
- **Rad, H., Low, R. K. Y. & Faff, R. (2016) [RLF].** "The Profitability of Pairs Trading Strategies: Distance, Cointegration and Copula Methods." *Quantitative Finance* 16(10), 1541–1558. *(12-month/6-month cointegration implementation, formation-frozen residual `σ`, `$1 : $γ` leg sizing, and SSD-ranked cointegration comparison.)*
- **Schwarz, C., Walter, E. & Weiss, P. (2026).** "Rewriting CRSP's History." *Journal of Financial and Quantitative Analysis* (forthcoming). *(Comparison of CRSP SIZ vs. CIZ delisting conventions and non-imputation of NULL delisting returns.)*
- **Shumway, T. (1997).** "The Delisting Bias in CRSP Data." *Journal of Finance* 52(1), 327–340; and **Shumway, T. & Warther, V. A. (1999).** "The Delisting Bias in CRSP's Nasdaq Data and Its Implications for the Size Effect." *Journal of Finance* 54(6), 2361–2379. *(`−30%` performance-delisting return fallback convention for NYSE/large-cap equities.)*
- **Vidyamurthy, G. (2004).** *Pairs Trading: Quantitative Methods and Analysis.* Wiley Finance. *(Log-price cointegration formulation `log A - γ log B` ensuring base-date invariance.)*

### CRSP CIZ & WRDS Technical Documentation
- **CRSP / Morningstar (2026).** *CRSP US Stock Databases Metadata Guide for Flat File Format 2.0 (CIZ)* & *Calculations and Index Methodologies Guide*. *(Specification of `DlyDelFlg = 'Y'` next-trading-day delisting rows in `dsf_v2` and `Del*Type` mnemonics in `stkdelists`.)*
- **Drechsler, S. (WRDS).** *WRDS Research Webinar: CRSP CIZ Data* (slides 13–19). *(Verification of Lehman Brothers `PERMNO 80599` `2008-09-18` `DlyDelFlg = 'Y'`, `DlyRet = -0.60` in CIZ.)*
- **Tidy Finance (`r-tidyfinance` PR #316) & JKP Factor Data (`bkelly-lab/jkp-data` Issue #271 / PR #272).** *(Documentation of two critical CIZ bugs avoided in Section 3: date-bounded metadata joins that drop `DlyDelFlg = 'Y'` rows unless evaluated at `min(date, last_trading_dt)`, and double-counting delisting returns if `stkdelists.delret` is compounded onto `dsf_v2.dlyret`.)*
