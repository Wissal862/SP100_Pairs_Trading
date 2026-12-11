"""Checks on the independent reviewer's data diagnostics (data_diagnostics.py).

Run after data_diagnostics.py, from the project root:   python diagnostics_checks.py

It does not change the strategy and runs no backtest. It adds three things the reviewer's
script does not provide, all written to diagnostics_out/:

  C1  Reference values for the D09 statistics. Variance ratios, half-lives and zero crossings
      have no obvious "random walk" value in short windows (VR(10) of a random walk over 126
      days is well below 1). We simulate pairs with the same volatility and correlation as our
      same-sub-industry pairs, (a) with no cointegration and (b) with a truly mean-reverting
      spread (half-life 20 days), push them through the project's own Engle-Granger screen and
      compute every statistic with the reviewer's own functions.
  C2  D09b only measures formation-to-trading persistence for the cointegration spread. We add
      the same rank correlation for the GGR distance spread and the return-residual spread.
  C3  D10 reports the hedge ratio as "A on B", but the screen picks A and B separately in every
      cohort (the direction with the smaller p-value), so the path mixes two different
      regressions. We recompute it with a fixed direction (lower PERMNO always regressed on
      higher PERMNO).
"""
import numpy as np
import pandas as pd

import data_diagnostics as dd
from pairs import data_prep, selection
from pairs.common import DATA_RAW, FIRST_TRADE_YEAR, LAST_TRADE_YEAR, FORMATION_MONTHS, ROOT

OUT = ROOT / "diagnostics_out"
N_FORM, N_TRADE = 252, 126
DAILY_SD = 0.0165       # median daily sd of member returns (D03)
CORR = 0.58             # mean return correlation of same-sub-industry pairs (D06)
N_SIMS = 1000


def spread_stats(log_a, log_b):
    """The D08 statistics for one simulated pair (first N_FORM days = formation, rest = trading),
    computed as in data_diagnostics.py. log_a, log_b are cumulative sums of daily log returns."""
    r_a, r_b = np.diff(log_a, prepend=0.0), np.diff(log_b, prepend=0.0)   # daily returns
    la, lb, la_t, lb_t = log_a[:N_FORM], log_b[:N_FORM], log_a[N_FORM:], log_b[N_FORM:]
    ra, rb, ra_t, rb_t = r_a[:N_FORM], r_b[:N_FORM], r_a[N_FORM:], r_b[N_FORM:]
    g, c = dd.ols_slope(la, lb)
    sig = np.std(la - g * lb - c, ddof=1)
    ef, et = la - g * lb - c, la_t - g * lb_t - c
    gf = np.exp(la - la[0]) - np.exp(lb - lb[0])
    gt = np.exp(la_t - la[0]) - np.exp(lb_t - lb[0])
    beta, alpha = dd.ols_slope(ra, rb)
    return {"gamma": g,
            "vr10_formation": dd.variance_ratio(ef), "vr10_trading": dd.variance_ratio(et),
            "ggr_vr10_formation": dd.variance_ratio(gf), "ggr_vr10_trading": dd.variance_ratio(gt),
            "resid_vr10_formation": dd.variance_ratio(np.cumsum(ra - beta * rb - alpha)),
            "resid_vr10_trading": dd.variance_ratio(np.cumsum(ra_t - beta * rb_t - alpha)),
            "hl_formation": dd.half_life(ef), "hl_trading": dd.half_life(et),
            "sd_ratio_trading_to_formation": np.std(et, ddof=1) / sig,
            "zero_cross_formation_per126": dd.zero_crossings_per_126(ef),
            "zero_cross_trading_per126": dd.zero_crossings_per_126(et)}


def simulate(half_life_days, seed):
    """Log total-return paths for N_SIMS pairs; half_life_days=None means no cointegration."""
    rng = np.random.default_rng(seed)
    n = N_FORM + N_TRADE
    rows = []
    for _ in range(N_SIMS):
        z = rng.standard_normal((n, 2))
        r_b = DAILY_SD * z[:, 0]
        if half_life_days is None:      # correlated random walks: no long-run link
            r_a = DAILY_SD * (CORR * z[:, 0] + np.sqrt(1 - CORR ** 2) * z[:, 1])
            la = np.cumsum(r_a)
        else:                           # log A = log B + stationary AR(1) spread
            phi = 0.5 ** (1 / half_life_days)
            e = DAILY_SD * np.sqrt(2 * (1 - CORR)) * z[:, 1]   # same daily spread noise as above
            s = np.zeros(n)
            for t in range(1, n):
                s[t] = phi * s[t - 1] + e[t]
            la = np.cumsum(r_b) + s
        lb = np.cumsum(r_b)
        p_ab, p_ba = selection.eg_pvalue(la[:N_FORM], lb[:N_FORM]), selection.eg_pvalue(lb[:N_FORM], la[:N_FORM])
        if p_ba < p_ab:                 # same direction rule as the project's screen
            la, lb = lb, la
        st = spread_stats(la, lb)
        st["passes_screen"] = (min(p_ab, p_ba) < 0.05) and st["gamma"] > 0
        rows.append(st)
    return pd.DataFrame(rows)


