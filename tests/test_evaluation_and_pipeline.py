"""Metric definitions (spec.md Section 7) and an end-to-end run on small synthetic data."""
import unittest

import numpy as np
import pandas as pd

from pairs import backtest, data_prep as dp, evaluation as ev, selection
from pairs.synthetic import make_synthetic_raw


class TestMetrics(unittest.TestCase):
    def test_sharpe_cagr_vol_by_hand(self):
        R = pd.Series([0.01, -0.005] * 126, index=pd.bdate_range("2020-01-01", periods=252))
        st = ev.perf_stats(R)
        self.assertAlmostEqual(st["excess_cagr"], (1.01 * 0.995) ** 126 - 1)       # T = 252 -> 1 year
        sd = np.std(R, ddof=1)
        self.assertAlmostEqual(st["ann_vol"], sd * np.sqrt(252))
        self.assertAlmostEqual(st["sharpe"], 0.0025 / sd * np.sqrt(252))            # no rf subtracted

    def test_max_drawdown_dates(self):
        idx = pd.bdate_range("2020-01-01", periods=6)
        R = pd.Series([0.10, -0.20, -0.10, 0.10, 0.30, 0.0], index=idx)
        info, _ = ev.drawdown_info(R)
        self.assertAlmostEqual(info["max_dd"], 0.8 * 0.9 - 1)                       # -28%
        self.assertEqual((info["dd_peak"], info["dd_trough"], info["dd_recovery"]), (idx[0], idx[2], idx[4]))
        self.assertEqual(info["longest_dd_days"], 3)

    def test_beta_and_rf_handling(self):
        idx = pd.bdate_range("2020-01-01", periods=300)
        rng = np.random.default_rng(0)
        rf = pd.Series(0.0002, index=idx)
        spy = pd.Series(rng.normal(0.0005, 0.01, 300), index=idx)
        R = 0.5 * (spy - rf)
        st = ev.perf_stats(R, rf, spy)
        self.assertAlmostEqual(st["beta_spy"], 0.5, places=10)
        self.assertAlmostEqual(st["alpha_ann"], 0.0, places=10)
        self.assertAlmostEqual(st["total_cagr_with_rf"], (1 + R + rf).prod() ** (252 / 300) - 1)

    def test_net_exposure_financing_by_hand(self):
        # long spread, gamma = 3: w_A - w_B = 0.25 - 0.75 = -0.5 (net SHORT $0.50), so the slot earns
        # +0.5 * rf on its net short cash, i.e. +0.5 * 0.0002 / 20 = +5e-6 per exposed day (days 3, 4)
        idx = pd.bdate_range("2020-01-01", periods=6)
        tr = pd.DataFrame([{"direction": 1, "gamma": 3.0, "entry_date": idx[2], "exit_date": idx[4]}])
        adj = ev.net_exposure_financing(tr, idx, pd.Series(0.0002, index=idx))
        np.testing.assert_allclose(adj.to_numpy(), [0, 0, 0, 5e-6, 5e-6, 0])

    def test_diversification_formula(self):
        idx = pd.bdate_range("2020-01-01", periods=200)
        x = np.random.default_rng(1).normal(0.001, 0.01, 200)
        slots = pd.DataFrame({k: x for k in range(1, 21)}, index=idx)               # identical slots
        co = pd.DataFrame([{"trade_start": idx[0], "trade_end": idx[-1]}])
        d, _ = ev.diversification(slots, co)
        self.assertAlmostEqual(d["rho_bar"], 1.0)
        self.assertAlmostEqual(d["sharpe_predicted"], d["sharpe_realized"])        # no diversification


class TestEndToEndSynthetic(unittest.TestCase):
    """Whole pipeline on 45 synthetic companies, 2004-2008, universe of 30, 6 cohorts."""

    @staticmethod
    def pipeline():
        raw = dp.clean_raw(make_synthetic_raw(n_companies=45, n_members=40, start="2004-01-02",
                                              end="2008-12-31", seed=11))
        panel, _, _ = dp.build_panel(raw["dsf"], raw["delists"])
        cal = dp.trading_calendar(raw["dsf"])
        wide = dp.to_wide(panel, cal)
        co = dp.make_cohorts(cal, "semi", 12, 2006, 2008)
        uni, _ = dp.build_universe(co, raw["dsf"], raw["sp500"], raw["ccm"], raw["hgic"], size=30)
        sel = selection.select_pairs(selection.screen_all(wide, co, uni, verbose=False))
        return co, uni, sel, backtest.run_backtest(wide, co, sel[sel["selected"]])

    @classmethod
    def setUpClass(cls):
        cls.co, cls.uni, cls.sel, cls.res = cls.pipeline()

    def test_reproducible(self):
        _, _, sel2, res2 = self.pipeline()
        pd.testing.assert_series_equal(self.res["R"], res2["R"])
        pd.testing.assert_frame_equal(self.sel, sel2)

    def test_trades_respect_cohort_boundaries_and_lag(self):
        tr = self.res["trades"].merge(self.co, on="period_id")
        self.assertGreater(len(tr), 0)
        self.assertTrue((tr["entry_date"] > tr["signal_date"]).all())
        self.assertTrue((tr["entry_date"] >= tr["trade_start"]).all())
        self.assertTrue((tr["exit_date"] <= tr["trade_end"]).all())
        self.assertTrue((tr["signal_date"] > tr["rank_date"]).all())

    def test_selected_pairs_valid(self):
        s = self.sel[self.sel["selected"]]
        self.assertTrue((s["gsubind_A"] == s["gsubind_B"]).all())
        self.assertTrue((s["p"] < 0.05).all() and (s["gamma"] > 0).all())
        self.assertTrue((s.groupby("period_id").size() <= 20).all())
        # a pair is only formed from the cohort's own universe
        for pid, g in s.groupby("period_id"):
            members = set(self.uni.loc[self.uni["period_id"] == pid, "permno"])
            self.assertTrue(set(g["permno_A"]) | set(g["permno_B"]) <= members)

    def test_exit_reason_pnl_partition(self):
        tab = ev.exit_reason_table(self.res["trades"])
        self.assertAlmostEqual(tab["sum_pnl_port"].sum(), self.res["R"].sum(), places=12)
        self.assertEqual(tab["trades"].sum(), len(self.res["trades"]))


if __name__ == "__main__":
    unittest.main()
