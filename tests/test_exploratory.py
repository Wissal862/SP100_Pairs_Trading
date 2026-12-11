"""Tests for the post-baseline exploratory helpers (exploratory.py) and the per-day sigma hook."""
import unittest

import numpy as np
import pandas as pd

import exploratory as ex
from pairs.backtest import trade_pair


def flat_pair(log_a, sigma):
    K = len(log_a)
    z0 = np.zeros(K)
    return trade_pair(np.asarray(log_a, float), z0, z0, z0, np.zeros(K, bool), np.zeros(K, bool),
                      gamma=1.0, c=0.0, sigma=sigma)


class TestDailySigma(unittest.TestCase):
    def test_daily_sigma_changes_the_signal(self):
        # spread 0.03 from day 1. Frozen sd 0.02 -> z = 1.5, never enters.
        # Daily sd 0.01 from day 2 -> z = 3.0 on day 2 -> short spread filled on day 3.
        log_a = [0, 0.03, 0.03, 0.03, 0.03, 0.03, 0.03]
        self.assertEqual(flat_pair(log_a, 0.02)[3], [])
        tr = flat_pair(log_a, np.array([0.02, 0.02, 0.01, 0.01, 0.01, 0.01, 0.01]))[3]
        self.assertEqual((tr[0]["signal_idx"], tr[0]["entry_idx"], tr[0]["direction"]), (2, 3, -1))

    def test_constant_array_equals_scalar(self):
        log_a = [0, 0.05, 0.01, -0.01, 0.06, 0.0, 0.02, 0.0]
        a, b = flat_pair(log_a, 0.02), flat_pair(log_a, np.full(8, 0.02))
        np.testing.assert_array_equal(a[0], b[0])

    def test_rolling_sd_uses_only_past_data(self):
        rng = np.random.default_rng(1)
        idx = pd.bdate_range("2020-01-01", periods=200)
        logtr = pd.DataFrame({1: rng.normal(0, 0.01, 200).cumsum(), 2: np.zeros(200)}, index=idx)
        pr = {"permno_A": 1, "permno_B": 2, "gamma": 1.0, "c": 0.0}
        co = {"form_start": idx[0], "trade_end": idx[-1]}
        days = idx[150:]
        sd = ex.spread_sd_path({"logtr": logtr}, pr, co, days, "rolling")
        # last day: sample sd of the 90 most recent spreads (days 110..199)
        self.assertAlmostEqual(sd[-1], np.std(logtr[1].to_numpy()[110:200], ddof=1))
        logtr.iloc[180, 0] += 1.0   # change the future: sd before day 180 must not move
        sd2 = ex.spread_sd_path({"logtr": logtr}, pr, co, days, "rolling")
        np.testing.assert_array_equal(sd[:30], sd2[:30])
        self.assertNotEqual(sd[30], sd2[30])


class TestPairCharacteristics(unittest.TestCase):
    def test_half_life_by_hand(self):
        # e_t = 0.5^t  ->  e_t - e_{t-1} = -0.5 e_{t-1}  ->  b = -0.5, half-life = ln2 / ln2 = 1 day
        self.assertAlmostEqual(ex.half_life(0.5 ** np.arange(20)), 1.0)
        # e_t = 1.1^t drifts away: e_t - e_{t-1} = 0.1 e_{t-1} -> b = 0.1 -> infinite half-life
        self.assertEqual(ex.half_life(1.1 ** np.arange(20)), np.inf)


class TestStopLossDiagnostic(unittest.TestCase):
    def test_after_stop_by_hand(self):
        # long spread (direction +1) stopped on day 2; z returns above 0 on day 5 -> exit filled day 6
        z = np.array([-2.5, -3.0, -4.2, -3.0, -1.0, 0.5, 0.2])
        ra = np.array([0, 0, 0, 0.02, 0.01, 0.00, 0.01])
        rb = np.array([0, 0, 0, 0.00, 0.00, 0.02, 0.00])
        d = ex.after_stop(z, ra, rb, np.zeros(7, bool), gamma=1.0, direction=1, exit_idx=2)
        # daily slot returns days 3..6: 0.01, 0.005, -0.01, 0.005
        self.assertTrue(d["converged"])
        self.assertEqual(d["days_to_converge"], 3)
        self.assertAlmostEqual(d["hold_ret"], 1.01 * 1.005 * 0.99 * 1.005 - 1)
        self.assertEqual(d["worst_z_after_exit"], -3.0)
        self.assertEqual(d["z_at_period_end"], 0.2)

    def test_after_stop_never_converges(self):
        z = np.array([2.5, 4.1, 5.0, 6.0])
        d = ex.after_stop(z, np.zeros(4), np.zeros(4), np.zeros(4, bool), 1.0, direction=-1, exit_idx=1)
        self.assertFalse(d["converged"])
        self.assertEqual(d["worst_z_after_exit"], -6.0)


if __name__ == "__main__":
    unittest.main()
