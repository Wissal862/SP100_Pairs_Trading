# Cointegration pairs trading on US large caps, 2006–2025

NYU Hedge Fund Strategies (Prof. James Conklin), final project.

We backtest a cointegration-based mean-reversion pairs strategy on a point-in-time universe of the 100 largest S&P 500 companies. Pairs are re-selected every six months from 2006 to 2025, using CRSP total returns with delistings, historical GICS codes and no look-ahead. The locked method is in [`spec.md`](spec.md), the vocabulary in [`GLOSSARY.md`](GLOSSARY.md) and the current status in [`PROJECT_STATUS.md`](PROJECT_STATUS.md).

## Layout

```
main.py                 runs everything (data checks -> selection -> backtest -> tear sheet -> robustness)
pairs/common.py         paths + the locked strategy constants
pairs/data_prep.py      raw WRDS -> return panel, cohort dates, top-100 universes, hard-fail checks
pairs/selection.py      bidirectional Engle-Granger screen, OLS hedge ratio, top-20 selection
pairs/backtest.py       per-pair 5-step daily state machine, 20 capital slots
pairs/evaluation.py     tear-sheet metrics, tables (CSV) and figures (PNG)
pairs/robustness.py     single-change robustness variants
pairs/synthetic.py      SYNTHETIC WRDS-shaped data for tests and the demo run
tests/                  unittest suite (hand-calculated P&L, biases, delistings, ...)
report/                 report draft (Markdown -> Word)
VALIDATION.md           what was tested, expected vs actual
```

## Reproduce

1. Create the environment (Python 3.13, course library versions plus `pyarrow`):
   ```
   uv venv --python 3.13 .venv
   uv pip install --python .venv -r requirements.txt
   ```
2. Download the WRDS files into `data/raw/` with `.venv/Scripts/python download_wrds.py` (needs `WRDS_TOKEN=...` in a git-ignored `.env`; ~20 min, resumable). The files are licensed and never committed.
3. Run the tests and the study:
   ```
   .venv/Scripts/python -m unittest discover -s tests -t .     # ~10 s
   .venv/Scripts/python main.py                                # real data -> output/  (~20 min incl. robustness)
   .venv/Scripts/python main.py --skip-robustness              # headline only (~3 min)
   .venv/Scripts/python main.py --synthetic                    # SYNTHETIC demo -> output_synthetic/
   ```
   (On macOS/Linux use `.venv/bin/python`.)

4. Report: generate the result tables from `output/`, then build the Word version (pandoc is fetched in a throwaway environment; it is not a project dependency):
   ```
   .venv/Scripts/python report/results_tables.py          # -> report/results_tables.md
   .venv/Scripts/python report/make_diagrams.py           # -> report/figures/
   cd report && uv run --no-project --with pypandoc_binary python -c "import pypandoc; pypandoc.convert_file('report_draft.md','docx',outputfile='report_draft.docx',extra_args=['--resource-path=.'])"
   ```

5. Post-baseline exploratory experiments (run once after the locked study; real data only, ~40 min). They change one thing at a time and never replace the headline:
   ```
   .venv/Scripts/python exploratory.py                    # -> output/exploratory/, write-up in report/exploratory_analysis.md
   ```

6. Post-review analysis (exploratory, real data only, ~5 min): inference, capital definitions, hedge-ratio diagnostics, a balanced-exposure variant and a GGR-style distance benchmark:
   ```
   .venv/Scripts/python post_review.py                    # -> output/post_review/, write-up in report/post_review_analysis.md
   .venv/Scripts/python data_diagnostics.py               # reviewer's data diagnostics -> diagnostics_out/ (no backtest)
   .venv/Scripts/python diagnostics_checks.py             # reference values and D10 fix -> diagnostics_out/C1-C3, write-up in report/data_diagnostics_review.md
   ```

If `data/raw/` is missing, `main.py` lists the missing files and runs the synthetic demo instead. Synthetic outputs are watermarked and are **not** historical results.

The study needs licensed WRDS data, so it cannot be fully self-contained as the course code rules ask. Everything else follows them: plain `.py` files, one command, relative paths, outputs saved to `output/`.

## Main outputs (`output/`)

| File | Content |
|---|---|
| `headline_metrics.csv` | excess CAGR, volatility, Sharpe, max drawdown, SPY beta/alpha/correlation, trade statistics, diversification |
| `daily_returns.csv`, `daily_slot_returns.csv` | daily portfolio excess returns (net and gross) and the 20 slot series |
| `trade_ledger.csv` | every trade: pair, hedge ratio, signal/entry/exit dates, exit reason, return, P&L contribution |
| `pair_selection_diagnostics.csv` | every candidate pair: GICS, p-values both ways, γ, c, σ, rank, rejection reason, BH q-value |
| `exit_reasons.csv`, `cohort_table.csv`, `subperiods.csv`, `regimes.csv`, `gross_vs_net.csv` | tear-sheet tables |
| `top10_trades.csv`, `bottom10_trades.csv`, `delisting_trades.csv` | trade-level attribution |
| `multiple_testing_by_cohort.csv`, `eg_null_size_simulation.csv` | multiple-testing diagnostics |
| `robustness_table.csv` | the 7 locked single-change variants |
| `exploratory_multiple_testing.csv` | EXPLORATORY: headline vs. stricter evidence filters (BH-FDR, p < 1%) |
| `fig1..fig5_*.png` | equity curve, drawdown, cohort returns, exit reasons, selection funnel |
| `data_checks/` | validation results, logged fills, eligibility drops, reconciliation with Kevin's files |

See [`PROGRESS_LOG.md`](PROGRESS_LOG.md) for the work log.
