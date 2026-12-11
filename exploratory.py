"""POST-BASELINE EXPLORATORY EXPERIMENTS (not part of the locked analysis).

Run after the locked baseline (`python main.py`), motivated by its results and by the
methodological options Prof. Conklin mentioned in our first meeting. Each experiment changes
ONE thing relative to the headline; nothing here replaces the headline, the locked
robustness table, or any constant in pairs/common.py.

  1. Spread volatility: frozen formation sd (headline) vs trailing 90-day sd vs EWMA sd
  2. Universe size: top 100 (headline) vs top 200 vs all eligible S&P 500 companies
  3. Entry threshold: 1, 1.5, 2 (headline), 2.5, 3 standard deviations
  4. Stop-loss diagnostic: what stopped-out spreads do after the exit (+ a no-stop counterfactual)
  5. Pair characteristics: market-cap similarity and mean-reversion speed beyond the p-value

Usage:  python exploratory.py        (needs the WRDS files in data/raw/; about 20-30 minutes)
Output: output/exploratory/
"""
import sys
import time

import numpy as np
import pandas as pd
import statsmodels.api as sm

from pairs import backtest, data_prep, selection
from pairs.common import DATA_RAW, FIRST_TRADE_YEAR, FORMATION_MONTHS, LAST_TRADE_YEAR, OUTPUT
from pairs.robustness import summarize

OUT = OUTPUT / "exploratory"
ROLL_DAYS = 90          # the 90-day window mentioned in the meeting
EWMA_LAMBDA = 0.94      # RiskMetrics (1996) daily decay factor; the meeting named no value


# ---------------------------------------------------------------------------
# Helpers (each one is small enough to check by hand; see tests/test_exploratory.py)
# ---------------------------------------------------------------------------
def spread_sd_path(wide, pr, co, days, method):
    """Daily sd of the spread e_t = log A - gamma log B - c, using data up to each day's close.

    The series starts at the formation start, so the window is already full on day 1 of trading.
    The signal is still executed one day later by the engine, so no future data is used."""
    e = (wide["logtr"].loc[co["form_start"]:co["trade_end"], pr["permno_A"]]
         - pr["gamma"] * wide["logtr"].loc[co["form_start"]:co["trade_end"], pr["permno_B"]] - pr["c"])
    if method == "rolling":
        sd = e.rolling(ROLL_DAYS).std()
    else:
        sd = e.ewm(alpha=1 - EWMA_LAMBDA, adjust=False).std()
    return sd.reindex(days).to_numpy()


def half_life(resid):
    """Half-life (days) from the AR(1) regression  e_t - e_{t-1} = a + b e_{t-1}.
    Infinite when the spread shows no pull back to its mean (b >= 0)."""
    resid = np.asarray(resid, float)
    b = np.polyfit(resid[:-1], np.diff(resid), 1)[0]
    return float(-np.log(2) / np.log1p(b)) if -1 < b < 0 else np.inf


def after_stop(z, ret_a, ret_b, delisted, gamma, direction, exit_idx, exit_z=0.0):
    """What a stopped-out spread does for the rest of the trading period.

    converged: z later returns to the exit level (direction * z >= exit_z) before the period ends.
    hold_ret : gross return had the position been kept until the convergence exit (filled the day
               after the signal, like the engine) or until the period end / a delisting."""
    K = len(z)
    w_a, w_b = 1 / (1 + gamma), gamma / (1 + gamma)
    conv_idx, end = None, K - 1
    for t in range(exit_idx + 1, K):
        if delisted[t]:
            end = t
            break
        if direction * z[t] >= exit_z:
            conv_idx, end = t, min(t + 1, K - 1)
            break
    path = direction * (w_a * ret_a[exit_idx + 1:end + 1] - w_b * ret_b[exit_idx + 1:end + 1])
    rest = z[exit_idx + 1:]
    rest = rest[~np.isnan(rest)]
    return {"converged": conv_idx is not None,
            "days_to_converge": conv_idx - exit_idx if conv_idx is not None else np.nan,
            "hold_ret": float(np.prod(1 + path) - 1) if len(path) else 0.0,
            "z_at_period_end": float(rest[-1]) if len(rest) else np.nan,
            "worst_z_after_exit": float(np.min(direction * rest)) if len(rest) else np.nan}


