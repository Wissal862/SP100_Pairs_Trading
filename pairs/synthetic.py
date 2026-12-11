"""SYNTHETIC data in the same layout as the raw WRDS tables.

Used only (a) by the automated tests and (b) to demonstrate the pipeline end to end while
the licensed WRDS files are not on this machine. Nothing produced from it is a historical
result. Prices are simulated: within some GICS sub-industries the stocks share a common
stochastic trend plus a stationary AR(1) gap (cointegrated), in others they are
independent random walks (not cointegrated).

Planted edge cases (each one mirrors a real case named in spec.md):
  * permco 1: second share class (permno 10002) issued mid-sample with a larger cap than
    class A, like GOOG/GOOGL in 2014.
  * permco 2: IPO in the middle of the sample (cannot be eligible until it has a full
    formation window of prices).
  * permco 3: cash merger -> 'Y' delisting row with a +25% DlyRet (like Anheuser-Busch).
  * permco 4: bankruptcy -> 'Y' row with NULL DlyRet and a negative (bid-ask midpoint)
    price, so the price-ratio fallback fires (like SVB / Signature Bank).
  * permco 5: one normal day with NULL DlyRet (like REGN 2015-06-09).
  * permco 6: GICS sub-industry change mid-sample (like the 2018 Communication Services move).
  * permco 7: no GICS history before a late date (like YHOO) -> dropped and logged.
"""
import numpy as np
import pandas as pd
from scipy.signal import lfilter


