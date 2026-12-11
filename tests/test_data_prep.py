"""Data recipe tests on tiny hand-made WRDS-shaped tables (spec.md Sections 3-4)."""
import unittest

import numpy as np
import pandas as pd

from pairs import data_prep as dp


def dsf_rows(permno, permco, dates, prc=10.0, ret=0.0, cap=1000.0, flag="N", ticker=None, missflg=None):
    return pd.DataFrame({"permno": permno, "permco": permco, "dlycaldt": pd.to_datetime(dates),
                         "ticker": ticker or f"P{permno}", "dlyprc": prc, "dlyret": ret,
                         "dlyretmissflg": missflg, "dlycap": cap, "dlydelflg": flag})


class TestPanel(unittest.TestCase):
    def test_return_fill_rules_and_no_double_counting(self):
        d = pd.bdate_range("2020-01-01", periods=4)
        dsf = pd.concat([
            # normal NULL return on day 2 -> 0.0
            dsf_rows(1, 1, d, ret=[0.01, np.nan, 0.02, 0.0], missflg=[None, "MP", None, None]),
            # cash merger: Y row carries DlyRet 0.25; stkdelists.delret (0.9) must be IGNORED
            dsf_rows(2, 2, d[:3], ret=0.0), dsf_rows(2, 2, d[3:], ret=0.25, flag="Y", prc=12.5),
            # bankruptcy, NULL DlyRet, negative midpoint price -> |-0.4| / |20| - 1 = -0.98
            dsf_rows(3, 3, d[:3], prc=20.0), dsf_rows(3, 3, d[3:], ret=np.nan, prc=-0.4, flag="Y"),
            # NULL DlyRet and no price: merger -> 0 ; dropped -> -30% (Shumway)
            dsf_rows(4, 4, d[:3]), dsf_rows(4, 4, d[3:], ret=np.nan, prc=np.nan, flag="Y"),
            dsf_rows(5, 5, d[:3]), dsf_rows(5, 5, d[3:], ret=np.nan, prc=np.nan, flag="Y"),
        ], ignore_index=True)
        delists = pd.DataFrame({"permno": [2, 3, 4, 5], "delactiontype": ["MER", "GDR", "MER", "GLI"],
                                "delret": ["0.9", None, None, None]})
        panel, normal, dfill = dp.build_panel(dsf, delists)
        r = panel.set_index(["permno", "date"])["ret"]
        self.assertEqual(r[(1, d[1])], 0.0)
        self.assertEqual(len(normal), 1)
        self.assertAlmostEqual(r[(2, d[3])], 0.25)
        self.assertAlmostEqual(r[(3, d[3])], 0.4 / 20 - 1)
        self.assertAlmostEqual(r[(4, d[3])], 0.0)
        self.assertAlmostEqual(r[(5, d[3])], -0.30)
        self.assertEqual(list(dfill["fill_method"]), ["price_ratio", "merger_zero", "shumway_minus30"])
        self.assertEqual(int(panel["delisted_flag"].sum()), 4)
        # total-return index = cumulative product of (1 + ret)
        tr = panel[panel["permno"] == 1]["tr_index"].to_numpy()
        np.testing.assert_allclose(tr, np.cumprod([1.01, 1.0, 1.02, 1.0]))

    def test_rows_after_first_delisting_row_dropped(self):
        d = pd.bdate_range("2020-01-01", periods=4)
        dsf = pd.concat([dsf_rows(1, 1, d[:2]), dsf_rows(1, 1, d[2:3], ret=-0.5, flag="Y"),
                         dsf_rows(1, 1, d[3:], ret=0.1)], ignore_index=True)
        panel, _, _ = dp.build_panel(dsf, pd.DataFrame({"permno": [1], "delactiontype": ["GDR"]}))
        self.assertEqual(panel["date"].max(), d[2])