def keep_only(sel, mask, label):
    """Re-select pairs after restricting which pairs may qualify (other rules unchanged)."""
    s = sel.drop(columns=["rank", "selected", "slot", "q_bh", "p_pair", "pmin", "pmax"], errors="ignore").copy()
    s.loc[s["reject_reason"].str.startswith("qualified"), "reject_reason"] = ""
    s["qualifies"] = s["qualifies"] & mask
    s.loc[~mask & (s["reject_reason"] == ""), "reject_reason"] = label
    return selection.select_pairs(s)


def row(experiment, name, sel, cohorts, wide, **kw):
    res = backtest.run_backtest(wide, cohorts, sel[sel["selected"]], **kw)
    out = summarize(name, sel, res, cohorts)
    print(f"    {name:<45s} trades {out['total_trades']:5d}  excess CAGR {out['excess_cagr']:7.2%}  "
          f"Sharpe {out['sharpe']:6.2f}")
    return {"experiment": experiment, **out}, res


# ---------------------------------------------------------------------------
def main():
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    if data_prep.missing_raw_files(DATA_RAW):
        sys.exit("WRDS files missing in data/raw/. Exploratory experiments run on real data only.")

    print("Loading data and rebuilding cohorts ...")
    raw = data_prep.load_raw(DATA_RAW)
    panel, _, _ = data_prep.build_panel(raw["dsf"], raw["delists"])
    calendar = data_prep.trading_calendar(raw["dsf"])
    wide = data_prep.to_wide(panel, calendar)
    cohorts = data_prep.make_cohorts(calendar, "semi", FORMATION_MONTHS, FIRST_TRADE_YEAR, LAST_TRADE_YEAR)

    print("Building the all-eligible universe and screening every same-sub-industry pair once ...")
    universe, _ = data_prep.build_universe(cohorts, raw["dsf"], raw["sp500"], raw["ccm"], raw["hgic"], size=10_000)
    screen = selection.screen_all(wide, cohorts, universe, "gsubind", verbose=False)
    rank = universe.set_index(["period_id", "permno"])["cap_rank"]
    cap = universe.set_index(["period_id", "permno"])["company_cap"]
    for leg in "AB":
        idx = pd.MultiIndex.from_frame(screen[["period_id", f"permno_{leg}"]])
        screen[f"cap_rank_{leg}"] = rank.reindex(idx).to_numpy()
        screen[f"company_cap_{leg}"] = cap.reindex(idx).to_numpy()
    screen = add_characteristics(screen, wide, cohorts)
    top = lambda n: screen[(screen["cap_rank_A"] <= n) & (screen["cap_rank_B"] <= n)].copy()
    base = selection.select_pairs(top(100))

    rows = []
    # --- guard: the top-100 subset must reproduce the locked headline exactly -------------------
    print("Experiment 2 - universe size (also checks the headline is reproduced)")
    r, base_res = row("2 Universe size", "Top 100 (headline)", base, cohorts, wide)
    locked = pd.read_csv(OUTPUT / "headline_metrics.csv", index_col=0)["value"]
    if abs(r["sharpe"] - float(locked["sharpe"])) > 1e-9 or r["total_trades"] != int(float(locked["trades"])):
        raise AssertionError("top-100 run does not reproduce output/headline_metrics.csv")
    rows.append(r)
    rows.append(row("2 Universe size", "Top 200", selection.select_pairs(top(200)), cohorts, wide)[0])
    rows.append(row("2 Universe size", "All eligible S&P 500", selection.select_pairs(screen), cohorts, wide)[0])

    print("Experiment 1 - spread volatility estimate (entry stays at 2 sd)")
    rows.append({**r, "experiment": "1 Spread volatility", "variant": "Frozen formation sd (headline)"})
    for name, method in [(f"Trailing {ROLL_DAYS}-day sd", "rolling"), (f"EWMA sd (lambda = {EWMA_LAMBDA})", "ewma")]:
        path = lambda pr, co, days, m=method: spread_sd_path(wide, pr, co, days, m)
        rows.append(row("1 Spread volatility", name, base, cohorts, wide, sigma_path=path)[0])

    print("Experiment 3 - entry threshold (exit 0, stop 4 unchanged)")
    for ez in [1.0, 1.5, 2.0, 2.5, 3.0]:
        if ez == 2.0:
            rows.append({**r, "experiment": "3 Entry threshold", "variant": "Entry 2.0 sd (headline)"})
        else:
            rows.append(row("3 Entry threshold", f"Entry {ez} sd", base, cohorts, wide, entry_z=ez)[0])

    print("Experiment 4 - stop-loss diagnostic")
    rows.append({**r, "experiment": "4 Stop-loss", "variant": "Stop at 4 sd (headline)"})
    rows.append(row("4 Stop-loss", "No stop-loss (counterfactual, diagnostic only)", base, cohorts, wide,
                    stop_z=np.inf)[0])
    stops = stop_loss_diagnostic(base_res["trades"], base, cohorts, wide)
    stops.to_csv(OUT / "stop_loss_after_exit.csv", index=False)
    summary = pd.Series({
        "stopped_trades": len(stops),
        "share_converged_later_in_period": stops["converged"].mean(),
        "median_days_to_converge": stops["days_to_converge"].median(),
        "share_beyond_stop_at_period_end": (stops["z_at_period_end"].abs() >= 4).mean(),
        "mean_hold_ret_if_kept": stops["hold_ret"].mean(),
        "median_hold_ret_if_kept": stops["hold_ret"].median(),
        "share_hold_ret_positive": (stops["hold_ret"] > 0).mean(),
        "mean_loss_at_stop": stops["ret_trade"].mean(),
    })
    summary.to_csv(OUT / "stop_loss_summary.csv")
    print(summary.to_string())

    print("Experiment 5 - pair characteristics beyond the p-value")
    chars = pair_characteristics(base, base_res, cohorts, wide)
    chars.to_csv(OUT / "pair_characteristics.csv", index=False)
    reg = characteristic_regression(chars)
    reg.to_csv(OUT / "pair_characteristics_regression.csv")
    print(reg.to_string())
    rows.append({**r, "experiment": "5 Pair characteristics", "variant": "All qualifying pairs (headline)"})
    q = base[base["qualifies"]]
    for col, lo_name, hi_name in [("cap_gap", "Similar size (cap gap <= cohort median)", "Dissimilar size"),
                                  ("half_life", "Fast reversion (half-life <= cohort median)", "Slow reversion")]:
        med = q.groupby("period_id")[col].transform("median")
        low = pd.Series(False, index=base.index)
        low.loc[q.index] = q[col] <= med
        high = pd.Series(False, index=base.index)
        high.loc[q.index] = q[col] > med
        rows.append(row("5 Pair characteristics", lo_name, keep_only(base, low, "other half"), cohorts, wide)[0])
        rows.append(row("5 Pair characteristics", hi_name, keep_only(base, high, "other half"), cohorts, wide)[0])

    table = pd.DataFrame(rows)
    table.to_csv(OUT / "exploratory_table.csv", index=False)
    print("\nPOST-BASELINE EXPLORATORY EXPERIMENTS (not part of the locked analysis)")
    print(table.to_string(index=False))
    print(f"\nDone in {time.time() - t0:.0f}s. Results in output/exploratory/")


