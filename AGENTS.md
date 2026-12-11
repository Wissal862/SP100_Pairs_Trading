# AGENTS.md: instructions for AI coding agents in this project

- The method is locked in `spec.md`. Never change a strategy constant (`pairs/common.py`) after seeing results; robustness variants change one thing at a time and never replace the headline.
- Keep it simple: plain pandas/numpy/statsmodels functions, no frameworks or class hierarchies.
- `python main.py` runs everything. Paths come from `pairs/common.py`. Figures and tables go to `output/` (real data) or `output_synthetic/` (synthetic data, watermarked).
- Never present synthetic outputs as results. Never fabricate numbers: every number in the report must come from `output/`.
- Never commit `data/` (licensed WRDS files), `.env` or credentials.
- Every change to selection, trading or accounting needs a test with a hand-calculated expected value in `tests/`; run `python -m unittest discover -s tests -t .` before saying a task is done.
