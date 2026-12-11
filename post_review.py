"""POST-BASELINE EXPLORATORY ANALYSIS prompted by an independent review (not part of the locked study).

Nothing here changes the headline, the locked robustness table or any constant in pairs/common.py.
The script first rebuilds the headline and checks that it reproduces output/headline_metrics.csv.

  A. Inference: i.i.d. vs Newey-West t-statistics and a Sharpe-ratio confidence interval
  B. Return per dollar under four capital definitions (allocated, selected, employed, deployed)
  C. Hedge ratios: how unbalanced are the selected pairs and where do the losses come from?
  D. Experiments (one change each, run once, never a new headline):
       D1 balanced exposure: each leg >= 20% of gross position (0.25 <= gamma <= 4)
       D2 controlled comparison: same candidates and trading rules, pairs chosen by smallest SSD
          instead of the Engle-Granger test (same number of pairs per cohort as the baseline)
       D3 GGR-style distance strategy: nearest-partner pairs among all top-100 stocks, price-gap
          spread, open at 2 sd, close at the crossing, no stop-loss, may reopen (Gatev et al., 2006)

Usage:  python post_review.py      (real data only, about 5 minutes)
Output: output/post_review/
"""
import sys
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller

import exploratory as ex
from pairs import backtest, data_prep, evaluation, selection
from pairs.common import DATA_RAW, FIRST_TRADE_YEAR, FORMATION_MONTHS, LAST_TRADE_YEAR, OUTPUT
from pairs.robustness import summarize

OUT = OUTPUT / "post_review"
MIN_LEG_SHARE = 0.20   # illustrative economic constraint, not tuned: each leg >= 20% of gross exposure


# ---------------------------------------------------------------------------
# Small helpers (checked by hand in tests/test_post_review.py)
# ---------------------------------------------------------------------------
def balanced(gamma, min_share=MIN_LEG_SHARE):
    """With w_A = 1/(1+gamma), w_B = gamma/(1+gamma): both legs >= min_share  <=>  0.25 <= gamma <= 4."""
    lo = min_share / (1 - min_share)
    return (gamma >= lo) & (gamma <= 1 / lo)


def nearest_partner_pairs(prices):
    """GGR pairing: each stock is matched with the stock whose normalised price path has the smallest
    sum of squared deviations (SSD); duplicate pairs are dropped and the rest ranked by SSD.
    prices: DataFrame (formation days x stocks), each column starting at 1."""
    X = prices.to_numpy()
    sq = (X ** 2).sum(axis=0)
    ssd = sq[:, None] + sq[None, :] - 2 * X.T @ X
    np.fill_diagonal(ssd, np.inf)
    cols = prices.columns.to_numpy()
    rows = {}
    for i, j in enumerate(ssd.argmin(axis=1)):
        a, b = sorted((cols[i], cols[j]))
        rows[(a, b)] = ssd[i, j]
    out = pd.DataFrame([(a, b, d) for (a, b), d in rows.items()], columns=["permno_A", "permno_B", "ssd"])
    return out.sort_values(["ssd", "permno_A", "permno_B"]).reset_index(drop=True)


def capital_returns(res, sel, cohorts):
    """Annualised arithmetic excess return per $1 under four denominators (daily returns, x 252)."""
    S, E = res["slots"], res["exposed"]
    tr = res["trades"]
    n_sel = sel[sel["selected"]].groupby("period_id").size()
    n_open = tr.groupby("period_id")["slot"].nunique()
    per_day = {"allocated (20 slots, headline)": S.sum(axis=1) / 20}
    for name, n in [("selected pairs (GGR 'committed')", n_sel), ("pairs that traded (GGR 'employed')", n_open)]:
        parts = []
        for _, co in cohorts.iterrows():
            d = S.loc[co["trade_start"]:co["trade_end"]]
            k = n.get(co["period_id"], 0)
            parts.append(d.sum(axis=1) / k if k else d.sum(axis=1) * 0)
        per_day[name] = pd.concat(parts)
    rows = {k: {"ann_return": v.mean() * 252, "sharpe": v.mean() / v.std() * np.sqrt(252)} for k, v in per_day.items()}
    rows["deployed (per $1 actually in a position)"] = {
        "ann_return": S.to_numpy().sum() / E.to_numpy().sum() * 252, "sharpe": np.nan}
    return pd.DataFrame(rows).T


