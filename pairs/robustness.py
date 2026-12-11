"""End-of-study single-change robustness table (spec.md Section 7.6).

Each variant changes exactly ONE thing relative to the headline and is run once.
These results are reported, never used to pick a "better" headline specification.

  1 Headline: gsubind pairs, 12m formation / 6m trading, rank by EG p-value
  2 GICS industry (gind)        3 GICS industry group (ggroup)   4 GICS sector (gsector)
  5 24-month formation           6 Quarterly reselection (80 cohorts of 3 months)
  7 RLF (2016): same EG screen, but rank qualifying pairs by SSD instead of p-value

Speed-up that does not change any result: the EG test of a pair only depends on the two
price series, so one screen at the broadest level (sector) contains the exact test results
for every narrower grouping. Variants 1-4 and 7 are filtered from that one screen.
"""
import pandas as pd

from . import backtest, data_prep, evaluation, selection


def summarize(name, sel, res, cohorts):
    st = evaluation.perf_stats(res["R"])
    tr = res["trades"]
    n_coh = len(cohorts)
    return {
        "variant": name,
        "avg_candidate_pairs": len(sel) / n_coh,
        "avg_selected_pairs": sel["selected"].sum() / n_coh,
        "total_trades": len(tr),
        "slot_util": float(res["exposed"].to_numpy().mean()),
        "hit_rate": float((tr["ret_trade"] > 0).mean()) if len(tr) else float("nan"),
        "stop_rate": float((tr["exit_reason"] == "stop_loss").mean()) if len(tr) else float("nan"),
        "excess_cagr": st["excess_cagr"], "ann_vol": st["ann_vol"],
        "sharpe": st["sharpe"], "max_dd": st["max_dd"],
    }


def run_one(wide, cohorts, sel, name):
    res = backtest.run_backtest(wide, cohorts, sel[sel["selected"]])
    return summarize(name, sel, res, cohorts), res


def run_robustness(raw, wide, calendar, cohorts, universe, headline_R, out_dir, first_year, last_year,
                   size=100):
    rows = []
    print("  screening all same-sector pairs once (serves variants 1-4 and 7) ...")
    broad = selection.screen_all(wide, cohorts, universe, group_col="gsector", verbose=False)
    broad.to_csv(out_dir / "robustness_screen_gsector.csv", index=False)

    for name, level in [("1 Headline (gsubind)", "gsubind"), ("2 GICS industry (gind)", "gind"),
                        ("3 GICS industry group (ggroup)", "ggroup"), ("4 GICS sector (gsector)", "gsector")]:
        sel = selection.select_pairs(selection.restrict_to_level(broad, level))
        row, res = run_one(wide, cohorts, sel, name)
        rows.append(row)
        if level == "gsubind":
            # consistency check: re-deriving the headline from the broad screen must give the same returns
            diff = (res["R"] - headline_R).abs().max()
            print(f"  variant 1 vs headline run: max abs daily-return difference = {diff:.2e}")
            if diff > 1e-12:
                raise AssertionError("robustness row 1 does not reproduce the headline")

    print("  variant 5: 24-month formation (new universes, eligibility on the 24m form_start) ...")
    co24 = data_prep.make_cohorts(calendar, "semi", 24, first_year, last_year)
    uni24, _ = data_prep.build_universe(co24, raw["dsf"], raw["sp500"], raw["ccm"], raw["hgic"], size)
    sel = selection.select_pairs(selection.screen_all(wide, co24, uni24, verbose=False))
    rows.append(run_one(wide, co24, sel, "5 24-month formation")[0])

    print("  variant 6: quarterly reselection (80 cohorts) ...")
    coq = data_prep.make_cohorts(calendar, "quarter", 12, first_year, last_year)
    uniq, _ = data_prep.build_universe(coq, raw["dsf"], raw["sp500"], raw["ccm"], raw["hgic"], size)
    sel = selection.select_pairs(selection.screen_all(wide, coq, uniq, verbose=False))
    rows.append(run_one(wide, coq, sel, "6 Quarterly reselection")[0])

    sel = selection.select_pairs(selection.restrict_to_level(broad, "gsubind"), rank_by="ssd")
    rows.append(run_one(wide, cohorts, sel, "7 RLF SSD ranking")[0])

    table = pd.DataFrame(rows)
    table.to_csv(out_dir / "robustness_table.csv", index=False)

    # EXPLORATORY multiple-testing sensitivity -- not part of the locked 7-row table, saved separately.
    # Same screen as the headline; only stronger evidence is demanded before a pair can qualify.
    base = selection.select_pairs(selection.restrict_to_level(broad, "gsubind"))
    extra_rows = []
    for name, extra in [("E1 Exploratory: BH-FDR q < 5% on 2*min(p_ij, p_ji)", base["q_bh"] < 0.05),
                        ("E2 Exploratory: min(p_ij, p_ji) < 1%", base["p"] < 0.01)]:
        s = base.drop(columns=["rank", "selected", "slot", "q_bh", "p_pair"]).copy()
        s.loc[s["reject_reason"].str.startswith("qualified"), "reject_reason"] = ""
        s["qualifies"] = s["qualifies"] & extra
        s.loc[~s["qualifies"] & (s["reject_reason"] == ""), "reject_reason"] = "stricter evidence filter"
        extra_rows.append(run_one(wide, cohorts, selection.select_pairs(s), name)[0])
    exploratory = pd.concat([table.iloc[[0]], pd.DataFrame(extra_rows)], ignore_index=True)
    exploratory.to_csv(out_dir / "exploratory_multiple_testing.csv", index=False)
    return table, exploratory