def stop_loss_diagnostic(trades, sel, cohorts, wide):
    cal = wide["ret"].index
    pairs = sel[sel["selected"]].astype({"slot": int}).set_index(["period_id", "slot"])
    co_by_id = cohorts.set_index("period_id")
    out = []
    for _, t in trades[trades["exit_reason"] == "stop_loss"].iterrows():
        pr, co = pairs.loc[(t["period_id"], t["slot"])], co_by_id.loc[t["period_id"]]
        days = cal[(cal >= co["trade_start"]) & (cal <= co["trade_end"])]
        get = lambda m, p: wide[m][p].reindex(days).to_numpy()
        z = (get("logtr", t["permno_A"]) - pr["gamma"] * get("logtr", t["permno_B"]) - pr["c"]) / pr["sigma"]
        delisted = get("delisted", t["permno_A"]).astype(bool) | get("delisted", t["permno_B"]).astype(bool)
        d = after_stop(z, get("ret", t["permno_A"]), get("ret", t["permno_B"]), delisted, pr["gamma"],
                       t["direction"], days.get_loc(t["exit_date"]))
        out.append({"period_id": t["period_id"], "ticker_A": t["ticker_A"], "ticker_B": t["ticker_B"],
                    "exit_date": t["exit_date"], "ret_trade": t["ret_trade"],
                    "days_left_in_period": len(days) - 1 - days.get_loc(t["exit_date"]), **d})
    return pd.DataFrame(out)