def run_ggr(wide, cohorts, universe, n_pairs=20):
    """D3: GGR-style pairs on the same top-100 universe, traded with the existing engine.
    Passing normalised prices (not logs) with gamma=1, c=0 makes the engine's z exactly GGR's
    price gap / formation sd; exit at z = 0 is GGR's crossing; stop_z = inf means no stop-loss."""
    parts, sels = [], []
    for _, co in cohorts.iterrows():
        members = universe.loc[universe["period_id"] == co["period_id"], ["permno", "ticker", "gsubind"]]
        logp = wide["logtr"].loc[co["form_start"]:co["rank_date"], members["permno"].to_numpy()]
        prices = np.exp(logp - logp.iloc[0])
        pairs = nearest_partner_pairs(prices).head(n_pairs)
        info = members.set_index("permno")
        pairs["sigma"] = [float((prices[a] - prices[b]).std(ddof=1)) for a, b in zip(pairs.permno_A, pairs.permno_B)]
        pairs = pairs.assign(period_id=co["period_id"], gamma=1.0, c=0.0, p=np.nan, selected=True,
                             slot=np.arange(1, len(pairs) + 1),
                             ticker_A=info.loc[pairs.permno_A, "ticker"].to_numpy(),
                             ticker_B=info.loc[pairs.permno_B, "ticker"].to_numpy(),
                             gsubind_A=info.loc[pairs.permno_A, "gsubind"].to_numpy(),
                             same_subindustry=(info.loc[pairs.permno_A, "gsubind"].to_numpy()
                                               == info.loc[pairs.permno_B, "gsubind"].to_numpy()))
        cols = np.unique(pairs[["permno_A", "permno_B"]].to_numpy())
        base_log = wide["logtr"].loc[co["form_start"], cols]
        w = {"logtr": np.exp(wide["logtr"][cols] - base_log), "ret": wide["ret"], "delisted": wide["delisted"]}
        parts.append(backtest.run_backtest(w, cohorts[cohorts["period_id"] == co["period_id"]], pairs,
                                           stop_z=np.inf))
        sels.append(pairs)
    res = {k: pd.concat([p[k] for p in parts]) for k in ["R", "R_gross", "slots", "costs", "exposed", "trades"]}
    res["trades"] = res["trades"].reset_index(drop=True)
    return res, pd.concat(sels, ignore_index=True)


def describe(name, sel, res, cohorts, rf, spy, n_candidates):
    row = summarize(name, sel, res, cohorts)
    st = evaluation.perf_stats(res["R"], rf, spy)
    row.update(avg_candidate_pairs=n_candidates, beta_spy=st["beta_spy"], corr_spy=st["corr_spy"],
               annual_cost=(res["R_gross"] - res["R"]).mean() * 252,
               gross_excess_cagr=evaluation.perf_stats(res["R_gross"])["excess_cagr"],
               deployed_return=res["slots"].to_numpy().sum() / res["exposed"].to_numpy().sum() * 252,
               mean_trade=res["trades"]["ret_trade"].mean(),
               median_holding_days=res["trades"]["holding_days"].median())
    print(f"  {name:<55s} trades {row['total_trades']:5d}  excess CAGR {row['excess_cagr']:7.2%}  Sharpe {row['sharpe']:6.2f}")
    return row


