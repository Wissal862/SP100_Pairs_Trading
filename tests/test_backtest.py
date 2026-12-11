"""Trading-engine tests with hand-calculated P&L (spec.md Section 6.4).

To make the arithmetic easy, most tests use gamma = 1, c = 0, sigma = 1, so the z-score is
just log A - log B, and we choose the log-index path directly to produce the z values we
want. The daily returns used for P&L are passed separately, so each number can be checked
on paper. Weights with gamma = 1: w_A = w_B = 0.5.
"""
import unittest

import numpy as np
import pandas as pd

from pairs.backtest import run_backtest, trade_pair

COST = 0.0005


def run(z, ret_a=None, ret_b=None, del_a=None, del_b=None, gamma=1.0):
    """z path -> log A = z, log B = 0 (so z_t = log A_t - gamma*0 - 0)."""
    K = len(z)
    ret_a = np.zeros(K) if ret_a is None else np.asarray(ret_a, float)
    ret_b = np.zeros(K) if ret_b is None else np.asarray(ret_b, float)
    del_a = np.zeros(K, bool) if del_a is None else np.asarray(del_a, bool)
    del_b = np.zeros(K, bool) if del_b is None else np.asarray(del_b, bool)
    return trade_pair(np.asarray(z, float), np.zeros(K), ret_a, ret_b, del_a, del_b,
                      gamma=gamma, c=0.0, sigma=1.0)


class TestSingleTradeByHand(unittest.TestCase):
    def test_short_spread_round_trip(self):
        # day:   0    1     2    3     4    5    6
        z =     [0, 2.5,  1.0, -0.5, 0.3, 0.1, 0.0]
        ra =    [0, 0.0,  0.01, -0.02, 0.0, 0, 0]
        rb =    [0, 0.0,  0.03, 0.01, 0.0, 0, 0]
        r, cost, exposed, trades = run(z, ra, rb)
        # day 1: z = 2.5 -> queue SHORT spread; day 2: fill at close (cost only, no P&L yet)
        self.assertAlmostEqual(r[1], 0.0)
        self.assertAlmostEqual(r[2], -COST)
        # day 3: hold short spread: -1 * (0.5*(-0.02) - 0.5*0.01) = +0.015 ; z = -0.5 <= 0 -> queue exit
        self.assertAlmostEqual(r[3], 0.015)
        # day 4: still exposed overnight (ret 0), exit fills at close -> -cost
        self.assertAlmostEqual(r[4], -COST)
        self.assertTrue(np.all(r[5:] == 0))
        self.assertEqual(len(trades), 1)
        t = trades[0]
        self.assertEqual((t["signal_idx"], t["entry_idx"], t["exit_idx"]), (1, 2, 4))
        self.assertEqual((t["direction"], t["exit_reason"]), (-1, "profit_exit"))
        # exposure only on days after the entry fill up to and including the exit fill
        self.assertEqual(list(np.where(exposed)[0]), [3, 4])
        # round trip costs exactly 10 bps of slot capital
        self.assertAlmostEqual(cost.sum(), 2 * COST)

    def test_long_spread_profits_when_A_outperforms(self):
        z = [-2.5, -1.0, -0.5, 0.5, 0.0, 0.0]
        ra = [0, 0, 0.04, 0, 0, 0]
        rb = [0, 0, 0.00, 0, 0, 0]
        r, _, _, trades = run(z, ra, rb)
        self.assertEqual(trades[0]["direction"], +1)
        # long spread = long A, short B: +1 * (0.5*0.04 - 0.5*0) = 0.02 on day 2
        self.assertAlmostEqual(r[2], 0.02)
        self.assertEqual(trades[0]["exit_reason"], "profit_exit")

    def test_hedge_ratio_weights(self):
        # gamma = 3 -> w_A = 0.25, w_B = 0.75 ; z = log A - 3 * log B with log B = 0
        z = [2.5, 1.0, 1.0, 1.0, 1.0, 1.0]
        ra = [0, 0, 0.02, 0, 0, 0]
        rb = [0, 0, 0.01, 0, 0, 0]
        r, _, _, _ = run(z, ra, rb, gamma=3.0)
        self.assertAlmostEqual(r[2], -1 * (0.25 * 0.02 - 0.75 * 0.01))


