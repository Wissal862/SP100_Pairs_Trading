"""Exploratory data diagnostics for the S&P 100 pairs project.

Run from the project root (the folder that contains main.py and pairs/):

    python data_diagnostics.py                 # real WRDS data in data/raw/
    python data_diagnostics.py --synthetic     # synthetic data, to test that the script runs

It reuses the project's own data_prep functions, so the universe is exactly the one used in
the backtest. It changes nothing: it only reads data/raw/ (and output/ if present) and writes
CSV files to diagnostics_out/ (or diagnostics_out_synthetic/).

Every output is an aggregate or a derived statistic (correlations, half-lives, variance ratios,
counts, medians). No daily price or return series is written. D04 lists individual extreme
daily returns (ticker, date, rounded return); leave it out if you prefer not to share
security-level observations. Check your WRDS terms before sharing any file.

Runtime: about 3-6 minutes on real data (mostly the unit-root tests).
"""
import argparse
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.tsa.stattools import adfuller

warnings.filterwarnings("ignore")
LEVELS = ["gsubind", "gind", "ggroup", "gsector"]


# ---------------------------------------------------------------------------
# small helpers (each can be checked by hand)
# ---------------------------------------------------------------------------
def ols_slope(y, x):
    """Slope and intercept of y = a + b x."""
    b, a = np.polyfit(x, y, 1)
    return float(b), float(a)


def half_life(s):
    """AR(1) half-life in days from  ds_t = a + b s_{t-1}.  inf if no mean reversion."""
    s = np.asarray(s, float)
    if len(s) < 20:
        return np.nan
    b, _ = ols_slope(np.diff(s), s[:-1])
    return float(-np.log(2) / np.log(1 + b)) if -1 < b < 0 else np.inf


def variance_ratio(s, q=10):
    """VR(q) = var(s_t+q - s_t) / (q var(s_t+1 - s_t)).  1 = random walk, < 1 = mean reversion."""
    s = np.asarray(s, float)
    if len(s) <= 3 * q:
        return np.nan
    d1 = np.diff(s)
    dq = s[q:] - s[:-q]
    v1 = d1.var(ddof=1)
    return float(dq.var(ddof=1) / (q * v1)) if v1 > 0 else np.nan


def zero_crossings_per_126(x):
    x = np.asarray(x, float)
    x = x[x != 0]
    if len(x) < 2:
        return np.nan
    return float((np.sign(x[1:]) != np.sign(x[:-1])).sum() * 126 / len(x))


def adf_p(x):
    try:
        return float(adfuller(np.asarray(x, float), regression="c", autolag="AIC")[1])
    except Exception:
        return np.nan


def relation(row_a, row_b):
    """Finest GICS level two companies share, or 'different sector'."""
    for lvl in LEVELS:
        if row_a[lvl] == row_b[lvl]:
            return {"gsubind": "1 same sub-industry", "gind": "2 same industry only",
                    "ggroup": "3 same industry group only", "gsector": "4 same sector only"}[lvl]
    return "5 different sector"


def window(wide_df, start, end, cols):
    return wide_df.loc[start:end, cols]


