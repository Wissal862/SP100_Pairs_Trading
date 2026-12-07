# How CRSP CIZ handles delistings

Answers [issues/04-crsp-ciz-delisting-behavior.md](../issues/04-crsp-ciz-delisting-behavior.md). Researched 2026-12-07 from public docs only (no WRDS login).

## Sources actually read

- **WRDS webinar**: Song Drechsler, "WRDS Research Webinar: CRSP CIZ Data", slides 13–19 (Lehman example, `MthRetFlg` values). https://wrds-www.wharton.upenn.edu/documents/2084/Webinar.pdf
- **CIZ Metadata Guide**: CRSP/Morningstar, *CRSP US Stock Databases Metadata Guide for Flat File Format 2.0 (CIZ)*, July 2026, App. A–B (`DelistConv*` entries). https://indexes.morningstar.com/api/docs/6a454f87099ffc5dc9efb9cb
- **CIZ Calc Guide**: CRSP/Morningstar, *CRSP US Stock Databases Calculations & Index Methodologies Guide*, July 2026, "Delisting Return". https://indexes.morningstar.com/api/docs/6a454f3183e511651648cf28
- **Legacy DDG**: CRSP, *Data Descriptions Guide* (2012), "Delisting Return", "Amount After Delisting", delisting codes. https://clouddc.chass.utoronto.ca/ds/crsp/en/manuals/data_descriptions_guide.pdf
- **Tidy Finance**: "WRDS, CRSP, and Compustat" chapter. https://www.tidy-finance.org/chapters/wrds-crsp-and-compustat.html, plus its bug fix r-tidyfinance PR #316. https://github.com/tidy-finance/r-tidyfinance/pull/316
- **Schwarz, Walter & Weiss (2026)**, "Rewriting CRSP's History", *JFQA* (accepted version, §3). https://jfqa.org/wp-content/uploads/2026/02/26501_Rewriting_CRSP_History.pdf
- **JKP data**: bkelly-lab/jkp-data issue #271 and PR #272 (CIZ delisting double-counting, merged 2026-10-15). https://github.com/bkelly-lab/jkp-data/issues/271, https://github.com/bkelly-lab/jkp-data/pull/272. This is practitioner code, not CRSP, but it quotes CRSP's metadata on the flags.
- **Shumway (1997)**, *JF* 52(1) 327–340, and **Shumway & Warther (1999)**, *JF* 54(6) 2361–2379. Only the abstracts were read: https://ideas.repec.org/a/bla/jfinan/v52y1997i1p327-40.html, https://ideas.repec.org/a/bla/jfinan/v54y1999i6p2361-2379.html. The −30% figure comes from Schwarz et al. (2026), who restate Shumway's convention. The full 1997 text is paywalled and was not read.
- **Not reached**: the CIZ Data Descriptions Guide (crsp.org PDFs now redirect to Morningstar, where the doc IDs return "not found"). So the full value lists for `DlyRetMissFlg` and the `Del*Type` mnemonics are **not confirmed from CRSP**.

## Answers

