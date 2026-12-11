"""From raw WRDS tables to (1) a clean daily return panel, (2) the cohort calendar,
(3) the point-in-time top-100 universe of every cohort, and (4) hard-fail data checks.

Implements spec.md Sections 3 and 4. The raw files are the ones Kevin pulled from the
WRDS REST API (see .scratch/pairs-backtest-spec/research/wrds-pull-and-universe-audit.md).

Two deliberate simplifications versus the spec's on-disk panel (results are unchanged):
  * The panel starts in 2004 (not 2005) so the 24-month formation variant can use it.
    The spread is built on log total-return indices with an intercept, so the base date
    of the index only shifts the intercept c and never changes gamma, sigma or z.
  * GICS codes are not joined onto every daily row. Pairing uses the codes frozen on the
    ranking date (spec Section 5.2), so we look them up only on the dates we need.
"""
import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# 1. Loading raw files (with the dtype traps listed in spec Section 2.2)
# ---------------------------------------------------------------------------
RAW_FILES = {
    "sp500": "dsp500list_v2.parquet",
    "dsf": "dsf_v2_sp500_2004_2025.parquet",
    "hgic": "co_hgic.parquet",
    "ccm": "ccmxpf_linktable.parquet",
    "delists": "stkdelists.parquet",
    "spy": "spy_2004_2025.parquet",
    "ff": "ff_factors_daily_2004_2025.parquet",
}
FAR_FUTURE = pd.Timestamp("2099-12-31")


def missing_raw_files(raw_dir):
    return [f for f in RAW_FILES.values() if not (raw_dir / f).exists()]


def load_raw(raw_dir):
    """Read every raw parquet file and cast dates and numbers to proper dtypes."""
    raw = {key: pd.read_parquet(raw_dir / name) for key, name in RAW_FILES.items()}
    return clean_raw(raw)


def as_int(s):
    """IDs can arrive from the JSON API as ints, floats or strings ("10001.0")."""
    return pd.to_numeric(s).astype("int64")


def clean_raw(raw):
    """Dtype casting shared by the real loader and the synthetic generator."""
    out = {}
    sp = raw["sp500"].copy()
    sp["permno"] = as_int(sp["permno"])
    sp["mbrstartdt"] = pd.to_datetime(sp["mbrstartdt"])
    sp["mbrenddt"] = pd.to_datetime(sp["mbrenddt"]).fillna(FAR_FUTURE)
    out["sp500"] = sp[["permno", "mbrstartdt", "mbrenddt"]]

    d = raw["dsf"].copy()
    d["permno"] = as_int(d["permno"])
    d["permco"] = as_int(d["permco"])
    d["dlycaldt"] = pd.to_datetime(d["dlycaldt"])
    for col in ["dlyprc", "dlyret", "dlycap"]:
        d[col] = pd.to_numeric(d[col], errors="coerce")
    if "dlyretmissflg" not in d:
        d["dlyretmissflg"] = None
    keep = ["permno", "permco", "dlycaldt", "ticker", "dlyprc", "dlyret",
            "dlyretmissflg", "dlycap", "dlydelflg"]
    out["dsf"] = d[keep].sort_values(["permno", "dlycaldt"]).reset_index(drop=True)

    # CCM: keep only verified links (spec 3.3): LU/LC/LS, P/C/J, usedflag == 1
    c = raw["ccm"].copy()
    c = c[c["linktype"].isin(["LU", "LC", "LS"]) & c["linkprim"].isin(["P", "C", "J"])]
    c = c[pd.to_numeric(c["usedflag"], errors="coerce") == 1]
    c = c[pd.to_numeric(c["lpermno"], errors="coerce").notna()].copy()
    c["lpermno"] = as_int(c["lpermno"])
    c["gvkey"] = c["gvkey"].astype(str)
    c["linkdt"] = pd.to_datetime(c["linkdt"])
    c["linkenddt"] = pd.to_datetime(c["linkenddt"]).fillna(FAR_FUTURE)
    c["prio"] = c["linkprim"].map({"P": 0, "C": 1, "J": 2})
    out["ccm"] = c[["gvkey", "lpermno", "linkdt", "linkenddt", "linkprim", "prio"]]

    h = raw["hgic"].copy()
    if "indtype" in h:
        h = h[h["indtype"] == "GICS"]
    h = h.copy()
    h["gvkey"] = h["gvkey"].astype(str)
    h["indfrom"] = pd.to_datetime(h["indfrom"])
    h["indthru"] = pd.to_datetime(h["indthru"]).fillna(FAR_FUTURE)
    out["hgic"] = h[["gvkey", "indfrom", "indthru", "gsector", "ggroup", "gind", "gsubind"]]

    dl = raw["delists"].copy()
    dl["permno"] = as_int(dl["permno"])
    out["delists"] = dl

    spy = raw["spy"].copy()
    out["spy"] = pd.Series(pd.to_numeric(spy["dlyret"]).astype(float).values,
                           index=pd.to_datetime(spy["dlycaldt"]), name="spy").sort_index()
    ff = raw["ff"].copy()
    # FF rf is already a decimal daily rate (0.0002 = 2 bps/day): never divide by 100.
    out["rf"] = pd.Series(pd.to_numeric(ff["rf"]).astype(float).values,
                          index=pd.to_datetime(ff["date"]), name="rf").sort_index()
    return out


