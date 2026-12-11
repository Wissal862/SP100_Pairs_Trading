"""Performance evaluation and tear sheet (spec.md Section 7).

R_p,t (from backtest.py) is already an EXCESS return over the risk-free rate: the fund
holds its capital in T-bills and each of the 20 slots runs a self-financing long-short
book. So the Sharpe ratio is mean(R_p) / std(R_p) * sqrt(252) with NO rf subtracted again.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
import pandas as pd
import statsmodels.api as sm

DAYS = 252
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
SUBPERIODS = {"2006-2015": [("2006-01-01", "2015-12-31")], "2016-2025": [("2016-01-01", "2025-12-31")]}
REGIMES = {"GFC 2008-2009": [("2008-01-01", "2009-12-31")],
           "COVID 2020": [("2020-01-01", "2020-12-31")],
           "All other years": [("2006-01-01", "2007-12-31"), ("2010-01-01", "2019-12-31"),
                               ("2021-01-01", "2025-12-31")]}
EXIT_REASONS = ["profit_exit", "stop_loss", "period_end", "delisting"]


# ---------------------------------------------------------------------------
# Portfolio-level statistics
# ---------------------------------------------------------------------------
def drawdown_info(R):
    E = (1 + R).cumprod()
    peak = E.cummax()
    dd = E / peak - 1
    trough = dd.idxmin()
    peak_date = E.loc[:trough].idxmax()
    after = E.loc[trough:]
    rec = after[after >= E.loc[peak_date]]
    recovery = rec.index[0] if len(rec) else None
    # longest time under water (trading days from a peak to the next new high, or to the end)
    under = (dd < 0).astype(int).to_numpy()
    longest = run = 0
    for u in under:
        run = run + 1 if u else 0
        longest = max(longest, run)
    return {"max_dd": float(dd.min()), "dd_peak": peak_date, "dd_trough": trough,
            "dd_recovery": recovery if recovery is not None else "unrecovered",
            "longest_dd_days": int(longest)}, dd


def perf_stats(R, rf=None, spy=None):
    """Headline metrics of a daily excess-return series (spec 7.1)."""
    R = R.dropna()
    T = len(R)
    E = float((1 + R).prod())
    sd = R.std(ddof=1)
    out = {"start": R.index[0].date(), "end": R.index[-1].date(), "days": T,
           "excess_cagr": E ** (DAYS / T) - 1, "ann_vol": sd * np.sqrt(DAYS),
           "sharpe": R.mean() / sd * np.sqrt(DAYS) if sd > 0 else 0.0,
           "total_excess_return": E - 1}
    out.update(drawdown_info(R)[0])
    if rf is not None:
        rf_t = rf.reindex(R.index).fillna(0.0)
        out["total_cagr_with_rf"] = float((1 + R + rf_t).prod()) ** (DAYS / T) - 1
    if spy is not None and rf is not None:
        spy_ex = (spy - rf.reindex(spy.index).fillna(0.0)).reindex(R.index)
        ok = spy_ex.notna()
        fit = sm.OLS(R[ok], sm.add_constant(spy_ex[ok])).fit()
        out.update(beta_spy=float(fit.params.iloc[1]), alpha_ann=float(fit.params.iloc[0] * DAYS),
                   alpha_tstat=float(fit.tvalues.iloc[0]), corr_spy=float(R[ok].corr(spy_ex[ok])))
    return out


def slice_dates(s, ranges):
    return pd.concat([s.loc[a:b] for a, b in ranges])


def trade_stats(trades, exposed, n_cohorts, n_selected):
    n = len(trades)
    if n == 0:
        return {"trades": 0, "avg_selected_pairs": n_selected / max(n_cohorts, 1),
                "slot_utilization": 0.0}
    years = len(exposed) / DAYS
    return {
        "trades": n, "trades_per_year": n / years,
        "avg_selected_pairs": n_selected / n_cohorts,
        "slot_utilization": float(exposed.to_numpy().mean()),
        "hit_rate": float((trades["ret_trade"] > 0).mean()),
        "mean_trade_ret": float(trades["ret_trade"].mean()),
        "median_trade_ret": float(trades["ret_trade"].median()),
        "mean_holding_days": float(trades["holding_days"].mean()),
        "median_holding_days": float(trades["holding_days"].median()),
        "stop_rate": float((trades["exit_reason"] == "stop_loss").mean()),
    }


def net_exposure_financing(trades, index, rf, n_slots=20):
    """Check on spec shortcut 9 (the headline is NOT changed by this).

    With gamma != 1 an open slot is net long/short pos * (w_A - w_B) = pos * (1-gamma)/(1+gamma)
    dollars. If that imbalance is financed at the risk-free rate, the exact excess return of the
    slot is pos*(w_A r_A - w_B r_B) - pos*(w_A - w_B)*rf. The spec's formula (and our headline)
    omits the last term; this returns the daily portfolio-level size of the omitted term.
    """
    adj = pd.Series(0.0, index=index)
    rf_t = rf.reindex(index).fillna(0.0)
    pos = {d: i for i, d in enumerate(index)}
    vals = np.zeros(len(index))
    for t in trades.itertuples():
        net = t.direction * (1 - t.gamma) / (1 + t.gamma)
        vals[pos[t.entry_date] + 1: pos[t.exit_date] + 1] -= net / n_slots   # exposed days (entry, exit]
    adj[:] = vals * rf_t.to_numpy()
    return adj


def exit_reason_table(trades):
    rows = []
    for reason in EXIT_REASONS:
        t = trades[trades["exit_reason"] == reason] if len(trades) else trades
        rows.append({"exit_reason": reason, "trades": len(t),
                     "pct_of_trades": len(t) / max(len(trades), 1),
                     "hit_rate": (t["ret_trade"] > 0).mean() if len(t) else np.nan,
                     "mean_ret_trade": t["ret_trade"].mean() if len(t) else np.nan,
                     "median_ret_trade": t["ret_trade"].median() if len(t) else np.nan,
                     "mean_holding_days": t["holding_days"].mean() if len(t) else np.nan,
                     "sum_pnl_port": t["pnl_port"].sum() if len(t) else 0.0})
    return pd.DataFrame(rows)


def diversification(slots, cohorts):
    """Spec 7.3: average slot Sharpe, mean pairwise slot correlation, predicted vs realised."""
    sd = slots.std(ddof=1)
    sr_k = (slots.mean() / sd.replace(0, np.nan) * np.sqrt(DAYS)).fillna(0.0)
    C = slots.corr().fillna(0.0).to_numpy()
    N = slots.shape[1]
    rho = C[np.triu_indices(N, 1)].mean()
    sr_bar = sr_k.mean()
    R = slots.mean(axis=1)
    within = []
    for _, co in cohorts.iterrows():
        s = slots.loc[co["trade_start"]:co["trade_end"]]
        s = s.loc[:, s.std() > 0]
        if s.shape[1] >= 2:
            c = s.corr().to_numpy()
            within.append(c[np.triu_indices(s.shape[1], 1)].mean())
    return {"avg_slot_sharpe": sr_bar, "rho_bar": rho,
            "sharpe_predicted": sr_bar * np.sqrt(N / (1 + (N - 1) * rho)) if 1 + (N - 1) * rho > 0 else np.nan,
            "sharpe_realized": R.mean() / R.std() * np.sqrt(DAYS),
            "rho_bar_within_cohort": float(np.mean(within)) if within else np.nan}, sr_k


def cohort_table(R, cohorts, trades, selected):
    rows = []
    for _, co in cohorts.iterrows():
        r = R.loc[co["trade_start"]:co["trade_end"]]
        t = trades[trades["period_id"] == co["period_id"]] if len(trades) else trades
        rows.append({"period_id": co["period_id"], "cohort_return": float((1 + r).prod() - 1),
                     "sharpe": r.mean() / r.std() * np.sqrt(DAYS) if r.std() > 0 else 0.0,
                     "pairs_selected": int((selected["period_id"] == co["period_id"]).sum()),
                     "trades": len(t), "stop_losses": int((t["exit_reason"] == "stop_loss").sum()) if len(t) else 0})
    return pd.DataFrame(rows)


def window_table(R, trades, exposed, windows, rf=None, spy=None):
    """Sub-period / regime table. MaxDD for multi-block windows = worst block."""
    rows = []
    for name, ranges in windows.items():
        r = slice_dates(R, ranges)
        if len(r) < 2:
            continue
        st = perf_stats(r, rf, spy)
        st["max_dd"] = min(drawdown_info(R.loc[a:b])[0]["max_dd"] for a, b in ranges if len(R.loc[a:b]))
        st["ann_geo_excess_return"] = st.pop("excess_cagr")
        if len(trades):
            inside = pd.Series(False, index=trades.index)
            for a, b in ranges:
                inside |= trades["exit_date"].between(pd.Timestamp(a), pd.Timestamp(b))
            t = trades[inside]
        else:
            t = trades
        st.update(trades=len(t), hit_rate=(t["ret_trade"] > 0).mean() if len(t) else np.nan,
                  stop_rate=(t["exit_reason"] == "stop_loss").mean() if len(t) else np.nan,
                  slot_utilization=float(slice_dates(exposed, ranges).to_numpy().mean()))
        rows.append({"window": name, **{k: st[k] for k in [
            "days", "ann_geo_excess_return", "ann_vol", "sharpe", "max_dd", "beta_spy", "trades",
            "hit_rate", "stop_rate", "slot_utilization"] if k in st}})
    return pd.DataFrame(rows)


def delisting_table(trades, delists, R):
    if len(trades) == 0:
        return pd.DataFrame()
    t = trades[trades["exit_reason"] == "delisting"].copy()
    if t.empty:
        return t
    t["delisted_permno"] = np.where(t["delisted_leg"] == "A", t["permno_A"], t["permno_B"])
    cols = [c for c in ["permno", "delactiontype", "delreasontype", "delpaymenttype"] if c in delists]
    return t.merge(delists[cols].drop_duplicates("permno"), left_on="delisted_permno",
                   right_on="permno", how="left").drop(columns="permno")


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------
def _style(ax, title, ylabel, watermark):
    ax.set_title(title, loc="left", fontsize=11, color=INK)
    ax.set_ylabel(ylabel, color=INK2)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.tick_params(colors=INK2)
    ax.set_axisbelow(True)
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    for s in ["left", "bottom"]:
        ax.spines[s].set_color(INK2)
    if watermark:
        ax.text(0.5, 0.5, watermark, transform=ax.transAxes, ha="center", va="center",
                fontsize=22, color="#cc0000", alpha=0.25, rotation=20)


def save_figures(res, rf, cohort_tab, exit_tab, selection, out_dir, watermark="", null_size=None):
    R, Rg = res["R"], res["R_gross"]
    rf_t = rf.reindex(R.index).fillna(0.0)
    figs = {}

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot((1 + Rg).cumprod(), color=ORANGE, lw=1.5, label="Excess return, before costs")
    ax.plot((1 + R).cumprod(), color=BLUE, lw=2, label="Excess return, after 5 bp/leg costs")
    ax.plot((1 + R + rf_t).cumprod(), color=AQUA, lw=1.5, label="Total return incl. T-bill rate")
    ax.axhline(1, color=INK2, lw=0.8)
    ax.legend(frameon=False, fontsize=9)
    _style(ax, "Growth of $1, 20-slot pairs portfolio", "Value of $1", watermark)
    figs["fig1_equity_curve.png"] = fig

    fig, ax = plt.subplots(figsize=(8, 2.8))
    dd = drawdown_info(R)[1]
    ax.fill_between(dd.index, dd.to_numpy(), 0, color=BLUE, alpha=0.35, lw=0)
    ax.plot(dd, color=BLUE, lw=1)
    _style(ax, "Drawdown of excess-return equity curve (after costs)", "Drawdown", watermark)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    figs["fig2_drawdown.png"] = fig

    fig, ax = plt.subplots(figsize=(9, 3.6))
    v = cohort_tab["cohort_return"].to_numpy()
    ax.bar(range(len(v)), v, color=np.where(v >= 0, BLUE, ORANGE), width=0.8)
    ax.axhline(0, color=INK2, lw=0.8)
    ax.set_xticks(range(0, len(v), 2))
    ax.set_xticklabels(cohort_tab["period_id"].iloc[::2], rotation=90, fontsize=8)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    _style(ax, "Excess return of each 6-month cohort (after costs)", "Cohort return", watermark)
    figs["fig3_cohort_returns.png"] = fig

    fig, ax = plt.subplots(figsize=(6, 2.8))
    e = exit_tab.iloc[::-1]
    vals = e["sum_pnl_port"].to_numpy()
    labels = [f"{r} ({n} trades)" for r, n in zip(e["exit_reason"], e["trades"])]
    ax.barh(labels, vals, color=[BLUE if x >= 0 else ORANGE for x in vals], height=0.6)
    ax.axvline(0, color=INK2, lw=0.8)
    ax.set_axisbelow(True)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    _style(ax, "Summed P&L contribution by exit reason (share of initial capital)", "", watermark)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID)
    figs["fig4_exit_reasons.png"] = fig

    fig, ax = plt.subplots(figsize=(9, 3.4))
    g = selection.groupby("period_id")
    x = np.arange(g.ngroups)
    ax.plot(x, g.size().to_numpy(), color=INK2, lw=1.5, marker="o", ms=3, label="Candidate pairs (same sub-industry)")
    ax.plot(x, g["qualifies"].sum().to_numpy(), color=ORANGE, lw=5, marker="o", ms=6, label="Pass EG p < 0.05, gamma > 0")
    ax.plot(x, g["selected"].sum().to_numpy(), color=BLUE, lw=2, marker="o", ms=3, label="Selected (max 20)")
    if null_size is not None:
        ax.plot(x, g.size().to_numpy() * null_size, color=AQUA, lw=1.5, ls="--",
                label=f"Expected to pass by chance ({null_size:.1%} of candidates)")
    ax.set_xticks(x[::2])
    ax.set_xticklabels(list(g.groups)[::2], rotation=90, fontsize=8)
    ax.legend(frameon=False, fontsize=8)
    _style(ax, "Pair screening funnel per cohort", "Number of pairs", watermark)
    figs["fig5_selection_funnel.png"] = fig

    for name, f in figs.items():
        f.savefig(out_dir / name, dpi=200, bbox_inches="tight")
        plt.close(f)
    return list(figs)


# ---------------------------------------------------------------------------
# Everything at once
# ---------------------------------------------------------------------------
def make_tear_sheet(res, selection, cohorts, rf, spy, delists, out_dir, watermark="", null_size=None):
    out_dir.mkdir(parents=True, exist_ok=True)
    R, trades, exposed = res["R"], res["trades"], res["exposed"]
    sel = selection[selection["selected"]]

    head = perf_stats(R, rf, spy)
    gross = perf_stats(res["R_gross"], rf, spy)
    head.update(trade_stats(trades, exposed, len(cohorts), len(sel)))
    div, sr_k = diversification(res["slots"], cohorts)
    head.update(div)
    head["gross_excess_cagr"] = gross["excess_cagr"]
    head["gross_sharpe"] = gross["sharpe"]
    head["annual_cost_drag"] = res["costs"].mean(axis=1).mean() * DAYS
    if len(trades):
        fin = net_exposure_financing(trades, R.index, rf)
        chk = perf_stats(R + fin)
        head["check_net_financing_ann"] = fin.mean() * DAYS
        head["check_sharpe_incl_net_financing"] = chk["sharpe"]
        head["check_excess_cagr_incl_net_financing"] = chk["excess_cagr"]
    headline = pd.Series(head, name="value").to_frame()

    exit_tab = exit_reason_table(trades)
    coh = cohort_table(R, cohorts, trades, sel)
    sub = window_table(R, trades, exposed, SUBPERIODS, rf, spy)
    reg = window_table(R, trades, exposed, REGIMES, rf, spy)
    gvn = pd.DataFrame([{"series": "gross (before costs)", **{k: gross[k] for k in ["excess_cagr", "ann_vol", "sharpe", "max_dd"]}},
                        {"series": "net (after costs)", **{k: head[k] for k in ["excess_cagr", "ann_vol", "sharpe", "max_dd"]}}])
    cols = ["period_id", "slot", "ticker_A", "ticker_B", "permno_A", "permno_B", "gsubind", "gamma",
            "entry_date", "exit_date", "holding_days", "exit_reason", "ret_trade", "pnl_port"]
    best = trades.nlargest(10, "ret_trade")[cols] if len(trades) else trades
    worst = trades.nsmallest(10, "ret_trade")[cols] if len(trades) else trades

    tables = {
        "headline_metrics.csv": headline, "gross_vs_net.csv": gvn, "exit_reasons.csv": exit_tab,
        "cohort_table.csv": coh, "subperiods.csv": sub, "regimes.csv": reg,
        "top10_trades.csv": best, "bottom10_trades.csv": worst,
        "slot_sharpes.csv": sr_k.rename("sharpe").to_frame(),
        "delisting_trades.csv": delisting_table(trades, delists, R),
        "trade_ledger.csv": trades,
        "pair_selection_diagnostics.csv": selection,
        "daily_returns.csv": pd.DataFrame({"R_p_net": R, "R_p_gross": res["R_gross"],
                                           "rf": rf.reindex(R.index), "spy": spy.reindex(R.index),
                                           "active_slots": exposed.sum(axis=1)}),
        "daily_slot_returns.csv": res["slots"],
    }
    for name, df in tables.items():
        df.to_csv(out_dir / name, index=name in {"headline_metrics.csv", "daily_returns.csv",
                                                 "daily_slot_returns.csv", "slot_sharpes.csv"})
    figs = save_figures(res, rf, coh, exit_tab, selection, out_dir, watermark, null_size)
    return headline, tables, figs
