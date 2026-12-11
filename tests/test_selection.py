"""Cointegration screen, hedge ratio and top-20 selection (spec.md Section 6.3)."""
import unittest

import numpy as np
import pandas as pd

from pairs.selection import (eg_pvalue, ols_hedge, restrict_to_level, screen_all, screen_cohort,
                             select_pairs)


def random_walk(rng, n, sd=0.01):
    return np.cumsum(rng.normal(0, sd, n))


def members(permnos, gsub):
    return pd.DataFrame({"permno": permnos, "ticker": [f"T{p}" for p in permnos],
                         "gsubind": gsub, "gind": [g[:6] for g in gsub],
                         "ggroup": [g[:4] for g in gsub], "gsector": [g[:2] for g in gsub]})


class TestHedgeRatio(unittest.TestCase):
    def test_ols_recovers_known_gamma_and_intercept(self):
        rng = np.random.default_rng(1)
        y_b = random_walk(rng, 252)
        e = rng.normal(0, 0.01, 252)
        y_a = 0.3 + 1.7 * y_b + e
        gamma, c, sigma, resid = ols_hedge(y_a, y_b)
        # compare with the textbook formulas gamma = cov/var, c = mean(a) - gamma mean(b)
        g_ref = np.cov(y_a, y_b)[0, 1] / np.var(y_b, ddof=1)
        self.assertAlmostEqual(gamma, g_ref, places=10)
        self.assertAlmostEqual(c, y_a.mean() - g_ref * y_b.mean(), places=10)
        self.assertAlmostEqual(resid.mean(), 0.0, places=12)          # OLS residuals have mean 0
        self.assertAlmostEqual(sigma, np.std(resid, ddof=1), places=12)
        self.assertAlmostEqual(gamma, 1.7, delta=0.1)

    def test_log_spread_is_invariant_to_index_base(self):
        # rescaling a total-return index changes only the intercept, never gamma or sigma
        rng = np.random.default_rng(2)
        y_b = random_walk(rng, 252)
        y_a = 0.9 * y_b + rng.normal(0, 0.01, 252)
        g1, c1, s1, _ = ols_hedge(y_a, y_b)
        g2, c2, s2, _ = ols_hedge(y_a + np.log(3.0), y_b + np.log(0.2))
        self.assertAlmostEqual(g1, g2, places=10)
        self.assertAlmostEqual(s1, s2, places=10)
        self.assertNotAlmostEqual(c1, c2, places=3)


class TestEngleGranger(unittest.TestCase):
    def test_cointegrated_pair_detected_and_random_walks_mostly_not(self):
        rng = np.random.default_rng(3)
        trend = random_walk(rng, 252)
        gap = np.zeros(252)
        for t in range(1, 252):
            gap[t] = 0.8 * gap[t - 1] + rng.normal(0, 0.005)
        self.assertLess(eg_pvalue(trend + gap, trend), 0.01)
        rejections = sum(eg_pvalue(random_walk(rng, 252), random_walk(rng, 252)) < 0.05 for _ in range(200))
        self.assertLess(rejections / 200, 0.12)   # close to the nominal 5% size

    def test_bidirectional_keeps_lower_p_value(self):
        rng = np.random.default_rng(4)
        n = 252
        dates = pd.bdate_range("2020-01-01", periods=n)
        trend = random_walk(rng, n)
        form = pd.DataFrame({10: trend + rng.normal(0, .01, n), 20: 0.5 * trend + rng.normal(0, .01, n),
                             30: random_walk(rng, n)}, index=dates)
        s = screen_cohort(members([10, 20, 30], ["11111111"] * 3), form)
        self.assertEqual(len(s), 3)                                   # 3 choose 2 candidates
        for row in s.itertuples():
            self.assertAlmostEqual(row.p, min(row.p_ij, row.p_ji))
            expected_a = row.permno_i if row.p_ij <= row.p_ji else row.permno_j
            self.assertEqual(row.permno_A, expected_a)

    def test_only_same_group_pairs_are_tested(self):
        rng = np.random.default_rng(5)
        form = pd.DataFrame({p: random_walk(rng, 100) for p in [1, 2, 3, 4]},
                            index=pd.bdate_range("2020-01-01", periods=100))
        s = screen_cohort(members([1, 2, 3, 4], ["10101010", "10101010", "20202020", "30303030"]), form)
        self.assertEqual(list(zip(s.permno_i, s.permno_j)), [(1, 2)])

    def test_missing_formation_data_rejected(self):
        form = pd.DataFrame({1: [0.0, np.nan, 0.1], 2: [0.0, 0.1, 0.2]})
        with self.assertRaises(ValueError):
            screen_cohort(members([1, 2], ["1"] * 2), form)