# ---------------------------------------------------------------------------
# 2. Daily return panel (spec Section 3.5)
# ---------------------------------------------------------------------------
def build_panel(dsf, delists):
    """Return (panel, normal_fills, delisting_fills).

    ret rules:
      * normal day ('N') with NULL DlyRet          -> 0.0 (logged)
      * delisting row ('Y') with DlyRet             -> DlyRet as is. CRSP CIZ already puts the
        cash/stock merger value or OTC recovery here, so we NEVER add stkdelists.delret.
      * delisting row with NULL DlyRet              -> |Y-row price| / |last close| - 1,
        else 0% for mergers/exchanges (MER, GEX), else -30% (Shumway 1997). Logged.
    """
    d = dsf.sort_values(["permno", "dlycaldt"]).reset_index(drop=True)

    # Keep at most one 'Y' row per security and drop anything after it.
    is_y = d["dlydelflg"].eq("Y")
    first_y = d.loc[is_y].groupby("permno")["dlycaldt"].min().rename("first_y")
    d = d.merge(first_y, on="permno", how="left")
    d = d[d["first_y"].isna() | (d["dlycaldt"] <= d["first_y"])].copy()
    d["delisted_flag"] = d["dlycaldt"].eq(d["first_y"])

    ret = d["dlyret"].copy()
    d["ticker"] = d.groupby("permno")["ticker"].transform(lambda s: s.ffill().bfill())

    # Normal days: NULL -> 0
    normal_null = ~d["delisted_flag"] & ret.isna()
    normal_fills = d.loc[normal_null, ["dlycaldt", "permno", "ticker", "dlyretmissflg"]].copy()
    ret[normal_null] = 0.0

    # Delisting rows with NULL return
    prev_close = (d["dlyprc"].where(~d["delisted_flag"]).abs()
                  .groupby(d["permno"]).ffill().groupby(d["permno"]).shift(1))
    del_null = d["delisted_flag"] & ret.isna()
    fills = []
    action = delists.drop_duplicates("permno").set_index("permno")["delactiontype"]
    for i in d.index[del_null]:
        p_y, p_last = d.at[i, "dlyprc"], prev_close.at[i]
        if pd.notna(p_y) and p_y != 0 and pd.notna(p_last) and p_last != 0:
            r, method = abs(p_y) / abs(p_last) - 1.0, "price_ratio"
        elif action.get(d.at[i, "permno"]) in ("MER", "GEX"):
            r, method = 0.0, "merger_zero"
        else:
            r, method = -0.30, "shumway_minus30"
        ret.at[i] = r
        fills.append({"date": d.at[i, "dlycaldt"], "permno": d.at[i, "permno"],
                      "ticker": d.at[i, "ticker"],
                      "delactiontype": action.get(d.at[i, "permno"]),
                      "fill_method": method, "filled_ret": r})
    delisting_fills = pd.DataFrame(fills, columns=["date", "permno", "ticker", "delactiontype",
                                                   "fill_method", "filled_ret"])

    d["ret"] = ret.astype(float)
    # Total-return index: cumulative product of (1 + ret) within each security.
    d["tr_index"] = (1.0 + d["ret"]).groupby(d["permno"]).cumprod()
    panel = d.rename(columns={"dlycaldt": "date"})[
        ["date", "permno", "permco", "ticker", "ret", "tr_index", "delisted_flag",
         "dlyretmissflg", "dlyret"]]
    return panel, normal_fills, delisting_fills


def trading_calendar(dsf):
    """All dates with at least one normal ('N') trading row."""
    return pd.DatetimeIndex(sorted(dsf.loc[dsf["dlydelflg"] == "N", "dlycaldt"].unique()))


