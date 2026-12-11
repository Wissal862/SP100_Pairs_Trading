"""Run the whole study: data checks -> universe -> pair selection -> backtest -> tear sheet
-> robustness table.

    python main.py                     # real WRDS data in data/raw/  -> output/
    python main.py --synthetic         # SYNTHETIC demo data          -> output_synthetic/
    python main.py --skip-robustness   # headline only (robustness takes ~10 minutes)

If data/raw/ is missing, main.py says which files are missing and runs the synthetic demo
instead, so the code path can always be checked. Synthetic outputs are watermarked and
must never be reported as historical results.
"""
import sys
import time

import pandas as pd

from pairs import backtest, data_prep, evaluation, robustness, selection, synthetic
from pairs.common import (DATA_PROCESSED, DATA_RAW, FIRST_TRADE_YEAR, LAST_TRADE_YEAR,
                          OUTPUT, OUTPUT_SYNTHETIC, UNIVERSE_SIZE, GROUP_LEVEL, N_SLOTS,
                          ENTRY_Z, EXIT_Z, STOP_Z, COST_PER_LEG, P_THRESHOLD, FORMATION_MONTHS)


def step(msg):
    print(f"\n[{time.strftime('%H:%M:%S')}] {msg}")


def reconcile_with_kevin(universe, panel, out_dir):
    """If Kevin's pre-built files are present, compare them with our rebuild."""
    uni_k = DATA_RAW / "universe_40_periods.parquet"
    pan_k = DATA_PROCESSED / "panel_2005_2025.parquet"
    rows = []
    if uni_k.exists():
        k = pd.read_parquet(uni_k)
        ours = universe[["period_id", "permno", "cap_rank"]]
        m = ours.merge(k[["period_id", "permno", "cap_rank"]], on=["period_id", "permno"],
                       how="outer", suffixes=("_ours", "_kevin"), indicator=True)
        rows += [{"item": "universe rows only in ours", "value": int((m["_merge"] == "left_only").sum())},
                 {"item": "universe rows only in Kevin's", "value": int((m["_merge"] == "right_only").sum())},
                 {"item": "universe rows with different cap_rank",
                  "value": int((m["_merge"].eq("both") & (m["cap_rank_ours"] != m["cap_rank_kevin"])).sum())}]
    if pan_k.exists():
        k = pd.read_parquet(pan_k, columns=["date", "permno", "ret", "delisted_flag"])
        k["date"] = pd.to_datetime(k["date"])
        m = panel[["date", "permno", "ret"]].merge(k, on=["date", "permno"], how="right",
                                                   suffixes=("_ours", "_kevin"))
        rows += [{"item": "Kevin panel rows", "value": len(k)},
                 {"item": "Kevin panel rows missing from ours", "value": int(m["ret_ours"].isna().sum())},
                 {"item": "max |ret ours - ret Kevin|", "value": float((m["ret_ours"] - m["ret_kevin"]).abs().max())},
                 {"item": "Kevin delisting rows", "value": int(k["delisted_flag"].sum())}]
    if rows:
        pd.DataFrame(rows).to_csv(out_dir / "reconciliation_with_kevin.csv", index=False)
        print(pd.DataFrame(rows).to_string(index=False))
    else:
        print("  Kevin's processed files not found; skipped.")