def main():
    stats = ["vr10_formation", "vr10_trading", "ggr_vr10_formation", "ggr_vr10_trading",
             "resid_vr10_formation", "resid_vr10_trading", "hl_formation", "hl_trading",
             "sd_ratio_trading_to_formation", "zero_cross_formation_per126", "zero_cross_trading_per126"]
    real = pd.read_csv(OUT / "D08_pair_diagnostics.csv")

    # ---- C1 reference values ------------------------------------------------------------
    print("C1 simulating reference pairs (about 1 minute)")
    sims = {"no cointegration": simulate(None, 1), "cointegrated, half-life 20 days": simulate(20, 2)}
    rows = []
    for name, d in [("real data", real.assign(passes_screen=real["selected"]))] + list(sims.items()):
        for grp, sub in [("selected / passes screen", d[d["passes_screen"]]),
                         ("not selected / fails screen", d[~d["passes_screen"]])]:
            rows.append({"source": name, "group": grp, "pairs": len(sub), **sub[stats].median()})
    c1 = pd.DataFrame(rows)
    c1.to_csv(OUT / "C1_reference_values.csv", index=False)
    print(c1.round(3).T.to_string())

    # ---- C2 persistence for all three spreads -------------------------------------------
    rows = []
    for name, d in [("real data", real)] + list(sims.items()):
        rows.append({"source": name,
                     **{f"spearman_{s}_formation_vs_trading": d[f"{s}_formation"].corr(d[f"{s}_trading"], method="spearman")
                        for s in ["vr10", "ggr_vr10", "resid_vr10"]}})
    c2 = pd.DataFrame(rows)
    c2.to_csv(OUT / "C2_persistence_all_spreads.csv", index=False)
    print(c2.round(3).to_string())

    # ---- C3 hedge ratio in a fixed direction for recurring pairs ------------------------
    print("C3 rebuilding the panel for fixed-direction hedge ratios")
    raw = data_prep.load_raw(DATA_RAW)
    panel, _, _ = data_prep.build_panel(raw["dsf"], raw["delists"])
    calendar = data_prep.trading_calendar(raw["dsf"])
    logtr = data_prep.to_wide(panel, calendar)["logtr"]
    co = data_prep.make_cohorts(calendar, "semi", FORMATION_MONTHS, FIRST_TRADE_YEAR, LAST_TRADE_YEAR).set_index("period_id")
    sel = pd.read_csv(ROOT / "output" / "pair_selection_diagnostics.csv")
    sel["pair"] = list(zip(sel["permno_i"], sel["permno_j"]))          # permno_i < permno_j
    rec = sel[sel["pair"].map(sel["pair"].value_counts()) >= 6].copy()
    g_fixed = []
    for r in rec.itertuples():
        f = logtr.loc[co.at[r.period_id, "form_start"]:co.at[r.period_id, "rank_date"], [r.permno_i, r.permno_j]]
        g_fixed.append(selection.ols_hedge(f[r.permno_i].to_numpy(), f[r.permno_j].to_numpy())[0])
    rec["gamma_fixed_i_on_j"] = g_fixed
    rec["direction_used_by_screen"] = np.where(rec["permno_A"] == rec["permno_i"], "i on j", "j on i")
    rec = rec.sort_values(["permno_i", "permno_j", "period_id"])
    rec["abs_change_vs_prev_cohort"] = rec.groupby(["permno_i", "permno_j"])["gamma_fixed_i_on_j"].diff().abs()
    rec[["period_id", "permno_i", "permno_j", "ticker_A", "ticker_B", "direction_used_by_screen", "gamma",
         "gamma_fixed_i_on_j", "abs_change_vs_prev_cohort", "p", "selected"]].to_csv(
        OUT / "C3_hedge_ratio_fixed_direction.csv", index=False)
    per_pair = rec.groupby(["permno_i", "permno_j"]).agg(
        cohorts=("period_id", "size"), times_selected=("selected", "sum"),
        direction_switches=("direction_used_by_screen", lambda s: int((s != s.shift()).sum() - 1)),
        gamma_p10=("gamma_fixed_i_on_j", lambda s: s.quantile(.1)),
        gamma_median=("gamma_fixed_i_on_j", "median"),
        gamma_p90=("gamma_fixed_i_on_j", lambda s: s.quantile(.9)),
        median_abs_change=("abs_change_vs_prev_cohort", "median"))
    per_pair["p90_minus_p10"] = per_pair["gamma_p90"] - per_pair["gamma_p10"]
    summary = pd.DataFrame([{
        "recurring_pairs": len(per_pair),
        "share_with_direction_switch": float((per_pair["direction_switches"] > 0).mean()),
        "median_direction_switches": float(per_pair["direction_switches"].median()),
        "median_abs_change_between_cohorts": float(rec["abs_change_vs_prev_cohort"].median()),
        "median_p90_minus_p10": float(per_pair["p90_minus_p10"].median()),
        "share_pairs_gamma_ever_negative": float((rec.groupby(["permno_i", "permno_j"])["gamma_fixed_i_on_j"].min() <= 0).mean()),
    }])
    summary.to_csv(OUT / "C3_hedge_ratio_fixed_direction_summary.csv", index=False)
    print(summary.round(3).T.to_string())


if __name__ == "__main__":
    main()