def until_delisting(df_ret, df_log, delisted):
    """Cut a trading window at the first delisting row or missing value of either leg."""
    bad = delisted.any(axis=1).to_numpy() | df_ret.isna().any(axis=1).to_numpy() | df_log.isna().any(axis=1).to_numpy()
    k = int(np.argmax(bad)) if bad.any() else len(bad)
    return df_ret.iloc[:k], df_log.iloc[:k]


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--sp100", help="optional CSV of CURRENT S&P 100 members with a 'permno' or 'ticker' column")
    args = ap.parse_args()

    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root))
    from pairs import data_prep, selection, synthetic
    from pairs.common import DATA_RAW, FIRST_TRADE_YEAR, LAST_TRADE_YEAR, FORMATION_MONTHS, UNIVERSE_SIZE

    out = root / ("diagnostics_out_synthetic" if args.synthetic else "diagnostics_out")
    out.mkdir(exist_ok=True)
    t0 = time.time()
    log = lambda m: print(f"[{time.time() - t0:6.0f}s] {m}", flush=True)

    # ---- 1. Rebuild exactly the project's panel, cohorts and universes -------------------
    if args.synthetic:
        raw = data_prep.clean_raw(synthetic.make_synthetic_raw())
        retx = None
    else:
        raw = data_prep.load_raw(DATA_RAW)
        try:
            retx = pd.read_parquet(DATA_RAW / data_prep.RAW_FILES["dsf"],
                                   columns=["permno", "dlycaldt", "dlyret", "dlyretx", "dlydelflg"])
            retx["permno"] = pd.to_numeric(retx["permno"]).astype("int64")
            retx["dlycaldt"] = pd.to_datetime(retx["dlycaldt"])
            for c in ["dlyret", "dlyretx"]:
                retx[c] = pd.to_numeric(retx[c], errors="coerce")
            retx = retx[retx["dlydelflg"].eq("N")]
            retx["div"] = (retx["dlyret"] - retx["dlyretx"]).fillna(0.0)
            div = retx.pivot(index="dlycaldt", columns="permno", values="div")
        except Exception as e:
            print("  dlyretx not available, skipping dividend diagnostics:", e)
            retx = None
    log("building panel and universes with the project's own code")
    panel, _, _ = data_prep.build_panel(raw["dsf"], raw["delists"])
    calendar = data_prep.trading_calendar(raw["dsf"])
    wide = data_prep.to_wide(panel, calendar)
    first = FIRST_TRADE_YEAR if not args.synthetic else 2006
    last = LAST_TRADE_YEAR if not args.synthetic else int(calendar.max().year) - (1 if calendar.max().month < 12 else 0)
    cohorts = data_prep.make_cohorts(calendar, "semi", FORMATION_MONTHS, first, last)
    size = UNIVERSE_SIZE if not args.synthetic else 100
    universe, drops = data_prep.build_universe(cohorts, raw["dsf"], raw["sp500"], raw["ccm"], raw["hgic"], size)
    spy = raw["spy"].reindex(calendar)

    # reproduce check against the project's saved universe, if present
    saved = root / "output" / "universe_by_cohort.csv"
    if saved.exists() and not args.synthetic:
        s = pd.read_csv(saved)
        same = set(zip(s["period_id"], s["permno"])) == set(zip(universe["period_id"], universe["permno"]))
        log(f"universe identical to output/universe_by_cohort.csv: {same}")

    # pairs: use the project's own selection output if present, else recompute it
    sel_path = root / "output" / "pair_selection_diagnostics.csv"
    if sel_path.exists() and not args.synthetic:
        sel = pd.read_csv(sel_path)
    else:
        log("running the project's Engle-Granger screen (no saved selection found)")
        sel = selection.select_pairs(selection.screen_all(wide, cohorts, universe, "gsubind", verbose=False))
    co_idx = cohorts.set_index("period_id")

    # ---- D01 universe composition ----------------------------------------------------------
    log("D01 universe composition")
    rows, prev = [], None
    for pid, u in universe.groupby("period_id", sort=False):
        caps = u.sort_values("cap_rank")["company_cap"].to_numpy()
        sub_counts = u["gsubind"].value_counts()
        cur = set(u["permco"])
        rows.append({
            "period_id": pid, "companies": len(u),
            "entries_vs_prev": len(cur - prev) if prev else np.nan,
            "largest_cap_bn": caps[0] / 1e6, "rank100_cap_bn": caps[-1] / 1e6,
            "largest_to_rank100_ratio": caps[0] / caps[-1],
            "sectors": u["gsector"].nunique(), "sub_industries": u["gsubind"].nunique(),
            "sub_industries_with_2plus": int((sub_counts >= 2).sum()),
            "companies_without_peer": int((sub_counts == 1).sum()),
            "largest_sub_industry_size": int(sub_counts.max()),
            "candidate_pairs": int((sub_counts * (sub_counts - 1) / 2).sum()),
            "drop_ipo": int(drops.loc[drops["period_id"] == pid, "drop_ipo"].iloc[0]),
        })
        prev = cur
    pd.DataFrame(rows).to_csv(out / "D01_universe_composition.csv", index=False)
    (universe.groupby(["period_id", "gsector"]).size().unstack(fill_value=0)
     .to_csv(out / "D01b_companies_per_sector.csv"))

    # ---- D02 overlap with the current S&P 100 (only the latest cohort can be checked) --------
    if args.sp100:
        cur = pd.read_csv(args.sp100)
        last_u = universe[universe["period_id"] == universe["period_id"].iloc[-1]]
        key = "permno" if "permno" in cur else "ticker"
        overlap = len(set(cur[key]) & set(last_u[key]))
        pd.DataFrame([{"cohort": last_u["period_id"].iloc[0], "match_on": key, "current_sp100_size": len(cur),
                       "our_universe_size": len(last_u), "overlap": overlap}]).to_csv(
            out / "D02_overlap_with_current_sp100.csv", index=False)

    # ---- D03 return moments, D04 extreme returns, D07 unit roots (members, formation) --------
    log("D03/D04/D07 return moments, extreme returns, unit-root tests")
    mom, ext, ur = [], [], []
    tick = universe.drop_duplicates("permno").set_index("permno")["ticker"]
    for pid, u in universe.groupby("period_id", sort=False):
        co = co_idx.loc[pid]
        R = window(wide["ret"], co["form_start"], co["rank_date"], u["permno"].to_numpy())
        L = window(wide["logtr"], co["form_start"], co["rank_date"], u["permno"].to_numpy())
        x = R.to_numpy().ravel()
        x = x[np.isfinite(x)]
        vol = R.std() * np.sqrt(252)
        mom.append({"period_id": pid, "obs": len(x), "mean_daily": x.mean(), "sd_daily": x.std(),
                    "skew": pd.Series(x).skew(), "excess_kurtosis": pd.Series(x).kurt(),
                    "ann_vol_p10": vol.quantile(.1), "ann_vol_median": vol.median(), "ann_vol_p90": vol.quantile(.9),
                    "share_zero_return_days": float((x == 0).mean()),
                    "days_abs_ret_gt_10pct": int((np.abs(x) > .10).sum()),
                    "days_abs_ret_gt_25pct": int((np.abs(x) > .25).sum())})
        big = R.stack()
        big = big[big.abs() > 0.25]
        for (d, p), r in big.items():
            ext.append({"period_id": pid, "date": d.date(), "ticker": tick.get(p, p), "ret": round(float(r), 3)})
        p_level = [adf_p(L[c].dropna()) for c in L]
        p_diff = [adf_p(R[c].dropna()) for c in R]
        ur.append({"period_id": pid, "members": len(p_level),
                   "share_logtr_reject_unit_root_5pct": float(np.mean(np.array(p_level) < .05)),
                   "share_returns_fail_to_reject_5pct": float(np.mean(np.array(p_diff) >= .05)),
                   "median_adf_p_logtr": float(np.nanmedian(p_level))})
    pd.DataFrame(mom).to_csv(out / "D03_return_moments.csv", index=False)
    pd.DataFrame(ext).drop_duplicates(["date", "ticker"]).to_csv(out / "D04_extreme_daily_returns.csv", index=False)
    pd.DataFrame(ur).to_csv(out / "D07_unit_roots.csv", index=False)

    # ---- D06 correlation structure by GICS relationship (formation and trading) -------------
    log("D06 correlations by GICS relationship")
    cor_rows = []
    for pid, u in universe.groupby("period_id", sort=False):
        co = co_idx.loc[pid]
        ui = u.set_index("permno")
        perms = u["permno"].to_numpy()
        for phase, (a, b) in {"formation": (co["form_start"], co["rank_date"]),
                              "trading": (co["trade_start"], co["trade_end"])}.items():
            R = window(wide["ret"], a, b, perms)
            m = spy.loc[a:b]
            beta = R.apply(lambda c: c.cov(m) / m.var())
            E = R - np.outer(m.to_numpy(), beta.to_numpy())       # market-residual returns
            C, CE = R.corr().to_numpy(), E.corr().to_numpy()
            iu = np.triu_indices(len(perms), 1)
            rel = [relation(ui.loc[perms[i]], ui.loc[perms[j]]) for i, j in zip(*iu)]
            df = pd.DataFrame({"relation": rel, "corr": C[iu], "resid_corr": CE[iu]})
            g = df.groupby("relation").agg(pairs=("corr", "size"), mean_corr=("corr", "mean"),
                                           mean_resid_corr=("resid_corr", "mean"))
            g["period_id"], g["phase"] = pid, phase
            cor_rows.append(g.reset_index())
    pd.concat(cor_rows).to_csv(out / "D06_correlation_by_gics_relation.csv", index=False)

    # ---- D08 pair-level diagnostics (every same-sub-industry candidate) ----------------------
    log("D08 pair-level diagnostics")
    capmap = universe.set_index(["period_id", "permno"])["company_cap"]
    prs = []
    for r in sel.itertuples():
        co = co_idx.loc[r.period_id]
        a, b, g, c, sig = r.permno_A, r.permno_B, r.gamma, r.c, r.sigma
        Rf = window(wide["ret"], co["form_start"], co["rank_date"], [a, b])
        Lf = window(wide["logtr"], co["form_start"], co["rank_date"], [a, b])
        Rt = window(wide["ret"], co["trade_start"], co["trade_end"], [a, b])
        Lt = window(wide["logtr"], co["trade_start"], co["trade_end"], [a, b])
        Dt = window(wide["delisted"], co["trade_start"], co["trade_end"], [a, b])
        Rt, Lt = until_delisting(Rt, Lt, Dt)
        ra, rb, la, lb = Rf[a].to_numpy(), Rf[b].to_numpy(), Lf[a].to_numpy(), Lf[b].to_numpy()
        n = len(la)
        # (1) the project's spread: log TR with formation gamma, c, sigma
        ef = la - g * lb - c
        et = Lt[a].to_numpy() - g * Lt[b].to_numpy() - c
        zt = et / sig
        # (2) GGR spread: normalised TR indices (=1 at formation start), no hedge ratio
        ia, ib = np.exp(la - la[0]), np.exp(lb - lb[0])
        gf = ia - ib
        gt = np.exp(Lt[a].to_numpy() - la[0]) - np.exp(Lt[b].to_numpy() - lb[0])
        # (3) return-based residual: cumulative (r_A - beta r_B), beta from formation returns
        beta_ret, alpha_ret = ols_slope(ra, rb)
        rf_ = np.cumsum(ra - beta_ret * rb - alpha_ret)
        rt_ = np.cumsum(Rt[a].to_numpy() - beta_ret * Rt[b].to_numpy() - alpha_ret)
        # stability of the hedge ratio inside formation
        g1, _ = ols_slope(la[: n // 2], lb[: n // 2])
        g2, _ = ols_slope(la[n // 2:], lb[n // 2:])
        # market exposure of the position as traded (weights 1/(1+g), g/(1+g))
        m = spy.loc[co["form_start"]:co["rank_date"]].to_numpy()
        ba = np.cov(ra, m)[0, 1] / m.var(ddof=1)
        bb = np.cov(rb, m)[0, 1] / m.var(ddof=1)
        wa, wb = 1 / (1 + g), g / (1 + g)
        rec = {
            "period_id": r.period_id, "ticker_A": r.ticker_A, "ticker_B": r.ticker_B, "gsubind": r.gsubind_A,
            "p": r.p, "selected": bool(r.selected), "gamma_log": g, "sigma_log": sig,
            "gamma_first_half": g1, "gamma_second_half": g2, "beta_returns_A_on_B": beta_ret,
            "beta_spy_A": ba, "beta_spy_B": bb, "position_net_beta": wa * ba - wb * bb,
            "position_net_dollars": wa - wb,
            "size_gap_abs_log": abs(np.log(capmap.get((r.period_id, a), np.nan) / capmap.get((r.period_id, b), np.nan))),
            "vol_ratio": float(np.std(ra) / np.std(rb)),
            "corr_formation": float(np.corrcoef(ra, rb)[0, 1]),
            "corr_trading": float(Rt[a].corr(Rt[b])) if len(Rt) > 20 else np.nan,
            "trading_days_used": len(Rt),
            # project spread
            "hl_formation": half_life(ef), "hl_trading": half_life(et),
            "vr10_formation": variance_ratio(ef), "vr10_trading": variance_ratio(et),
            "sd_ratio_trading_to_formation": float(np.std(et, ddof=1) / sig) if len(et) > 20 else np.nan,
            "mean_z_trading": float(np.mean(zt)) if len(zt) else np.nan,
            "share_days_abs_z_ge2": float(np.mean(np.abs(zt) >= 2)) if len(zt) else np.nan,
            "share_days_abs_z_ge4": float(np.mean(np.abs(zt) >= 4)) if len(zt) else np.nan,
            "zero_cross_formation_per126": zero_crossings_per_126(ef),
            "zero_cross_trading_per126": zero_crossings_per_126(et),
            # GGR distance spread
            "ggr_ssd": float(np.sum(gf ** 2)),
            "ggr_vr10_formation": variance_ratio(gf), "ggr_vr10_trading": variance_ratio(gt),
            "ggr_sd_ratio": float(np.std(gt - gt.mean(), ddof=1) / np.std(gf, ddof=1)) if len(gt) > 20 else np.nan,
            "ggr_zero_cross_trading_per126": zero_crossings_per_126(gt - gf.mean()),
            # return-residual spread
            "resid_hl_formation": half_life(rf_), "resid_vr10_formation": variance_ratio(rf_),
            "resid_vr10_trading": variance_ratio(rt_),
        }
        if retx is not None:
            dv = div.loc[co["form_start"]:co["rank_date"]]
            rec["div_yield_gap_ann"] = float(abs(dv.get(a, pd.Series(0.0)).sum() - dv.get(b, pd.Series(0.0)).sum())
                                             * 252 / n)
        prs.append(rec)
    D8 = pd.DataFrame(prs)
    D8.to_csv(out / "D08_pair_diagnostics.csv", index=False)

    # ---- D09 summary of D08 (shareable on its own) --------------------------------------------
    log("D09 summaries")
    D8["p_bucket"] = pd.cut(D8["p"], [0, .01, .05, .2, 1.0001], labels=["p<1%", "1-5%", "5-20%", ">20%"])
    D8["gamma_bucket"] = pd.cut(D8["gamma_log"], [-np.inf, 0, .25, .5, 1, 1.5, np.inf])
    stats = ["vr10_formation", "vr10_trading", "ggr_vr10_formation", "ggr_vr10_trading",
             "resid_vr10_formation", "resid_vr10_trading", "hl_formation", "hl_trading",
             "sd_ratio_trading_to_formation", "share_days_abs_z_ge4", "zero_cross_formation_per126",
             "zero_cross_trading_per126", "corr_formation", "corr_trading", "position_net_beta",
             "size_gap_abs_log", "vol_ratio"]
    if "div_yield_gap_ann" in D8:
        stats.append("div_yield_gap_ann")
    summ = []
    for col in ["selected", "p_bucket", "gamma_bucket"]:
        g = D8.groupby(col, observed=True)[stats].median()
        g.insert(0, "pairs", D8.groupby(col, observed=True).size())
        g.insert(0, "group_by", col)
        summ.append(g.reset_index().rename(columns={col: "group"}))
    pd.concat(summ).to_csv(out / "D09_pair_summary_medians.csv", index=False)
    rk = pd.DataFrame([{
        "spearman_corr_formation_vs_trading": D8["corr_formation"].corr(D8["corr_trading"], method="spearman"),
        "spearman_vr10_formation_vs_trading": D8["vr10_formation"].corr(D8["vr10_trading"], method="spearman"),
        "spearman_hl_formation_vs_trading": D8["hl_formation"].replace(np.inf, np.nan).corr(
            D8["hl_trading"].replace(np.inf, np.nan), method="spearman"),
        "spearman_p_vs_vr10_trading": D8["p"].corr(D8["vr10_trading"], method="spearman"),
        "share_gamma_halves_differ_by_more_than_50pct": float(
            (np.abs(D8["gamma_first_half"] - D8["gamma_second_half"])
             > 0.5 * np.abs(D8[["gamma_first_half", "gamma_second_half"]]).max(axis=1)).mean()),
        "share_hl_trading_infinite": float(np.isinf(D8["hl_trading"]).mean()),
        "pairs": len(D8)}])
    rk.to_csv(out / "D09b_persistence_formation_to_trading.csv", index=False)

    # ---- D10 recurring pairs: hedge-ratio path across cohorts ---------------------------------
    D8["pair"] = [" / ".join(sorted(t)) for t in zip(D8["ticker_A"], D8["ticker_B"])]
    rec = D8[D8["pair"].map(D8["pair"].value_counts()) >= 6]
    rec[["pair", "period_id", "ticker_A", "gamma_log", "beta_returns_A_on_B", "p", "selected",
         "vr10_trading"]].sort_values(["pair", "period_id"]).to_csv(out / "D10_recurring_pairs.csv", index=False)

    # ---- D11 delistings and pending-merger targets in the universe ---------------------------
    ydate = panel.loc[panel["delisted_flag"], ["permno", "date"]].rename(columns={"date": "delist_date"})
    dl = raw["delists"].drop_duplicates("permno")[[c for c in ["permno", "delactiontype", "delpaymenttype"]
                                                    if c in raw["delists"]]]
    u = universe.merge(ydate, on="permno").merge(dl, on="permno", how="left")
    u["days_after_rank"] = (u["delist_date"] - u["rank_date"]).dt.days
    u = u[(u["days_after_rank"] > 0) & (u["days_after_rank"] <= 365)]
    u[["period_id", "ticker", "gsubind", "delist_date", "days_after_rank"]
      + [c for c in ["delactiontype", "delpaymenttype"] if c in u]].to_csv(
        out / "D11_universe_members_delisting_within_12m.csv", index=False)

    pd.Series({"synthetic": args.synthetic, "cohorts": len(cohorts), "candidate_pairs": len(D8),
               "runtime_s": round(time.time() - t0), "pandas": pd.__version__}).to_csv(out / "D00_run_info.csv")
    log(f"done -> {out}")


if __name__ == "__main__":
    main()
