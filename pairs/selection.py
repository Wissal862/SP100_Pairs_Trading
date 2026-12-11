"""Formation-period pair screen and top-20 selection (spec.md Section 6.3).

For every cohort:
  1. candidate pairs = companies in the cohort's universe sharing a GICS group on rank_date;
  2. Engle-Granger test in both directions on log total-return indices over the formation
     window, keep the direction with the lower p-value;
  3. OLS hedge ratio in that direction: log A = c + gamma * log B + e, sigma = std(e);
  4. qualify if p < 0.05, gamma > 0, sigma > 0; rank by p (or by SSD for the RLF variant);
     the top 20 get slots 1..20.

Only formation-window data (form_start .. rank_date) is ever passed in here.
"""
from itertools import combinations

import numpy as np
import pandas as pd
from statsmodels.stats.multitest import multipletests
from statsmodels.tsa.stattools import coint

GICS_LEVELS = ["gsubind", "gind", "ggroup", "gsector"]   # narrow -> broad


def ols_hedge(y_a, y_b):
    """OLS of y_a on y_b with intercept. Returns (gamma, c, sigma, residuals)."""
    gamma, c = np.polyfit(y_b, y_a, 1)
    resid = y_a - (c + gamma * y_b)
    return float(gamma), float(c), float(np.std(resid, ddof=1)), resid


def eg_pvalue(y, x):
    """Two-step Engle-Granger p-value (MacKinnon), y regressed on x, constant included."""
    return float(coint(y, x, trend="c", autolag="aic")[1])


def screen_cohort(members, logtr_form, group_col="gsubind", p_threshold=0.05):
    """Test every same-group candidate pair of one cohort. One row per unordered pair."""
    if logtr_form.isna().any().any():
        raise ValueError("formation window has missing data; run the data checks first")
    info = members.set_index("permno")
    rows = []
    for _, grp in members.groupby(group_col):
        for i, j in combinations(sorted(grp["permno"]), 2):
            yi, yj = logtr_form[i].to_numpy(), logtr_form[j].to_numpy()
            p_ij, p_ji = eg_pvalue(yi, yj), eg_pvalue(yj, yi)
            # keep the direction with the smaller p-value (ties -> i is leg A since i < j)
            a, b, p = (i, j, p_ij) if p_ij <= p_ji else (j, i, p_ji)
            y_a, y_b = logtr_form[a].to_numpy(), logtr_form[b].to_numpy()
            gamma, c, sigma, resid = ols_hedge(y_a, y_b)
            # SSD of formation-start-normalised total-return indices (RLF 2016 ranking)
            norm_a, norm_b = np.exp(y_a - y_a[0]), np.exp(y_b - y_b[0])
            if p >= p_threshold:
                reason = "p >= threshold"
            elif gamma <= 0:
                reason = "gamma <= 0"
            elif sigma <= 0:
                reason = "sigma <= 0"
            else:
                reason = ""
            rows.append({
                "permno_i": i, "permno_j": j, "p_ij": p_ij, "p_ji": p_ji,
                "permno_A": a, "permno_B": b, "ticker_A": info.at[a, "ticker"],
                "ticker_B": info.at[b, "ticker"], "p": p, "gamma": gamma, "c": c,
                "sigma": sigma, "resid_mean": float(resid.mean()), "ssd": float(np.sum((norm_a - norm_b) ** 2)),
                "n_obs": len(y_a), "qualifies": reason == "", "reject_reason": reason,
                **{f"{lvl}_A": info.at[a, lvl] for lvl in GICS_LEVELS},
                **{f"{lvl}_B": info.at[b, lvl] for lvl in GICS_LEVELS},
            })
    return pd.DataFrame(rows)


