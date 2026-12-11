"""Shared paths and the locked strategy constants.

Every constant below is fixed in spec.md (Section 6.1) *before* any backtest was run.
Robustness variants change one of them at a time in robustness.py; the headline run
never changes them.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]      # project folder
DATA_RAW = ROOT / "data" / "raw"                 # WRDS parquet files (git-ignored, licensed)
DATA_PROCESSED = ROOT / "data" / "processed"     # optional: Kevin's pre-built panel, for reconciliation
OUTPUT = ROOT / "output"                         # results from real data
OUTPUT_SYNTHETIC = ROOT / "output_synthetic"     # results from the synthetic demo data

DAYS_PER_YEAR = 252

# ---- Locked strategy constants (spec.md Section 6.1) ----
FIRST_TRADE_YEAR = 2006
LAST_TRADE_YEAR = 2025
FORMATION_MONTHS = 12          # formation window length
TRADING_MONTHS = 6             # trading period length (= reselection cadence)
UNIVERSE_SIZE = 100            # top-100 eligible S&P 500 companies by market cap
GROUP_LEVEL = "gsubind"        # pairs must share the 8-digit GICS sub-industry
P_THRESHOLD = 0.05             # Engle-Granger p-value cut-off
N_SLOTS = 20                   # max pairs per cohort = number of capital slots
ENTRY_Z = 2.0                  # open when |z| >= 2
EXIT_Z = 0.0                   # close when z crosses 0
STOP_Z = 4.0                   # stop out (and retire the pair) when |z| >= 4
COST_PER_LEG = 0.0005          # 5 bps per leg per one-way trade