# ---------------------------------------------------------------------------
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if data_prep.missing_raw_files(DATA_RAW):
        sys.exit("WRDS files missing in data/raw/. This analysis runs on real data only.")
    raw = data_prep.load_raw(DATA_RAW)
    panel, _, _ = data_prep.build_panel(raw["dsf"], raw["delists"])
    calendar = data_prep.trading_calendar(raw["dsf"])
    wide = data_prep.to_wide(panel, calendar)
    cohorts = data_prep.make_cohorts(calendar, "semi", FORMATION_MONTHS, FIRST_TRADE_YEAR, LAST_TRADE_YEAR)
    universe, _ = data_prep.build_universe(cohorts, raw["dsf"], raw["sp500"], raw["ccm"], raw["hgic"], 100)
    print("Screening the headline candidates ...")
    screen = selection.screen_all(wide, cohorts, universe, "gsubind", verbose=False)
    base = selection.select_pairs(screen)
    res = backtest.run_backtest(wide, cohorts, base[base["selected"]])
    locked = pd.read_csv(OUTPUT / "headline_metrics.csv", index_col=0)["value"]
    if abs(evaluation.perf_stats(res["R"])["sharpe"] - float(locked["sharpe"])) > 1e-9:
        raise AssertionError("headline not reproduced")
    rf, spy = raw["rf"], raw["spy"]
    R = res["R"]

    print("A. Inference")
    sr = R.mean() / R.std() * np.sqrt(252)
    inf = []
    for lags in [0, 5, 10, 20, 40]:
        t = (R.mean() / R.std() * np.sqrt(len(R)) if lags == 0 else
             sm.OLS(R.to_numpy(), np.ones(len(R))).fit(cov_type="HAC", cov_kwds={"maxlags": lags}).tvalues[0])
        inf.append({"newey_west_lags": lags, "t_mean": t, "sharpe": sr,
                    "sharpe_ci_low": sr - 1.96 * sr / t, "sharpe_ci_high": sr + 1.96 * sr / t})
    inf = pd.DataFrame(inf)
    inf.to_csv(OUT / "inference.csv", index=False)
    print(inf.round(3).to_string(index=False))

    print("B. Capital definitions")
    cap = capital_returns(res, base, cohorts)
    cap.to_csv(OUT / "capital_definitions.csv")
    print(cap.round(4).to_string())

    print("C. Hedge ratios")
    tr = res["trades"]
    co_by_id = cohorts.set_index("period_id")
    pairs = base[base["selected"]].astype({"slot": int})
    adf_a, adf_b, corr = [], [], []
    warnings.filterwarnings("ignore", category=FutureWarning)   # adfuller return-type notice only
    for _, pr in pairs.iterrows():
        co = co_by_id.loc[pr["period_id"]]
        f = wide["logtr"].loc[co["form_start"]:co["rank_date"], [pr["permno_A"], pr["permno_B"]]]
        adf_a.append(adfuller(f.iloc[:, 0], regression="c", autolag="AIC")[1])
        adf_b.append(adfuller(f.iloc[:, 1], regression="c", autolag="AIC")[1])
        corr.append(f.diff().corr().iloc[0, 1])
    pairs["adf_p_leg_A_alone"], pairs["adf_p_leg_B_alone"], pairs["formation_return_corr"] = adf_a, adf_b, corr
    pairs["w_A"] = 1 / (1 + pairs["gamma"])
    pairs["net_dollar_share"] = (1 - pairs["gamma"]) / (1 + pairs["gamma"])   # (w_A - w_B), share of gross
    pnl = tr.groupby(["period_id", "slot"])["pnl_port"].sum()
    pairs["pnl_port"] = [pnl.get((p, s), 0.0) for p, s in zip(pairs["period_id"], pairs["slot"])]
    pairs["bucket"] = pd.cut(pairs["gamma"], [0, 0.25, 0.5, 1, 4, np.inf], right=False,
                             labels=["<0.25", "0.25-0.5", "0.5-1", "1-4", ">=4"])
    tr = tr.merge(pairs[["period_id", "slot", "bucket"]], on=["period_id", "slot"])
    g = pairs.groupby("bucket", observed=False)
    buckets = pd.DataFrame({
        "pairs": g.size(), "pnl_port_sum": g["pnl_port"].sum(),
        "share_of_net_pnl": g["pnl_port"].sum() / pairs["pnl_port"].sum(),
        "median_formation_return_corr": g["formation_return_corr"].median(),
        "share_leg_A_alone_stationary_5pct": g["adf_p_leg_A_alone"].apply(lambda s: (s < 0.05).mean()),
        "trades": tr.groupby("bucket", observed=False).size(),
        "mean_trade_ret": tr.groupby("bucket", observed=False)["ret_trade"].mean(),
        "median_trade_ret": tr.groupby("bucket", observed=False)["ret_trade"].median(),
        "stop_rate": tr.groupby("bucket", observed=False)["exit_reason"].apply(lambda s: (s == "stop_loss").mean()),
    })
    buckets.to_csv(OUT / "hedge_ratio_buckets.csv")
    pairs.drop(columns=["bucket"]).to_csv(OUT / "hedge_ratio_pairs.csv", index=False)
    print(buckets.round(3).to_string())
    print("  candidates with gamma >= 4:", int((screen["gamma"] >= 4).sum()), "of", len(screen),
          "| selected gamma range", round(pairs["gamma"].min(), 4), "-", round(pairs["gamma"].max(), 3))
    low = tr[tr["bucket"] == "<0.25"].sort_values("pnl_port")
    print("  low-gamma P&L without its 5 worst trades:", round(low["pnl_port"].iloc[5:].sum(), 4),
          "| all trades without them:", round(tr["pnl_port"].sum() - low["pnl_port"].iloc[:5].sum(), 4))

    print("D. Experiments")
    n_cand = len(screen) / len(cohorts)
    rows = [describe("Baseline (locked)", base, res, cohorts, rf, spy, n_cand)]
    d1 = ex.keep_only(base, balanced(base["gamma"]), "unbalanced legs (gamma outside 0.25-4)")
    r1 = backtest.run_backtest(wide, cohorts, d1[d1["selected"]])
    rows.append(describe("D1 Balanced exposure (each leg >= 20%)", d1, r1, cohorts, rf, spy, n_cand))

    d2 = screen.copy()
    d2["qualifies"] = (d2["gamma"] > 0) & (d2["sigma"] > 0)
    d2["reject_reason"] = np.where(d2["qualifies"], "", "gamma <= 0")
    d2 = selection.select_pairs(d2, rank_by="ssd")
    n_k = base.groupby("period_id")["selected"].sum()
    d2["selected"] = d2["selected"] & (d2["rank"] <= d2["period_id"].map(n_k))
    r2 = backtest.run_backtest(wide, cohorts, d2[d2["selected"]])
    rows.append(describe("D2 Smallest-SSD pairs instead of EG test (same count)", d2, r2, cohorts, rf, spy, n_cand))
    overlap = d2[d2["selected"]].merge(base[base["selected"]], on=["period_id", "permno_A", "permno_B"]).shape[0]
    overlap += d2[d2["selected"]].merge(base[base["selected"]], left_on=["period_id", "permno_A", "permno_B"],
                                        right_on=["period_id", "permno_B", "permno_A"]).shape[0]
    print(f"  D2 pairs also selected by the baseline: {overlap} of {int(d2['selected'].sum())}")

    r3, s3 = run_ggr(wide, cohorts, universe)
    rows.append(describe("D3 GGR-style distance strategy (top 20, no stop)", s3, r3, cohorts, rf, spy, 4950))
    s3.to_csv(OUT / "ggr_pairs.csv", index=False)
    print(f"  D3 pairs within one GICS sub-industry: {s3['same_subindustry'].mean():.1%}")

    table = pd.DataFrame(rows)
    table.to_csv(OUT / "post_review_table.csv", index=False)
    exits = pd.concat({n: r["trades"]["exit_reason"].value_counts(normalize=True)
                       for n, r in [("baseline", res), ("D1", r1), ("D2", r2), ("D3", r3)]}, axis=1)
    exits.to_csv(OUT / "exit_reason_shares.csv")
    print(table.T.to_string())
    print(exits.round(3).to_string())


if __name__ == "__main__":
    main()