def to_wide(panel, calendar):
    """Date x permno matrices used by the backtest (NaN where a security has no row)."""
    def pivot(col):
        return panel.pivot(index="date", columns="permno", values=col).reindex(calendar)
    tr = pivot("tr_index")
    return {
        "ret": pivot("ret"),
        "logtr": np.log(tr.where(tr > 0)),
        "delisted": pivot("delisted_flag").fillna(False).astype(bool),
    }


# ---------------------------------------------------------------------------
# 3. Cohort calendar (spec Section 3.2; quarterly and 24-month variants in 7.6)
# ---------------------------------------------------------------------------
def make_cohorts(calendar, freq="semi", formation_months=12,
                 first_year=2006, last_year=2025):
    """One row per cohort: form_start, rank_date, trade_start, trade_end."""
    months = {"semi": [1, 7], "quarter": [1, 4, 7, 10]}[freq]
    length = {"semi": 6, "quarter": 3}[freq]
    cal = pd.Series(calendar, index=calendar)
    rows = []
    for year in range(first_year, last_year + 1):
        for k, m0 in enumerate(months, start=1):
            start = pd.Timestamp(year, m0, 1)
            end = start + pd.DateOffset(months=length) - pd.Timedelta(days=1)
            form_from = start - pd.DateOffset(months=formation_months)
            label = f"{year}H{k}" if freq == "semi" else f"{year}Q{k}"
            rows.append({
                "period_id": label,
                "form_start": cal[cal >= form_from].iloc[0],
                "rank_date": cal[cal < start].iloc[-1],
                "trade_start": cal[cal >= start].iloc[0],
                "trade_end": cal[cal <= end].iloc[-1],
            })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 4. Point-in-time identifiers: CCM link and historical GICS (spec Section 3.3)
# ---------------------------------------------------------------------------
def ccm_gvkey_on(permnos, date, ccm):
    """permno -> gvkey for links valid on `date` (ties: linkprim P > C > J, then lowest gvkey)."""
    l = ccm[ccm["lpermno"].isin(permnos) & (ccm["linkdt"] <= date) & (ccm["linkenddt"] >= date)]
    l = l.sort_values(["lpermno", "prio", "gvkey"]).drop_duplicates("lpermno")
    return l.set_index("lpermno")["gvkey"]


def gics_on(gvkeys, date, hgic):
    """gvkey -> (gsector, ggroup, gind, gsubind) valid on `date` (latest indfrom wins)."""
    h = hgic[hgic["gvkey"].isin(gvkeys) & (hgic["indfrom"] <= date) & (hgic["indthru"] >= date)]
    h = h.sort_values(["gvkey", "indfrom"]).drop_duplicates("gvkey", keep="last")
    h = h.dropna(subset=["gsector", "ggroup", "gind", "gsubind"])
    return h.set_index("gvkey")[["gsector", "ggroup", "gind", "gsubind"]]