### 1. Is the delisting return folded into `DlyRet`? Which flag marks it?
**Yes, on its own extra row.** CIZ stores the delisting return in the daily time series (`StkDlySecurityData` / `dsf_v2`) "by convention, on the trading day immediately after the delisting date. Note this may not be the DLPDT" (Metadata Guide, MU `DelistConvDaily`). That row has **`DlyDelFlg = 'Y'`**. Ordinary trading rows have `'N'`. These Y rows "don't exist in SIZ" (Metadata Guide, MT `Zero-OneToOne`).
- Lehman (PERMNO 80599, webinar slide 14): 2008-09-16 `N`, `DlyRet` 0.428571; 2008-09-17 `N`, `DlyRet` −0.566667 (last trade, price 0.13); **2008-09-18 `Y`, `DlyPrc` 0.052, `DlyRet` −0.6**. This matches the legacy `dsedelist` row: `DLSTDT` 20080917, `DLSTCD` 574, `DLPRC` 0.052, `DLRET` −0.6.
- So the leg's final value is just the compounded `DlyRet` through the Y row. Legacy files kept this return in a separate table; in CIZ, "there is no need to adjust for delisting returns in the daily CRSP data" (Tidy Finance).
- Monthly: `MthRet` includes the delisting return "if appropriate", with `MthRetFlg = 'DE'` (Compounded Return – Delists, webinar slide 19). A monthly `MthDelFlg` also exists: A/P/V = return included, G = payment >10 days out, M = missing, N = active (JKP #271/#272). We use daily data, so this matters only for cross-checks.
- The detail fields (`DelRet`, `DelActionType`, `DelStatusType`, `DelReasonType`, `DelPaymentType`, `DelRetMissType`, `DelistingDt`, `DelDlyDt`) live in `StkDelists` (`stkdelists`). The 3-digit legacy `DLSTCD` was split into the four `Del*Type` mnemonics (Metadata Guide, MU `DelistCd`).

### 2. Cash buyout: does it reflect the cash paid?
**Yes.** CRSP computes the delisting return by "comparing a value after delisting against the price on the security's last trading date. The value after delisting can include a price on another exchange or the total value of distributions to shareholders" (CIZ Calc Guide). For a cash merger the "value after delisting" is the cash distribution, so the return is cash / last price − 1 (legacy codes 233/333, "shareholders receive cash payments", Legacy DDG §III).

### 3. Stock merger: does it reflect the acquirer shares received?
**Yes.** The value after delisting is "the sum of a series of distribution payments" (Legacy DDG, Amount After Delisting), and the stock paid in a merger is recorded as such a distribution (codes 231/241/251…, payment method 7 = "an issue of a different common stock which is on the file"). The delisting return therefore books what the acquirer shares were worth, and we never need the acquirer's PERMNO. One caveat: CRSP requires the payment to fall close to the delisting date. Schwarz et al. find it uses roughly 30 days for monthly data, and `MthDelFlg = 'G'` (>10 days) means it was left out of `MthRet`. Whether the daily Y row is still populated in that case: **verify in WRDS**.

### 4. Bankruptcy / performance delisting: missing returns and the standard fill
- If the stock trades OTC afterwards, CRSP uses that price: "a valid price with at least a bid and ask quote within ten trading periods". **Lehman is not a missing case**: its OTC quote gives −0.6 (code 574 = bankruptcy). If CRSP has evidence nothing will ever be paid, "the delisting return is set to −1" (Legacy DDG).
- "If information after delisting is insufficient to generate a return, a missing value is reported" (CIZ Calc Guide). CIZ reports it as NULL, with a reason code in `DelRetMissType` (stkdelists) and presumably in `DlyRetMissFlg` on the Y row. Legacy used sentinel codes instead (−55 no source, −66 >10 periods, −88 still active, −99 new exchange unpriced, Legacy DDG). **The CIZ code values are not confirmed.**
- **CRSP does not impute anything.** "CRSP does not set missing delisting returns to −30% to adjust for a delisting bias" (Schwarz et al. 2026). The CIZ Calc Guide says: "The researcher must decide whether to assign alternate estimated values based on the Delisting Code."
- **Standard fill**: Shumway (1997) uses **−30%** for missing *performance-related* delistings (legacy `DLSTCD` 500, 520–584, NYSE/AMEX). Shumway & Warther (1999) use **−55%** for Nasdaq. −100% is used only when CRSP itself has evidence that the stock is worthless, never as a fill. Our S&P 100 names are almost all NYSE, and a missing case should be very rare, so we use one value: −30%.

### 5. Double-counting risk with legacy or `stkdelists` tables
**Yes, it's real.** The Y row's `DlyRet` *is* the delisting return. If you also compound `DelRet` (from `stkdelists`) or legacy `dsedelist.dlret` onto the last trading day, the loss gets counted twice. JKP shipped exactly this bug (#271: "under CIZ, many delisting returns are already embedded… the pipeline never reads `MthDelFlg` or `DlyDelFlg`"). Our plan (DlyRet only, no delist tables) avoids it. Use `stkdelists` only for *reading* the delisting type and missing reason, never for adding returns.

### 6. Trap found along the way: filters that silently drop the Y row
Tidy Finance's v2 download kept only rows whose date falls inside `stksecurityinfohist`'s `[secinfostartdt, secinfoenddt]`. That table "holds no active record after a stock's last trading day", and the Y row is dated *after* it, so **the delisting return was dropped**. On main only 2,584 of 20,135 delisting returns (12.8%) were present. The fix is to look up security info on `min(date, securityenddt)` (PR #316). Our universe and share-type filters must do the same, and should never filter the daily rows by `tradingstatusflg = 'A'` on the row date.

## Rule the backtest uses

```
For each open pair, each day, using CIZ dsf_v2 only (never compound stkdelists.DelRet or dsedelist):
1. Keep rows with DlyDelFlg = 'Y'. Apply the universe/share-type join on min(DlyCalDt, SecurityEndDt).
2. Leg A's first DlyDelFlg = 'Y' row (date D) is its delisting. Book leg A's DlyRet on D
   (cash buyout, stock merger and bankruptcy alike). The pair dies on D.
3. Close leg B at its close on D: book leg B's DlyRet on D, then exit. No position after D.
   Never follow into the acquirer.
4. If leg A's DlyRet on D is NULL (or A's series ends with no Y row):
     merger/exchange delisting (legacy DLSTCD 2xx/3xx)  -> fill 0  (exit at last trade price)
     anything else (performance / exchange-dropped)     -> fill -0.30  (Shumway 1997)
   Log every fill. The count is reported in the documented-shortcuts list.
```

## Must verify against real data in WRDS (ticket 01)

- Lehman PERMNO 80599 in `crsp.dsf_v2`: a 2008-09-18 row with `DlyDelFlg = 'Y'` and `DlyRet = −0.6`. Check its `DlyPrcFlg` too (the slide suggests `DP`).
- The column names as WRDS exposes them (`dlydelflg`, `dlyretmissflg`, `securityenddt`), and in `stkdelists`: `delret`, `delretmisstype`, `delactiontype`, `delreasontype`, `delstatustype`, `delpaymenttype`, `delistingdt`, `deldlydt`.
- The actual `Del*Type` mnemonics that correspond to legacy 2xx/3xx (merger/exchange) and 5xx (dropped). Get them from `crsp.metaflaginfo` (or the equivalent meta table). Step 4 needs this mapping.
- What `DlyRet` / `DlyRetMissFlg` look like on a Y row whose `DelRet` is missing. Do Y rows exist at all when the payment is >10 days out?
- Count, for 2005–2025 S&P 100 PERMNOs: delistings, Y rows, and NULL delisting returns. Expected NULL count is about 0. Spot-check one cash buyout and one stock merger against the deal terms.