class TestSelection(unittest.TestCase):
    def screen(self, n, p, gamma=None):
        gamma = np.ones(n) if gamma is None else gamma
        base = {"period_id": "X", "sigma": 0.1, "ssd": 0.0}
        rows = []
        for k in range(n):
            q = p[k] < 0.05 and gamma[k] > 0
            rows.append({**base, "permno_A": 100 + k, "permno_B": 500 + k, "p": p[k], "gamma": gamma[k],
                         "qualifies": q, "reject_reason": "" if q else "x", "ssd": float(n - k)})
        return pd.DataFrame(rows)

    def test_top20_by_p_value_with_permno_tiebreak(self):
        p = np.r_[np.linspace(0.001, 0.04, 25), [0.2, 0.3]]
        p[3] = p[4]                                                   # tie -> lower permno first
        s = select_pairs(self.screen(len(p), p))
        self.assertEqual(int(s["selected"].sum()), 20)
        chosen = s[s["selected"]].sort_values("rank")
        self.assertTrue(chosen["p"].is_monotonic_increasing)
        self.assertLess(chosen.iloc[3]["permno_A"], chosen.iloc[4]["permno_A"])
        self.assertEqual(list(chosen["slot"]), list(range(1, 21)))
        self.assertTrue((s.loc[~s["selected"] & s["qualifies"], "reject_reason"] == "qualified, not in top 20").all())

    def test_negative_gamma_never_selected_and_fewer_than_20(self):
        p = np.array([0.01, 0.02, 0.03])
        s = select_pairs(self.screen(3, p, gamma=np.array([1.0, -0.5, 0.8])))
        self.assertEqual(list(s.loc[s["selected"], "permno_A"]), [100, 102])

    def test_ssd_ranking_variant(self):
        p = np.linspace(0.001, 0.04, 25)
        s = select_pairs(self.screen(25, p), rank_by="ssd")
        # ssd decreases with k, so SSD ranking picks the 20 pairs with the LARGEST p here
        self.assertEqual(set(s.loc[s["selected"], "permno_A"]), set(range(105, 125)))

    def test_bh_qvalue_is_diagnostic_only(self):
        p = np.linspace(0.001, 0.04, 25)
        s = select_pairs(self.screen(25, p))
        self.assertTrue((s["q_bh"] >= s["p"] - 1e-15).all())
        self.assertEqual(int(s["selected"].sum()), 20)                # unaffected by q-values


class TestMultipleTesting(unittest.TestCase):
    def test_min_of_two_directions_rejects_more_often(self):
        from pairs.selection import null_rejection_rate
        r = null_rejection_rate(n_sims=300, n_obs=252, seed=3)
        self.assertGreaterEqual(r["size_min_of_both_directions"], r["size_one_direction"])
        self.assertGreater(r["size_min_of_both_directions"], 0.05)      # anti-conservative


class TestFormationTradingSeparation(unittest.TestCase):
    def test_screen_ignores_trading_period_data(self):
        """Changing prices after rank_date must not change any selection statistic."""
        rng = np.random.default_rng(6)
        days = pd.bdate_range("2019-01-01", periods=400)
        logtr = pd.DataFrame({p: random_walk(rng, 400) for p in [1, 2, 3]}, index=days)
        uni = members([1, 2, 3], ["10101010"] * 3).assign(period_id="X")
        co = pd.DataFrame([{"period_id": "X", "form_start": days[0], "rank_date": days[251],
                            "trade_start": days[252], "trade_end": days[-1]}])
        a = screen_all({"logtr": logtr}, co, uni, verbose=False)
        future = logtr.copy()
        future.iloc[252:] = 99.0                                       # scramble the "future"
        b = screen_all({"logtr": future}, co, uni, verbose=False)
        pd.testing.assert_frame_equal(a, b)

    def test_broad_screen_restricted_equals_narrow_screen(self):
        rng = np.random.default_rng(7)
        days = pd.bdate_range("2019-01-01", periods=120)
        logtr = pd.DataFrame({p: random_walk(rng, 120) for p in [1, 2, 3, 4]}, index=days)
        uni = members([1, 2, 3, 4], ["10101010", "10101010", "10101020", "10101020"]).assign(period_id="X")
        co = pd.DataFrame([{"period_id": "X", "form_start": days[0], "rank_date": days[-1]}])
        broad = screen_all({"logtr": logtr}, co, uni, "gsector", verbose=False)
        narrow = screen_all({"logtr": logtr}, co, uni, "gsubind", verbose=False)
        pd.testing.assert_frame_equal(restrict_to_level(broad, "gsubind").reset_index(drop=True),
                                      narrow.reset_index(drop=True))


if __name__ == "__main__":
    unittest.main()
