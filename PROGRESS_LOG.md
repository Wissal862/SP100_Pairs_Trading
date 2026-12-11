# Progress log

## 2026-12-11 (Wissal, with Claude Code)

- Audited the repo on `wissal-backtest` (clean, up to date with `origin/wissal-backtest`; Kevin's work already merged). Read `spec.md`, all tickets and research notes, the meeting transcript, the assignment and the course code-submission guidelines. Findings are in `PROJECT_STATUS.md`.
- Found that **no executable code existed**: the WRDS pull and the panel/universe build had been run by Kevin but never committed. The WRDS parquet files are not on this machine.
- Created a course-pinned environment with uv (`requirements.txt`, Python 3.13).
- Implemented the pipeline from `spec.md` in plain pandas (`pairs/`, `main.py`). Data checks, selection, engine, tear sheet and robustness are separate stages.
- Wrote a synthetic WRDS-shaped data generator with the spec's edge cases planted (share class, IPO, cash merger, bankruptcy with NULL delisting return, missing return, GICS change, missing GICS history).
- Wrote the unittest suite. All tests pass on pandas 3.0.6 / numpy 2.5.3 / statsmodels 0.15.0.
- Multiple-testing simulation: the bidirectional EG rule has a ≈ 10.7% false-positive rate on independent random walks (≈ 6% one direction). Documented this, added diagnostics and two supplementary sensitivity rows; the baseline is unchanged.
- Drafted the report (`report/report_draft.md`): data and methodology sections written, results sections marked *pending real data*.

### Commands

```
uv venv --python 3.13 .venv
uv pip install --python .venv -r requirements.txt
.venv/Scripts/python -m unittest discover -s tests -t .
.venv/Scripts/python main.py --synthetic            # demo while WRDS data is missing
.venv/Scripts/python main.py                         # once data/raw/ is filled
```

### Real-data run (same day)
- Downloaded the WRDS tables through the REST API (`download_wrds.py`, token from the git-ignored `.env`). Counts match the audit exactly (one extra `co_hgic` row from a WRDS revision).
- First run stopped on the GICS-reshuffle check: spec §4.2 gives Best Buy's PERMNO (85914) for American Tower. Verified all 12 PERMNOs by ticker and corrected AMT to 86111. No strategy rule changed.
- All checks pass. Headline (locked): excess CAGR −0.59%, Sharpe −0.40, 461 trades, 51% stop-losses; no robustness variant is profitable. Results are in report §9–10 and §12.

### Post-baseline exploratory experiments (same day, after the results)
- Compared the meeting transcript with our implementation (`report/exploratory_analysis.md` §1).
- `exploratory.py` runs five single-change experiments motivated by the baseline results and the meeting: rolling/EWMA spread sd, universe size, entry threshold, what stopped spreads do afterwards, and size similarity / half-life. The script first checks that it reproduces the locked headline exactly. The only engine change is an optional per-day sd (the default path is unchanged and tested).
- Result: all 13 variants lose money (Sharpe −0.53 to −0.15). After a stop, spreads behave like random walks (19% revert within the period). Neither size similarity nor half-life predicts pair returns. The headline is unchanged and no variant was promoted.

### Independent review (branch `post-review-analysis`)
- Reproduced all seven review scripts on our data (paths only changed). No implementation error; the engine matches the reviewer's hand example exactly.
- Confirmed: low power of the 12-month EG screen, placebo outcomes similar to ours, 46/389 pairs with gamma < 0.25 behind 59% of the net loss, borderline significance once Newey-West errors are used, about -4% a year per deployed dollar. Qualified: the 1% stop rate for mean-reverting spreads (true parameters assumed) and the trade-level t-test (assumes independent trades).
- Report corrected: quotes now match the meeting transcript, no claimed approval of the top-100 proxy, Do & Faff / RLF numbers checked against the abstracts, decay claims removed, causal wording softened, allocated vs deployed capital, aggregate vs position-level neutrality.
- `post_review.py`: balanced-exposure variant (0.25 <= gamma <= 4), controlled SSD-selection comparison and a GGR-style distance strategy that reuses the engine. All lose less than the baseline; none is profitable after costs. No new headline.

### Data diagnostics (branch `data-diagnostics`, no strategy change, no backtest)
- Ran the reviewer's `data_diagnostics.py` unchanged on the real data; its rebuilt universe is identical to the baseline universe in all 40 cohorts.
- Added `diagnostics_checks.py`: simulated reference values (no cointegration vs 20-day half-life) for the D09 statistics, persistence for all three spreads, and a fixed-direction version of D10 (the reviewer's D10 mixes A-on-B and B-on-A slopes).
- Finding: prices behave like unit-root series (rarely rejected, which is not proof) and sub-industry peers co-move persistently. Out of sample, the selected spreads as a group cross their formation mean about 3 times per 6 months, as in a no-cointegration simulation (8-9 with a simulated 20-day half-life), for all three spread constructions. This does not show that every selected pair is spurious. Hedge ratios move by about 0.3 between overlapping cohorts. Write-up: `report/data_diagnostics_review.md`.
- Security-level or per-pair files (D01, D04, D08, D10, D11, C3 per pair) stay local; only aggregates are committed. NYU's subscription terms are not public, so we kept the cautious rule. Synthesis for discussion: `report/data_synthesis.md`.

### Next
1. Both of us read the report; fill in `ai_log/AI_USAGE.md`.
