"""Walk-forward trading engine (spec.md Sections 6.4 and 6.5).

Every selected pair runs its own independent book (two pairs sharing a stock never
interact), following the exact five-step daily loop of the spec:

  1. book today's mark-to-market return of the position held overnight;
  2. if either leg delists today: pay exit cost, close, retire the pair;
  3. fill yesterday's queued order at today's close (one-day execution lag), pay cost;
  4. on the last day of the trading period: force-close and stop;
  5. look at today's z-score and queue an order for tomorrow's close.

Slot return of an open position, per $1 of slot capital:
    r_t = pos * (w_A * ret_A,t - w_B * ret_B,t),  w_A = 1/(1+gamma),  w_B = gamma/(1+gamma)
Portfolio excess return: R_p,t = (1/20) * sum of the 20 slot returns (idle slots earn 0).
"""
import numpy as np
import pandas as pd


def trade_pair(log_a, log_b, ret_a, ret_b, del_a, del_b, gamma, c, sigma,
               entry_z=2.0, exit_z=0.0, stop_z=4.0, cost_per_leg=0.0005):
    """Simulate one pair over one trading period (arrays of length K, aligned by day).

    Returns (slot_ret, cost, exposed, trades) where slot_ret is net of costs, cost is the
    cost charged each day, exposed marks days with an overnight position, and trades is a
    list of dicts with day indices (entry_idx/exit_idx) and the exit reason.
    sigma is a number (headline: frozen formation sd) or, for the post-baseline exploratory
    volatility experiment only, an array of length K with the sd known at each day's close.
    """
    K = len(ret_a)
    w_a, w_b = 1.0 / (1.0 + gamma), gamma / (1.0 + gamma)
    one_way = cost_per_leg * (w_a + w_b)          # = 5 bps of slot capital per one-way trade
    slot_ret, cost = np.zeros(K), np.zeros(K)
    exposed = np.zeros(K, dtype=bool)
    trades, open_trade = [], None
    pos, pending, pending_reason, pending_retire, retired = 0, None, None, False, False
    z_prev = np.nan

    def close(idx, reason, leg=None):
        open_trade.update(exit_idx=idx, exit_reason=reason, delisted_leg=leg)
        trades.append(open_trade)

    for idx in range(K):
        # Step 1: mark-to-market of the overnight position
        if pos != 0:
            if np.isnan(ret_a[idx]) or np.isnan(ret_b[idx]):
                raise ValueError(f"open position but missing return on day {idx}")
            slot_ret[idx] = pos * (w_a * ret_a[idx] - w_b * ret_b[idx])
            exposed[idx] = True

        # Step 2: a leg delists today -> close both legs at today's close, retire the pair
        if del_a[idx] or del_b[idx]:
            if pos != 0:
                slot_ret[idx] -= one_way
                cost[idx] += one_way
                close(idx, "delisting", "A" if del_a[idx] else "B")
                pos = 0
            break   # the pair is finished for this cohort; remaining days stay at 0

        # Step 3: fill the order queued yesterday at today's close
        if pending is not None:
            slot_ret[idx] -= one_way
            cost[idx] += one_way
            if pos == 0 and pending != 0:
                open_trade = {"signal_idx": idx - 1, "entry_idx": idx, "direction": pending,
                              "z_signal": z_prev}
            elif pos != 0 and pending == 0:
                close(idx, pending_reason)
            pos, pending, pending_reason = pending, None, None
            if pending_retire:
                retired, pending_retire = True, False

        # Step 4: last day of the trading period -> force-close
        if idx == K - 1:
            if pos != 0:
                slot_ret[idx] -= one_way
                cost[idx] += one_way
                close(idx, "period_end")
                pos = 0
            break

        # Step 5: observe z at today's close, queue an order for tomorrow's close
        if retired:
            continue
        sig = sigma[idx] if np.ndim(sigma) else sigma
        z = (log_a[idx] - gamma * log_b[idx] - c) / sig
        z_prev = z
        if np.isnan(z):
            continue
        if pos == +1:                                   # long spread: long A, short B
            if z >= exit_z:
                pending, pending_reason = 0, "profit_exit"
            elif z <= -stop_z:
                pending, pending_reason, pending_retire = 0, "stop_loss", True
        elif pos == -1:                                 # short spread: short A, long B
            if z <= -exit_z:
                pending, pending_reason = 0, "profit_exit"
            elif z >= stop_z:
                pending, pending_reason, pending_retire = 0, "stop_loss", True
        elif idx <= K - 3:                              # flat: entry only if >= 1 holding day remains
            if -stop_z < z <= -entry_z:
                pending, pending_reason = +1, "entry"
            elif entry_z <= z < stop_z:
                pending, pending_reason = -1, "entry"
    return slot_ret, cost, exposed, trades