class TestTimingAndExits(unittest.TestCase):
    def test_one_day_execution_lag(self):
        z = [0, -2.2, -2.1, -2.0, -1.5, -1.0, -1.0, -1.0]
        _, _, exposed, trades = run(z)
        self.assertEqual(trades[0]["signal_idx"], 1)
        self.assertEqual(trades[0]["entry_idx"], 2)         # never the same day as the signal
        self.assertFalse(exposed[2])                          # first P&L day is the day after the fill
        self.assertTrue(exposed[3])

    def test_stop_loss_retires_pair(self):
        z = [-2.5, -3.0, -4.2, -3.0, -2.5, -2.5, -2.5, -2.5, -2.5, -2.5]
        r, _, _, trades = run(z)
        self.assertEqual(len(trades), 1)                      # no re-entry after the stop
        self.assertEqual(trades[0]["exit_reason"], "stop_loss")
        self.assertEqual(trades[0]["exit_idx"], 3)            # stop observed day 2, filled day 3
        self.assertTrue(np.all(r[4:] == 0))

    def test_no_entry_beyond_stop(self):
        _, _, _, trades = run([0, -4.5, -5.0, 0, 0, 0])
        self.assertEqual(trades, [])

    def test_forced_close_on_last_day(self):
        z = [0, 2.5, 2.0, 1.5, 1.5]
        r, cost, _, trades = run(z)
        self.assertEqual(trades[0]["exit_reason"], "period_end")
        self.assertEqual(trades[0]["exit_idx"], 4)
        self.assertAlmostEqual(r[4], -COST)
        self.assertAlmostEqual(cost.sum(), 2 * COST)

    def test_no_new_entry_in_last_two_days(self):
        # signal on day K-2 would fill on the last day and be closed the same day: not allowed
        _, _, _, trades = run([0, 0, 0, 2.5, 0])
        self.assertEqual(trades, [])
        _, _, _, trades = run([0, 0, 2.5, 0, 0])            # day K-3 is still allowed
        self.assertEqual(len(trades), 1)

    def test_exit_and_new_entry_never_on_same_day(self):
        z = [2.5, 1.0, -0.1, 2.6, 1.0, -1.0, 0, 0]
        _, _, _, trades = run(z)
        self.assertEqual(len(trades), 2)
        self.assertGreater(trades[1]["entry_idx"], trades[0]["exit_idx"])


class TestDelisting(unittest.TestCase):
    def test_delisting_closes_same_day_with_crsp_return(self):
        z = [2.5, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0]
        ra = [0, 0, 0, 0.01, 0, 0, 0]
        rb = [0, 0, 0, -0.60, np.nan, np.nan, np.nan]       # leg B: Lehman-style -60% on its 'Y' row
        db = [0, 0, 0, 1, 0, 0, 0]
        r, cost, _, trades = run(z, ra, rb, del_b=db)
        # short spread = short A, long B: -1 * (0.5*0.01 - 0.5*(-0.60)) - cost
        self.assertAlmostEqual(r[3], -(0.005 + 0.30) - COST)
        self.assertEqual(trades[0]["exit_reason"], "delisting")
        self.assertEqual(trades[0]["delisted_leg"], "B")
        self.assertTrue(np.all(r[4:] == 0))
        self.assertAlmostEqual(cost.sum(), 2 * COST)

    def test_delisting_while_flat_just_retires(self):
        z = [0, 2.5, 2.0, 2.0, 2.0]
        r, cost, _, trades = run(z, del_a=[0, 0, 1, 0, 0])   # pending entry is cancelled
        self.assertEqual(trades, [])
        self.assertEqual(cost.sum(), 0)

    def test_missing_return_with_open_position_fails_loudly(self):
        with self.assertRaises(ValueError):
            run([2.5, 1, 1, 1], ret_b=[0, 0, 0, np.nan])


class TestPortfolio(unittest.TestCase):
    def setUp(self):
        days = pd.bdate_range("2020-01-01", periods=12)
        rng = np.random.default_rng(0)
        ret = pd.DataFrame(rng.normal(0, 0.01, (12, 3)), index=days, columns=[1, 2, 3])
        logtr = np.log((1 + ret).cumprod())
        # force a z-path on pair (1,2) and (1,3) via the log index of stock 1
        logtr[1] = [0, 2.5, 1, 0.5, -0.2, 0, 0, 0, -2.5, -1, 0.1, 0]
        self.wide = {"ret": ret, "logtr": logtr, "delisted": ret * 0 > 1}
        self.cohorts = pd.DataFrame([{"period_id": "X", "trade_start": days[0], "trade_end": days[-1]}])
        logtr[2], logtr[3] = 0.0, 0.0
        base = {"period_id": "X", "permno_A": 1, "gamma": 1.0, "c": 0.0, "sigma": 1.0, "p": 0.01,
                "gsubind_A": "1"}
        self.sel = pd.DataFrame([{**base, "permno_B": 2, "ticker_A": "A", "ticker_B": "B", "slot": 1},
                                 {**base, "permno_B": 3, "ticker_A": "A", "ticker_B": "C", "slot": 2}])

    def test_shared_leg_pairs_are_independent(self):
        res = run_backtest(self.wide, self.cohorts, self.sel)
        w = self.wide
        for slot, b in [(1, 2), (2, 3)]:
            alone, _, _, _ = trade_pair(w["logtr"][1].to_numpy(), w["logtr"][b].to_numpy(),
                                        w["ret"][1].to_numpy(), w["ret"][b].to_numpy(),
                                        np.zeros(12, bool), np.zeros(12, bool), 1.0, 0.0, 1.0)
            np.testing.assert_allclose(res["slots"][slot].to_numpy(), alone)

    def test_twenty_slot_aggregation_and_pnl_partition(self):
        res = run_backtest(self.wide, self.cohorts, self.sel)
        np.testing.assert_allclose(res["R"], res["slots"].sum(axis=1) / 20)   # idle slots = 0
        self.assertTrue((res["slots"].loc[:, 3:] == 0).all().all())
        self.assertAlmostEqual(res["trades"]["pnl_port"].sum(), res["R"].sum(), places=12)
        np.testing.assert_allclose(res["R_gross"] - res["R"], res["costs"].sum(axis=1) / 20)


if __name__ == "__main__":
    unittest.main()