def pair_characteristics(sel, res, cohorts, wide):
    """One row per selected pair: p, cap gap, half-life, and its trading-period outcome."""
    co_by_id = cohorts.set_index("period_id")
    tr = res["trades"]
    out = []
    for _, pr in sel[sel["selected"]].iterrows():
        co = co_by_id.loc[pr["period_id"]]
        slot = res["slots"].loc[co["trade_start"]:co["trade_end"], int(pr["slot"])]
        t = tr[(tr["period_id"] == pr["period_id"]) & (tr["slot"] == pr["slot"])]
        out.append({"period_id": pr["period_id"], "ticker_A": pr["ticker_A"], "ticker_B": pr["ticker_B"],
                    "p": pr["p"], "cap_gap": pr["cap_gap"], "half_life": pr["half_life"],
                    "pair_return": float(np.prod(1 + slot.to_numpy()) - 1), "trades": len(t),
                    "stopped": bool((t["exit_reason"] == "stop_loss").any())})
    return pd.DataFrame(out)


def characteristic_regression(chars):
    """OLS of each pair's trading-period return on p, size gap and log half-life (robust s.e.)."""
    d = chars[np.isfinite(chars["half_life"])].copy()
    X = sm.add_constant(pd.DataFrame({"p_value": d["p"], "cap_gap": d["cap_gap"],
                                      "log_half_life": np.log(d["half_life"])}))
    out = {}
    for y in ["pair_return", "stopped"]:
        fit = sm.OLS(d[y].astype(float), X).fit(cov_type="HC1")
        out[f"{y}_coef"], out[f"{y}_t"] = fit.params, fit.tvalues
    tab = pd.DataFrame(out)
    tab.loc["n_pairs"] = len(d)
    return tab


def add_characteristics(screen, wide, cohorts):
    """cap_gap = |ln(cap_A / cap_B)| on the rank date; half_life of the formation spread."""
    co_by_id = cohorts.set_index("period_id")
    screen["cap_gap"] = np.abs(np.log(screen["company_cap_A"] / screen["company_cap_B"]))
    hl = []
    for _, pr in screen.iterrows():
        if not pr["qualifies"]:
            hl.append(np.nan)
            continue
        co = co_by_id.loc[pr["period_id"]]
        form = wide["logtr"].loc[co["form_start"]:co["rank_date"]]
        hl.append(half_life((form[pr["permno_A"]] - pr["gamma"] * form[pr["permno_B"]] - pr["c"]).to_numpy()))
    screen["half_life"] = hl
    return screen


if __name__ == "__main__":
    main()