# ---------------------------------------------------------------------------
# 5. Universe selection on each ranking date (spec Section 3.4, exact order)
# ---------------------------------------------------------------------------
def build_universe(cohorts, dsf, sp500, ccm, hgic, size=100):
    """Return (universe, drop_log). universe has `size` companies per cohort."""
    by_date = dsf.set_index("dlycaldt").sort_index()
    universe, drops = [], []
    for _, co in cohorts.iterrows():
        rank_date, form_start = co["rank_date"], co["form_start"]

        # Step 1: active S&P 500 securities trading on rank_date with a market cap
        members = sp500.loc[(sp500["mbrstartdt"] <= rank_date) & (sp500["mbrenddt"] >= rank_date),
                            "permno"].unique()
        day = by_date.loc[[rank_date]]
        pool = day[day["permno"].isin(members) & day["dlydelflg"].eq("N") & (day["dlycap"] > 0)].copy()

        # Step 2: company cap = sum over all its active S&P 500 share classes
        pool["company_cap"] = pool.groupby("permco")["dlycap"].transform("sum")

        # Step 3: security-level eligibility, counted sequentially at company level
        start = by_date.loc[[form_start]]
        traded_at_start = set(start.loc[start["dlydelflg"].eq("N") & start["dlyprc"].notna(), "permno"])
        gvkey = ccm_gvkey_on(pool["permno"], rank_date, ccm)
        pool["gvkey"] = pool["permno"].map(gvkey)
        gics = gics_on(pool["gvkey"].dropna().unique(), rank_date, hgic)
        pool = pool.join(gics, on="gvkey")

        n0 = pool["permco"].nunique()
        ok = pool[pool["permno"].isin(traded_at_start)]
        n1 = ok["permco"].nunique()
        ok = ok[ok["gvkey"].notna()]
        n2 = ok["permco"].nunique()
        dropped_gics = sorted(set(ok.loc[ok["gsubind"].isna(), "permno"]))
        ok = ok[ok["gsubind"].notna()]
        n3 = ok["permco"].nunique()
        drops.append({"period_id": co["period_id"], "rank_date": rank_date, "pool_companies": n0,
                      "drop_ipo": n0 - n1, "drop_ccm": n1 - n2, "drop_gics": n2 - n3,
                      "eligible_companies": n3,
                      "gics_dropped_permnos": " ".join(map(str, dropped_gics))})

        # Step 4: one representative security per company (largest cap, then lowest permno)
        rep = ok.sort_values(["permco", "dlycap", "permno"], ascending=[True, False, True])
        rep = rep.drop_duplicates("permco")

        # Step 5: top `size` companies by company cap (ties: lowest permco)
        rep = rep.sort_values(["company_cap", "permco"], ascending=[False, True]).head(size).copy()
        rep["cap_rank"] = np.arange(1, len(rep) + 1)
        for col in ["period_id", "form_start", "rank_date", "trade_start", "trade_end"]:
            rep[col] = co[col]
        universe.append(rep[["period_id", "cap_rank", "permno", "permco", "ticker", "gvkey",
                             "gsector", "ggroup", "gind", "gsubind", "dlycap", "company_cap",
                             "form_start", "rank_date", "trade_start", "trade_end"]])
    return pd.concat(universe, ignore_index=True), pd.DataFrame(drops)


# ---------------------------------------------------------------------------
# 6. Hard-fail data checks (spec Section 4.2) + logged fill lists (4.3)
# ---------------------------------------------------------------------------
REAL_DATA_BENCHMARKS = [  # (name, permno, date, expected delisting return)
    ("Lehman Brothers", 80599, "2008-09-18", -0.600000),
    ("Anheuser-Busch", 59184, "2008-11-18", 0.020706),
    ("SVB Financial", 11786, "2023-03-13", -0.989840),
    ("Signature Bank", 90090, "2023-03-13", -0.998143),
]
GICS_RESHUFFLES = [  # (permno, date, expected gsector) spec 4.2 check 4
    (80100, "2016-06-30", "40"), (80100, "2016-12-30", "60"),   # SPG: Real Estate split
    (86111, "2016-06-30", "40"), (86111, "2016-12-30", "60"),   # AMT (spec 4.2 says 85914, which is BBY)
    (13407, "2018-12-31", "50"), (90319, "2018-12-31", "50"),   # META, GOOGL: Comm. Services
    (89393, "2018-12-31", "50"), (26403, "2018-12-31", "50"),   # NFLX, DIS
    (92611, "2022-12-30", "45"), (92611, "2023-06-30", "40"),   # V: payments move
    (91233, "2022-12-30", "45"), (91233, "2023-06-30", "40"),   # MA
]


def active_windows(universe, panel):
    """(period_id, permno, start, end) with end = min(trade_end, delisting date)."""
    ydate = panel.loc[panel["delisted_flag"], ["permno", "date"]].rename(columns={"date": "delist_date"})
    w = universe[["period_id", "permno", "form_start", "trade_end"]].merge(ydate, on="permno", how="left")
    w["end"] = w["trade_end"].where(w["delist_date"].isna() | (w["delist_date"] > w["trade_end"]),
                                    w["delist_date"])
    return w