class TestCohorts(unittest.TestCase):
    cal = pd.bdate_range("2004-01-01", "2007-12-31")

    def test_semiannual_boundaries(self):
        co = dp.make_cohorts(self.cal, "semi", 12, 2006, 2006)
        h1, h2 = co.iloc[0], co.iloc[1]
        self.assertEqual((h1.form_start, h1.rank_date, h1.trade_start, h1.trade_end),
                         tuple(pd.Timestamp(x) for x in ["2005-01-03", "2005-12-30", "2006-01-02", "2006-06-30"]))
        self.assertEqual(h2.form_start, pd.Timestamp("2005-07-01"))
        self.assertEqual(h2.rank_date, pd.Timestamp("2006-06-30"))
        self.assertLess(h1.rank_date, h1.trade_start)                     # formation strictly before trading
        self.assertLess(h1.trade_end, h2.trade_start)                     # non-overlapping cohorts

    def test_quarterly_and_24_month_variants(self):
        q = dp.make_cohorts(self.cal, "quarter", 12, 2006, 2006)
        self.assertEqual(list(q["period_id"]), ["2006Q1", "2006Q2", "2006Q3", "2006Q4"])
        self.assertEqual(q.iloc[1].trade_end, pd.Timestamp("2006-06-30"))
        self.assertEqual(q.iloc[1].form_start, pd.Timestamp("2005-04-01"))
        c24 = dp.make_cohorts(self.cal, "semi", 24, 2006, 2006)
        self.assertEqual(c24.iloc[0].form_start, pd.Timestamp("2004-01-01"))


class TestIdentifiers(unittest.TestCase):
    def test_ccm_priority_and_dates(self):
        ccm = pd.DataFrame({"gvkey": ["000002", "000001", "000003"], "lpermno": [7, 7, 7],
                            "linkdt": pd.to_datetime(["2000-01-01", "2000-01-01", "2010-01-01"]),
                            "linkenddt": pd.to_datetime(["2099-12-31", "2099-12-31", "2099-12-31"]),
                            "linkprim": ["P", "J", "P"], "prio": [0, 2, 0]})
        self.assertEqual(dp.ccm_gvkey_on([7], pd.Timestamp("2005-01-01"), ccm)[7], "000002")   # P beats J
        self.assertEqual(dp.ccm_gvkey_on([7], pd.Timestamp("2015-01-01"), ccm)[7], "000002")   # tie -> lowest gvkey

    def test_gics_point_in_time(self):
        h = pd.DataFrame({"gvkey": ["A", "A"], "indfrom": pd.to_datetime(["1999-01-01", "2018-09-28"]),
                          "indthru": pd.to_datetime(["2018-09-27", "2099-12-31"]),
                          "gsector": ["45", "50"], "ggroup": ["4510", "5020"], "gind": ["451010", "502030"],
                          "gsubind": ["45101010", "50203010"]})
        self.assertEqual(dp.gics_on(["A"], pd.Timestamp("2018-06-29"), h).loc["A", "gsector"], "45")
        self.assertEqual(dp.gics_on(["A"], pd.Timestamp("2018-12-31"), h).loc["A", "gsector"], "50")