def make_synthetic_raw(n_companies=130, start="2004-01-02", end="2025-12-31", seed=7,
                       n_members=118):
    rng = np.random.default_rng(seed)
    cal = pd.bdate_range(start, end)
    T = len(cal)
    s0, s1 = cal[0], cal[-1]

    def in_range(date):
        return s0 + pd.Timedelta(days=200) < pd.Timestamp(date) < s1 - pd.Timedelta(days=30)

    # ---- sub-industries: sizes 1..6; roughly 60% of multi-stock groups are cointegrated
    groups, g = [], 0
    while len(groups) < n_companies:
        size = int(rng.choice([1, 2, 2, 3, 3, 4, 5, 6]))
        groups += [g] * size
        g += 1
    groups = np.array(groups[:n_companies])
    n_groups = groups.max() + 1
    coint_group = rng.random(n_groups) < 0.6

    market = np.cumsum(rng.normal(0.0003, 0.011, T))
    trends = np.cumsum(rng.normal(0.0002, 0.012, (T, n_groups)), axis=0)

    logp = np.empty((T, n_companies))
    for k in range(n_companies):
        gk = groups[k]
        beta = rng.uniform(0.6, 1.3)
        if coint_group[gk]:
            # stationary AR(1) gap, gap_t = 0.95 gap_t-1 + eps_t  -> cointegration
            gap = lfilter([1.0], [1.0, -0.95], rng.normal(0, 0.008, T))
            own = rng.uniform(0.7, 1.3) * trends[:, gk] + gap
        else:
            own = np.cumsum(rng.normal(0.0002, 0.013, T))   # independent random walk
        logp[:, k] = np.log(rng.uniform(20, 150)) + beta * market + own
    shares = np.exp(rng.normal(13.0, 0.8, n_companies))     # thousands of shares

    rows = []
    gics_rows, ccm_rows, sp_rows, del_rows = [], [], [], []
    for k in range(n_companies):
        permco, permno = k + 1, 10001 + 2 * k
        gvkey = f"{100000 + k:06d}"
        price = np.exp(logp[:, k])
        ret = np.r_[np.nan, price[1:] / price[:-1] - 1.0]
        first, last = 0, T - 1
        ticker = f"S{k:03d}"
        y_row = None

        if permco == 2 and in_range("2012-06-01"):                       # IPO
            first = cal.searchsorted(pd.Timestamp("2012-06-01"))
        if permco == 3 and in_range("2009-03-13"):                       # cash merger
            last = cal.searchsorted(pd.Timestamp("2009-03-13"))
            y_row = (cal[last + 1], 0.25, price[last] * 1.25, "MER")
        if permco == 4 and in_range("2008-09-12"):                       # bankruptcy, NULL DlyRet
            last = cal.searchsorted(pd.Timestamp("2008-09-12"))
            y_row = (cal[last + 1], np.nan, -0.40, "GDR")

        idx = np.arange(first, last + 1)
        r = ret[idx].copy()
        r[0] = np.nan if first > 0 else 0.0      # only an IPO's first day has no return
        missflg = np.where(np.isnan(r), "NS", None).astype(object)
        if permco == 5 and in_range("2015-06-09"):                       # NULL normal-day return
            j = cal[idx].searchsorted(pd.Timestamp("2015-06-09"))
            r[j + 1] = (1 + r[j]) * (1 + r[j + 1]) - 1                  # CRSP compounds 2 days
            r[j], missflg[j] = np.nan, "MP"
        df = pd.DataFrame({"permno": permno, "permco": permco, "dlycaldt": cal[idx],
                           "ticker": ticker, "dlyprc": price[idx], "dlyret": r,
                           "dlyretmissflg": missflg, "dlycap": price[idx] * shares[k],
                           "dlydelflg": "N"})
        if permco == 5 and in_range("2015-06-09"):
            df.loc[df["dlyretmissflg"] == "MP", "dlyprc"] = np.nan
        rows.append(df)
        if y_row is not None:
            rows.append(pd.DataFrame([{"permno": permno, "permco": permco, "dlycaldt": y_row[0],
                                       "ticker": ticker, "dlyprc": y_row[2], "dlyret": y_row[1],
                                       "dlyretmissflg": None, "dlycap": np.nan, "dlydelflg": "Y"}]))
            del_rows.append({"permno": permno, "delactiontype": y_row[3],
                             "delistingdt": cal[last].strftime("%Y-%m-%d"),
                             "deldlydt": y_row[0].strftime("%Y-%m-%d"), "delret": None})

        # second share class for permco 1, issued mid-sample, slightly larger cap
        if permco == 1 and in_range("2014-04-03"):
            j0 = cal.searchsorted(pd.Timestamp("2014-04-03"))
            p2 = price[j0:] * np.exp(rng.normal(0, 0.002, T - j0))
            r2 = np.r_[np.nan, p2[1:] / p2[:-1] - 1.0]
            rows.append(pd.DataFrame({"permno": permno + 1, "permco": permco, "dlycaldt": cal[j0:],
                                      "ticker": ticker + "C", "dlyprc": p2, "dlyret": r2,
                                      "dlyretmissflg": None, "dlycap": p2 * shares[k] * 1.05,
                                      "dlydelflg": "N"}))
            ccm_rows.append({"gvkey": gvkey, "lpermno": float(permno + 1), "lpermco": float(permco),
                             "linkdt": "2014-04-03", "linkenddt": None, "linktype": "LC",
                             "linkprim": "J", "usedflag": 1.0, "liid": "02"})
            sp_rows.append({"permno": permno + 1, "mbrstartdt": "2014-04-03", "mbrenddt": end})

        # identifiers: CCM link + historical GICS
        ccm_rows.append({"gvkey": gvkey, "lpermno": float(permno), "lpermco": float(permco),
                         "linkdt": "1990-01-01", "linkenddt": None, "linktype": "LC",
                         "linkprim": "P", "usedflag": 1.0, "liid": "01"})
        sub = f"{10 + groups[k] % 10:02d}{groups[k] % 7 + 10:02d}{groups[k] % 5 + 10:02d}{groups[k] + 10:02d}"
        gics = {"gvkey": gvkey, "indtype": "GICS", "gsector": sub[:2], "ggroup": sub[:4],
                "gind": sub[:6], "gsubind": sub}
        if permco == 7:      # no GICS history until late in the sample (YHOO-like)
            gics_rows.append({**gics, "indfrom": "2018-10-01", "indthru": None})
        elif permco == 6 and in_range("2016-09-01"):   # reclassified mid-sample
            gics_rows.append({**gics, "indfrom": "1999-06-30", "indthru": "2016-08-31"})
            new = "50201010"
            gics_rows.append({**gics, "gsector": new[:2], "ggroup": new[:4], "gind": new[:6],
                              "gsubind": new, "indfrom": "2016-09-01", "indthru": None})
        else:
            gics_rows.append({**gics, "indfrom": "1999-06-30", "indthru": None})

        # S&P 500 membership: the first n_members companies are members over their whole life
        # (from the IPO date for permco 2); the rest join/leave at random dates.
        if k < n_members:
            sp_rows.append({"permno": permno, "mbrstartdt": cal[first].strftime("%Y-%m-%d"),
                            "mbrenddt": cal[last].strftime("%Y-%m-%d")})
        else:
            a, b = sorted(rng.choice(np.arange(first, last + 1), 2, replace=False))
            sp_rows.append({"permno": permno, "mbrstartdt": cal[a].strftime("%Y-%m-%d"),
                            "mbrenddt": cal[b].strftime("%Y-%m-%d")})

    dsf = pd.concat(rows, ignore_index=True)
    dsf["dlycaldt"] = dsf["dlycaldt"].dt.strftime("%Y-%m-%d")
    spy_ret = np.r_[0.0, np.diff(market)]
    raw = {
        "dsf": dsf,
        "sp500": pd.DataFrame(sp_rows),
        "ccm": pd.DataFrame(ccm_rows),
        "hgic": pd.DataFrame(gics_rows),
        "delists": pd.DataFrame(del_rows, columns=["permno", "delactiontype", "delistingdt",
                                                   "deldlydt", "delret"]),
        # string dtypes on purpose: the real SPY / FF files store numbers as strings
        "spy": pd.DataFrame({"permno": 84398, "dlycaldt": cal.strftime("%Y-%m-%d"),
                             "dlyret": [f"{x:.6f}" for x in np.expm1(spy_ret)]}),
        "ff": pd.DataFrame({"date": cal.strftime("%Y-%m-%d"),
                            "rf": [f"{x:.5f}" for x in np.full(T, 0.0001)]}),
    }
    return raw