def run_backtest(wide, cohorts, selected, n_slots=20, entry_z=2.0, exit_z=0.0, stop_z=4.0,
                 cost_per_leg=0.0005, sigma_path=None):
    """Trade every selected pair of every cohort and aggregate into 20 slots.

    `selected` = rows of select_pairs() with selected == True.
    `sigma_path` (exploratory only): function(pair_row, cohort_row, days) -> daily sd array;
    None = the frozen formation sd (headline).
    Returns dict with daily portfolio returns, slot matrices and the trade ledger.
    """
    cal = wide["ret"].index
    slot_frames, cost_frames, exp_frames, trades = [], [], [], []
    for _, co in cohorts.iterrows():
        days = cal[(cal >= co["trade_start"]) & (cal <= co["trade_end"])]
        K = len(days)
        slot_ret = np.zeros((K, n_slots))
        slot_cost = np.zeros((K, n_slots))
        slot_exp = np.zeros((K, n_slots), dtype=bool)
        for _, pr in selected[selected["period_id"] == co["period_id"]].iterrows():
            a, b, k = pr["permno_A"], pr["permno_B"], int(pr["slot"]) - 1
            get = lambda m, p: wide[m][p].reindex(days).to_numpy()
            r, cst, ex, tr = trade_pair(
                get("logtr", a), get("logtr", b), get("ret", a), get("ret", b),
                get("delisted", a).astype(bool), get("delisted", b).astype(bool),
                pr["gamma"], pr["c"], pr["sigma"] if sigma_path is None else sigma_path(pr, co, days),
                entry_z, exit_z, stop_z, cost_per_leg)
            slot_ret[:, k], slot_cost[:, k], slot_exp[:, k] = r, cst, ex
            for t in tr:
                i0, i1 = t["entry_idx"], t["exit_idx"]
                trades.append({
                    "period_id": co["period_id"], "slot": k + 1,
                    "permno_A": a, "permno_B": b, "ticker_A": pr["ticker_A"], "ticker_B": pr["ticker_B"],
                    "gsubind": pr["gsubind_A"], "p": pr["p"], "gamma": pr["gamma"],
                    "direction": t["direction"], "z_signal": t["z_signal"],
                    "signal_date": days[t["signal_idx"]], "entry_date": days[i0],
                    "exit_date": days[i1], "exit_reason": t["exit_reason"],
                    "delisted_leg": t["delisted_leg"], "holding_days": i1 - i0,
                    "ret_trade": float(np.prod(1.0 + r[i0:i1 + 1]) - 1.0),
                    "ret_trade_gross": float(np.prod(1.0 + r[i0:i1 + 1] + cst[i0:i1 + 1]) - 1.0),
                    "pnl_port": float(r[i0:i1 + 1].sum() / n_slots),
                    "cost_port": float(cst[i0:i1 + 1].sum() / n_slots),
                })
        cols = range(1, n_slots + 1)
        slot_frames.append(pd.DataFrame(slot_ret, index=days, columns=cols))
        cost_frames.append(pd.DataFrame(slot_cost, index=days, columns=cols))
        exp_frames.append(pd.DataFrame(slot_exp, index=days, columns=cols))

    slots = pd.concat(slot_frames)
    costs = pd.concat(cost_frames)
    if slots.index.duplicated().any():
        raise ValueError("cohort trading periods overlap")
    trades = pd.DataFrame(trades)
    return {
        "R": slots.mean(axis=1).rename("R_p"),                       # net excess return
        "R_gross": (slots + costs).mean(axis=1).rename("R_p_gross"),
        "slots": slots, "costs": costs, "exposed": pd.concat(exp_frames),
        "trades": trades,
    }