class TestUniverse(unittest.TestCase):
    """Five companies, universe size 3, one cohort ranked on 2006-06-30."""

    def setUp(self):
        days = pd.bdate_range("2005-06-01", "2006-12-29")
        self.cohorts = dp.make_cohorts(days, "semi", 12, 2006, 2006).iloc[[1]]   # 2006H2
        fs = self.cohorts.iloc[0].form_start
        rows = [
            dsf_rows(11, 1, days, cap=500.0),                         # company 1, class A
            dsf_rows(12, 1, days[days >= "2006-03-01"], cap=600.0),   # company 1, new class C: bigger, no history
            dsf_rows(21, 2, days, cap=900.0),                         # company 2
            dsf_rows(31, 3, days[days > fs], cap=5000.0),             # company 3: IPO after form_start
            dsf_rows(41, 4, days, cap=800.0),                         # company 4: no CCM link
            dsf_rows(51, 5, days, cap=100.0),                         # company 5: smallest
            dsf_rows(61, 6, days, cap=9999.0),                        # company 6: joins S&P AFTER rank date
            dsf_rows(71, 7, days[days <= "2006-09-29"], cap=700.0),   # company 7: delists during trading
        ]
        self.dsf = pd.concat(rows, ignore_index=True)
        self.sp500 = pd.DataFrame({"permno": [11, 12, 21, 31, 41, 51, 61, 71],
                                   "mbrstartdt": pd.to_datetime(["2000-01-01"] * 6 + ["2006-07-15", "2000-01-01"]),
                                   "mbrenddt": pd.to_datetime(["2099-12-31"] * 8)})
        linked = [11, 12, 21, 31, 51, 61, 71]
        self.ccm = pd.DataFrame({"gvkey": [f"G{p // 10}" for p in linked], "lpermno": linked,
                                 "linkdt": pd.Timestamp("1990-01-01"), "linkenddt": pd.Timestamp("2099-12-31"),
                                 "linkprim": "P", "prio": 0})
        self.hgic = pd.DataFrame({"gvkey": [f"G{c}" for c in [1, 2, 3, 5, 6, 7]],
                                  "indfrom": pd.Timestamp("1999-01-01"), "indthru": pd.Timestamp("2099-12-31"),
                                  "gsector": "10", "ggroup": "1010", "gind": "101010", "gsubind": "10101010"})

    def test_universe_rules(self):
        uni, drops = dp.build_universe(self.cohorts, self.dsf, self.sp500, self.ccm, self.hgic, size=3)
        # eligible companies: 1 (cap 500+600 = 1100), 2 (900), 7 (700), 5 (100); 3 = IPO, 4 = no CCM,
        # 6 not yet in the index on the rank date (no look-ahead)
        self.assertEqual(list(uni["permco"]), [1, 2, 7])
        rep1 = uni[uni["permco"] == 1].iloc[0]
        self.assertEqual(rep1["permno"], 11)                 # class C had no form_start price
        self.assertEqual(rep1["company_cap"], 1100.0)        # ranked on summed company cap
        self.assertIn(7, list(uni["permco"]))                # future delisting does not exclude (no survivorship)
        self.assertEqual(drops.iloc[0][["drop_ipo", "drop_ccm", "drop_gics"]].tolist(), [1, 1, 0])


class TestValidationOnSynthetic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from pairs.synthetic import make_synthetic_raw
        cls.raw = dp.clean_raw(make_synthetic_raw(n_companies=45, n_members=40, start="2004-01-02",
                                                  end="2008-12-31", seed=11))
        cls.panel, _, _ = dp.build_panel(cls.raw["dsf"], cls.raw["delists"])
        cls.cal = dp.trading_calendar(cls.raw["dsf"])
        cls.wide = dp.to_wide(cls.panel, cls.cal)
        cls.co = dp.make_cohorts(cls.cal, "semi", 12, 2006, 2008)
        cls.uni, cls.drops = dp.build_universe(cls.co, cls.raw["dsf"], cls.raw["sp500"], cls.raw["ccm"],
                                               cls.raw["hgic"], size=30)

    def test_checks_pass_on_clean_data(self):
        checks, _ = dp.validate_data(self.uni, self.drops, self.panel, self.wide, self.raw["dsf"], self.raw,
                                     len(self.co), real_data=False, size=30)
        self.assertTrue(checks["passed"].all())

    def test_checks_fail_on_a_lost_delisting_row(self):
        broken = self.panel[~self.panel["delisted_flag"]]
        with self.assertRaises(AssertionError):
            dp.validate_data(self.uni, self.drops, broken, self.wide, self.raw["dsf"], self.raw,
                             len(self.co), real_data=False, size=30)

    def test_checks_fail_on_a_missing_member_day(self):
        wide = {k: v.copy() for k, v in self.wide.items()}
        m = self.uni.iloc[0]
        wide["ret"].loc[m["trade_start"], m["permno"]] = np.nan
        with self.assertRaises(AssertionError):
            dp.validate_data(self.uni, self.drops, self.panel, wide, self.raw["dsf"], self.raw,
                             len(self.co), real_data=False, size=30)


if __name__ == "__main__":
    unittest.main()
