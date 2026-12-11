"""Hand-calculated checks of the helper functions in the reviewer's data_diagnostics.py."""
import unittest

import numpy as np

import data_diagnostics as dd


class TestDiagnosticHelpers(unittest.TestCase):
    def test_variance_ratio_by_hand(self):
        # s = 0,1,2,1,0,1,2,1 ; q = 2
        # 2-day changes: 2,0,-2,0,2,0  -> sample variance 11.3333/5 = 2.26667
        # 1-day changes: 1,1,-1,-1,1,1,-1 -> sample variance 6.857143/6 = 1.142857
        # VR = 2.26667 / (2 * 1.142857) = 0.991667
        s = [0, 1, 2, 1, 0, 1, 2, 1]
        self.assertAlmostEqual(dd.variance_ratio(s, q=2), 0.991667, places=5)
        # a series that always returns after two days has zero 2-day variance -> VR = 0
        self.assertAlmostEqual(dd.variance_ratio([0, 1] * 4, q=2), 0.0)

    def test_half_life_by_hand(self):
        # s_t = 0.5^t  ->  ds_t = -0.5 s_{t-1}  ->  b = -0.5, half-life = -ln 2 / ln 0.5 = 1 day
        s = 0.5 ** np.arange(25)
        self.assertAlmostEqual(dd.half_life(s), 1.0, places=6)
        # a steadily rising series never mean-reverts -> inf
        self.assertEqual(dd.half_life(np.arange(25.0) ** 2), np.inf)

    def test_zero_crossings_by_hand(self):
        # zeros are dropped -> 1,-1,1,1,-1 : 3 sign changes in 5 days -> 3 * 126 / 5 = 75.6
        self.assertAlmostEqual(dd.zero_crossings_per_126([1, -1, 0, 1, 1, -1]), 75.6)

    def test_gics_relation(self):
        a = {"gsubind": "45103010", "gind": "451030", "ggroup": "4510", "gsector": "45"}
        b = {"gsubind": "45103020", "gind": "451030", "ggroup": "4510", "gsector": "45"}
        c = {"gsubind": "40101010", "gind": "401010", "ggroup": "4010", "gsector": "40"}
        self.assertEqual(dd.relation(a, a), "1 same sub-industry")
        self.assertEqual(dd.relation(a, b), "2 same industry only")
        self.assertEqual(dd.relation(a, c), "5 different sector")


if __name__ == "__main__":
    unittest.main()
