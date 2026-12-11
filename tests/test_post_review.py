"""Hand-calculated checks for the post-review exploratory helpers (post_review.py)."""
import unittest

import numpy as np
import pandas as pd

import post_review as pr
from pairs.backtest import trade_pair


class TestBalancedExposure(unittest.TestCase):
    def test_twenty_percent_bounds(self):
        # gamma = 0.25 -> w_B = 0.25/1.25 = 20%; gamma = 4 -> w_A = 1/5 = 20%
        g = pd.Series([0.2499, 0.25, 1.0, 4.0, 4.01])
        self.assertEqual(pr.balanced(g).tolist(), [False, True, True, True, False])


class TestNearestPartner(unittest.TestCase):
    def test_pairs_by_hand(self):
        # SSD(1,2) = 0.05^2 = 0.0025; SSD(2,5) = 0.02^2 + 0.05^2 = 0.0029; SSD(1,5) = 0.0104
        # SSD(3,4) = 0.06^2 = 0.0036. Nearest partners: 1->2, 2->1, 5->2, 3->4, 4->3.
        p = pd.DataFrame({1: [1, 1.10, 1.20], 2: [1, 1.10, 1.25], 3: [1, 0.90, 0.80],
                          4: [1, 0.90, 0.86], 5: [1, 1.12, 1.30]})
        out = pr.nearest_partner_pairs(p)
        self.assertEqual(list(zip(out.permno_A, out.permno_B)), [(1, 2), (2, 5), (3, 4)])
        np.testing.assert_allclose(out.ssd, [0.0025, 0.0029, 0.0036], atol=1e-12)


class TestGGRRulesThroughEngine(unittest.TestCase):
    def test_price_gap_trigger_and_no_stop(self):
        # prices A = [1, 1.03, 1.05, 1.00, 1.00], B = 1, sd 0.01 -> z = 0, 3, 5, 0, 0
        # day 1 z = 3 -> short the spread, filled day 2; day 2 z = 5 would stop at 4, but stop = inf;
        # day 3 z = 0 -> crossing -> exit filled day 4
        a = np.array([1, 1.03, 1.05, 1.00, 1.00])
        z0 = np.zeros(5)
        r, cost, ex, tr = trade_pair(a, np.ones(5), z0, z0, np.zeros(5, bool), np.zeros(5, bool),
                                     gamma=1.0, c=0.0, sigma=0.01, stop_z=np.inf)
        self.assertEqual([(t["entry_idx"], t["exit_idx"], t["exit_reason"]) for t in tr], [(2, 4, "profit_exit")])


class TestCapitalDefinitions(unittest.TestCase):
    def test_four_denominators_by_hand(self):
        days = pd.bdate_range("2020-01-01", periods=2)
        slots = pd.DataFrame(0.0, index=days, columns=range(1, 21))
        slots.iloc[0, 0] = 0.01
        exposed = pd.DataFrame(False, index=days, columns=range(1, 21))
        exposed.iloc[0, 0] = True
        res = {"slots": slots, "exposed": exposed,
               "trades": pd.DataFrame({"period_id": ["P"], "slot": [1]})}
        sel = pd.DataFrame({"period_id": ["P", "P"], "selected": [True, True]})
        cohorts = pd.DataFrame({"period_id": ["P"], "trade_start": [days[0]], "trade_end": [days[1]]})
        c = pr.capital_returns(res, sel, cohorts)["ann_return"]
        # daily: allocated [0.01/20, 0]; selected [0.01/2, 0]; employed [0.01/1, 0]; mean x 252
        self.assertAlmostEqual(c.iloc[0], 0.0005 / 2 * 252)
        self.assertAlmostEqual(c.iloc[1], 0.005 / 2 * 252)
        self.assertAlmostEqual(c.iloc[2], 0.01 / 2 * 252)
        # deployed: total 0.01 over 1 exposed slot-day -> 0.01 x 252
        self.assertAlmostEqual(c.iloc[3], 0.01 * 252)


if __name__ == "__main__":
    unittest.main()