def validate_data(universe, drops, panel, wide, dsf, raw, n_cohorts, real_data=True, size=100):
    """Run the hard-fail checks. Returns a DataFrame of check results; raises on failure."""
    results = []

    def check(name, passed, detail):
        results.append({"check": name, "passed": bool(passed), "detail": detail})

    # 1. Clean shape and dense active histories
    g = universe.groupby("period_id")
    check("1a universe shape", universe["period_id"].nunique() == n_cohorts
          and (g["permco"].nunique() == size).all() and (g["permno"].nunique() == size).all(),
          f"{universe['period_id'].nunique()} cohorts, companies/cohort "
          f"{g['permco'].nunique().min()}-{g['permco'].nunique().max()}")
    dup = panel.duplicated(["date", "permno"]).sum()
    check("1b no duplicate (date, permno)", dup == 0, f"{dup} duplicates")
    bad = (~np.isfinite(panel["ret"]) | ~np.isfinite(panel["tr_index"])).sum()
    nonpos = ((panel["tr_index"] <= 0) & (panel["ret"] != -1.0)).sum()
    check("1c finite ret/tr_index, tr_index > 0", bad == 0 and nonpos == 0,
          f"{bad} non-finite, {nonpos} non-positive")
    win = active_windows(universe, panel)
    ret = wide["ret"]
    missing = 0
    for row in win.itertuples():
        missing += int(ret.loc[row.form_start:row.end, row.permno].isna().sum())
    check("1d dense active histories", missing == 0, f"{missing} missing member-days")

    # 2. Eligibility drops bounded on every ranking date
    gics_ok = (drops["drop_gics"] <= 1).all()
    if real_data:
        gics_ok = gics_ok and drops["gics_dropped_permnos"].isin(["", "83435"]).all()
    check("2 eligibility drops", (drops["drop_ccm"] == 0).all() and gics_ok
          and (drops["drop_ipo"] <= 10).all(),
          f"ccm max {drops['drop_ccm'].max()}, gics max {drops['drop_gics'].max()}, "
          f"ipo max {drops['drop_ipo'].max()}")

    # 3. No lost delistings (+ four famous events on real data)
    first_date = panel["date"].min()
    n_y_raw = dsf.loc[(dsf["dlydelflg"] == "Y") & (dsf["dlycaldt"] >= first_date)] \
        .drop_duplicates("permno").shape[0]
    n_y_panel = int(panel["delisted_flag"].sum())
    check("3a all delisting rows kept", n_y_raw == n_y_panel, f"{n_y_panel} panel vs {n_y_raw} raw")
    y_dates = set(panel.loc[panel["delisted_flag"], "date"])
    off_cal = len(y_dates - set(wide["ret"].index))
    check("3b delisting rows on trading calendar", off_cal == 0, f"{off_cal} off-calendar dates")
    if real_data:
        msgs, ok = [], True
        for name, permno, date, expected in REAL_DATA_BENCHMARKS:
            hit = panel[(panel["permno"] == permno) & (panel["date"] == pd.Timestamp(date))
                        & panel["delisted_flag"]]
            got = float(hit["ret"].iloc[0]) if len(hit) else np.nan
            ok &= bool(abs(got - expected) <= 0.0005)
            msgs.append(f"{name} {got:+.4%}")
        check("3c delisting benchmarks", ok, "; ".join(msgs))

        # 4. Historical GICS reshuffles visible point-in-time
        msgs, ok = [], True
        for permno, date, expected in GICS_RESHUFFLES:
            gv = ccm_gvkey_on([permno], pd.Timestamp(date), raw["ccm"])
            sec = gics_on(gv.values, pd.Timestamp(date), raw["hgic"])["gsector"]
            got = sec.iloc[0] if len(sec) else None
            ok &= got == expected
            if got != expected:
                msgs.append(f"{permno}@{date}: {got} != {expected}")
        check("4 GICS reshuffles", ok, "; ".join(msgs) or "all 12 transitions found")

    # 5. Missing-return and halt ceilings inside active windows (counted per stock-period)
    p = panel.assign(nt=panel["dlyretmissflg"].eq("NT"),
                     fill0=~panel["delisted_flag"] & panel["dlyret"].isna())
    nt_w = p.pivot(index="date", columns="permno", values="nt").fillna(False).astype(bool)
    f0_w = p.pivot(index="date", columns="permno", values="fill0").fillna(False).astype(bool)
    nt, fill_rows = 0, []
    for row in win.itertuples():
        nt += int(nt_w.loc[row.form_start:row.end, row.permno].sum())
        hits = f0_w.loc[row.form_start:row.end, row.permno]
        for date in hits.index[hits.values]:
            fill_rows.append({"period_id": row.period_id, "date": date, "permno": row.permno})
    fill_list = pd.DataFrame(fill_rows, columns=["period_id", "date", "permno"])
    check("5 active-window halts and 0%-fills", nt == 0 and len(fill_list) <= 10,
          f"{nt} NT rows, {len(fill_list)} normal-day 0% fills (stock-period rows)")

    out = pd.DataFrame(results)
    failed = out[~out["passed"]]
    if len(failed):
        raise AssertionError("Data validation failed:\n" + failed.to_string())
    return out, fill_list