def screen_all(wide, cohorts, universe, group_col="gsubind", p_threshold=0.05, verbose=True):
    """Run screen_cohort for every cohort; formation data = form_start .. rank_date only."""
    out = []
    for _, co in cohorts.iterrows():
        members = universe[universe["period_id"] == co["period_id"]]
        form = wide["logtr"].loc[co["form_start"]:co["rank_date"], members["permno"].to_numpy()]
        s = screen_cohort(members, form, group_col, p_threshold)
        s.insert(0, "period_id", co["period_id"])
        out.append(s)
        if verbose:
            print(f"  {co['period_id']}: {len(s):4d} candidates, {int(s['qualifies'].sum()):3d} qualify"
                  if len(s) else f"  {co['period_id']}: no candidates")
    return pd.concat(out, ignore_index=True)


def restrict_to_level(screen, level):
    """Keep only candidates whose two legs share `level` (lets one broad screen serve
    every narrower GICS grouping, because the per-pair tests do not depend on the grouping)."""
    return screen[screen[f"{level}_A"] == screen[f"{level}_B"]].copy()


def null_rejection_rate(n_sims=1000, n_obs=252, p_threshold=0.05, seed=0):
    """Monte Carlo: how often does our rule (min of the two EG p-values < 5%) 'find'
    cointegration between two INDEPENDENT random walks? This is the true false-positive
    rate of the bidirectional screen, which is above the nominal 5%."""
    rng = np.random.default_rng(seed)
    one_way = both = corrected = 0
    for _ in range(n_sims):
        x, y = np.cumsum(rng.normal(0, 0.01, (2, n_obs)), axis=1)
        p1, p2 = eg_pvalue(x, y), eg_pvalue(y, x)
        one_way += p1 < p_threshold
        both += min(p1, p2) < p_threshold
        corrected += min(1.0, 2 * min(p1, p2)) < p_threshold
    return {"n_sims": n_sims, "n_obs": n_obs, "size_one_direction": one_way / n_sims,
            "size_min_of_both_directions": both / n_sims,
            "size_bonferroni_2x_min": corrected / n_sims}


def multiple_testing_table(sel, null_size, n_slots=20):
    """Per cohort: how many pairs qualify versus how many we would expect by pure chance."""
    g = sel.groupby("period_id")
    t = pd.DataFrame({"candidates": g.size(), "qualifying": g["qualifies"].sum(),
                      "selected": g["selected"].sum(),
                      "selected_with_bh_q_below_5pct": g.apply(lambda d: int((d["selected"] & (d["q_bh"] < 0.05)).sum()),
                                                               include_groups=False)})
    t["expected_false_positives"] = t["candidates"] * null_size
    t["qualifying_minus_expected"] = t["qualifying"] - t["expected_false_positives"]
    return t.reset_index()


def select_pairs(screen, n_slots=20, rank_by="p"):
    """Rank qualifying pairs within each cohort and keep the top n_slots.

    rank_by='p'  : ascending EG p-value (headline)
    rank_by='ssd': ascending sum of squared deviations (RLF 2016 robustness variant)
    Ties are broken by (min permno, max permno). Adds columns rank / slot / selected and a
    Benjamini-Hochberg q-value on p_pair = min(1, 2p) (diagnostic only, never used to select).
    """
    s = screen.copy()
    s["pmin"] = s[["permno_A", "permno_B"]].min(axis=1)
    s["pmax"] = s[["permno_A", "permno_B"]].max(axis=1)
    # min(p_ij, p_ji) is not a valid p-value (picking the better direction doubles the false-positive
    # rate), so the FDR diagnostic uses the Bonferroni-corrected pair p-value 2 * min(p_ij, p_ji).
    s["p_pair"] = (2 * s["p"]).clip(upper=1.0)
    s["q_bh"] = s.groupby("period_id")["p_pair"].transform(lambda p: multipletests(p, method="fdr_bh")[1])
    s["rank"] = np.nan
    q = s[s["qualifies"]].sort_values(["period_id", rank_by, "pmin", "pmax"])
    q_rank = q.groupby("period_id").cumcount() + 1
    s.loc[q.index, "rank"] = q_rank
    s["selected"] = s["rank"].le(n_slots)
    s.loc[s["qualifies"] & ~s["selected"], "reject_reason"] = f"qualified, not in top {n_slots}"
    s["slot"] = s["rank"].where(s["selected"]).astype("Int64")
    return s.drop(columns=["pmin", "pmax"])