def run(raw, out_dir, real_data, run_robust=True):
    t0 = time.time()
    watermark = "" if real_data else "SYNTHETIC DATA - NOT A HISTORICAL RESULT"
    out_dir.mkdir(parents=True, exist_ok=True)
    checks_dir = out_dir / "data_checks"
    checks_dir.mkdir(exist_ok=True)
    pd.Series({"ENTRY_Z": ENTRY_Z, "EXIT_Z": EXIT_Z, "STOP_Z": STOP_Z, "COST_PER_LEG": COST_PER_LEG,
               "P_THRESHOLD": P_THRESHOLD, "N_SLOTS": N_SLOTS, "GROUP_LEVEL": GROUP_LEVEL,
               "FORMATION_MONTHS": FORMATION_MONTHS, "UNIVERSE_SIZE": UNIVERSE_SIZE,
               "DATA": "WRDS (real)" if real_data else "SYNTHETIC"}).to_csv(out_dir / "run_config.csv")

    step("1. Build the daily return panel")
    panel, normal_fills, delist_fills = data_prep.build_panel(raw["dsf"], raw["delists"])
    calendar = data_prep.trading_calendar(raw["dsf"])
    wide = data_prep.to_wide(panel, calendar)
    p05 = panel[panel["date"] >= "2005-01-01"]
    print(f"  raw rows {len(raw['dsf']):,}; panel rows {len(panel):,} "
          f"(2005+: {len(p05):,}); securities {panel['permno'].nunique()} (2005+: {p05['permno'].nunique()}); "
          f"trading days {len(calendar):,}; delisting rows {int(panel['delisted_flag'].sum())}")
    normal_fills.to_csv(checks_dir / "normal_day_zero_fills_full_panel.csv", index=False)
    delist_fills.to_csv(checks_dir / "delisting_return_fills.csv", index=False)
    print(f"  delisting-return fills:\n{delist_fills.to_string(index=False)}")

    step("2. Build the 40 point-in-time universes")
    cohorts = data_prep.make_cohorts(calendar, "semi", FORMATION_MONTHS, FIRST_TRADE_YEAR, LAST_TRADE_YEAR)
    universe, drops = data_prep.build_universe(cohorts, raw["dsf"], raw["sp500"], raw["ccm"], raw["hgic"],
                                               UNIVERSE_SIZE)
    universe.to_csv(out_dir / "universe_by_cohort.csv", index=False)
    drops.to_csv(checks_dir / "eligibility_drops.csv", index=False)
    print(f"  {universe['period_id'].nunique()} cohorts x {UNIVERSE_SIZE}; distinct companies "
          f"{universe['permco'].nunique()}, distinct securities {universe['permno'].nunique()}; "
          f"drops ipo {drops['drop_ipo'].min()}-{drops['drop_ipo'].max()}, ccm max {drops['drop_ccm'].max()}, "
          f"gics max {drops['drop_gics'].max()}")

    step("3. Hard-fail data checks (spec Section 4)")
    checks, active_fills = data_prep.validate_data(universe, drops, panel, wide, raw["dsf"], raw,
                                                   len(cohorts), real_data, UNIVERSE_SIZE)
    checks.to_csv(checks_dir / "validation_checks.csv", index=False)
    active_fills.to_csv(checks_dir / "active_window_zero_fills.csv", index=False)
    print(checks.to_string(index=False))
    if real_data:
        reconcile_with_kevin(universe, panel, checks_dir)

    step("4. Engle-Granger screen and top-20 selection (formation data only)")
    screen = selection.screen_all(wide, cohorts, universe, GROUP_LEVEL, P_THRESHOLD)
    sel = selection.select_pairs(screen, N_SLOTS, "p")
    null = selection.null_rejection_rate(n_sims=2000, n_obs=int(screen["n_obs"].median()))
    pd.Series(null).to_csv(out_dir / "eg_null_size_simulation.csv")
    mt = selection.multiple_testing_table(sel, null["size_min_of_both_directions"], N_SLOTS)
    mt.to_csv(out_dir / "multiple_testing_by_cohort.csv", index=False)
    print(f"  false-positive rate on independent random walks: one direction "
          f"{null['size_one_direction']:.1%}, min of both directions {null['size_min_of_both_directions']:.1%}, "
          f"2 x min (Bonferroni) {null['size_bonferroni_2x_min']:.1%}")
    print(f"  per cohort: candidates {mt['candidates'].median():.0f} (median), qualifying "
          f"{mt['qualifying'].median():.0f}, expected by chance {mt['expected_false_positives'].median():.1f}")

    step("5. Walk-forward backtest")
    res = backtest.run_backtest(wide, cohorts, sel[sel["selected"]], N_SLOTS, ENTRY_Z, EXIT_Z, STOP_Z, COST_PER_LEG)
    # independent accounting checks
    tr = res["trades"]
    assert abs(tr["pnl_port"].sum() - res["R"].sum()) < 1e-10, "trade P&L does not add up to portfolio P&L"
    assert len(res["R"]) == ((calendar >= cohorts["trade_start"].min()) & (calendar <= cohorts["trade_end"].max())).sum()
    print(f"  {len(tr)} trades; accounting check passed (sum of trade P&L = sum of daily R_p)")

    step("6. Tear sheet")
    headline, _, figs = evaluation.make_tear_sheet(res, sel, cohorts, raw["rf"], raw["spy"], raw["delists"],
                                                   out_dir, watermark, null["size_min_of_both_directions"])
    print(headline.to_string())

    if run_robust:
        step("7. Robustness table (single-change variants)")
        table, exploratory = robustness.run_robustness(raw, wide, calendar, cohorts, universe, res["R"],
                                                       out_dir, FIRST_TRADE_YEAR, LAST_TRADE_YEAR, UNIVERSE_SIZE)
        print(table.to_string(index=False))
        print("\n  EXPLORATORY (not part of the locked analysis):")
        print(exploratory.to_string(index=False))
    print(f"\nDone in {time.time() - t0:.0f}s. Results in {out_dir.name}/"
          + ("" if real_data else "  (SYNTHETIC DATA - not historical results)"))


def main():
    args = sys.argv[1:]
    run_robust = "--skip-robustness" not in args
    missing = data_prep.missing_raw_files(DATA_RAW)
    if "--synthetic" in args or missing:
        if missing and "--synthetic" not in args:
            print("WRDS data not found in data/raw/. Missing: " + ", ".join(missing))
            print("Running the SYNTHETIC demo instead (results are NOT historical).")
        step("Generating synthetic data")
        raw = data_prep.clean_raw(synthetic.make_synthetic_raw())
        run(raw, OUTPUT_SYNTHETIC, real_data=False, run_robust=run_robust)
    else:
        step("Loading WRDS data from data/raw/")
        run(data_prep.load_raw(DATA_RAW), OUTPUT, real_data=True, run_robust=run_robust)


if __name__ == "__main__":
    main()
