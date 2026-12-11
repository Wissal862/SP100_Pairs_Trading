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

### Next
1. Copy Kevin's `data/raw/*.parquet` (and `data/processed/panel_2005_2025.parquet`) into place, then run `main.py`.
2. Check `output/data_checks/` (all checks pass; reconciliation with Kevin shows 0 differences).
3. Fill in report §9–10 from `output/`.
