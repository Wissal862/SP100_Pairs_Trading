# Project status

Last updated: 2026-12-11, branch `wissal-backtest`.

## 1. What was already done (before this session)

All of it is research and specification. It lives in `spec.md`, `GLOSSARY.md` and `.scratch/pairs-backtest-spec/`:

- WRDS access tested. The REST API token works. There is no point-in-time S&P 100 on our WRDS subscription, so the fallback universe is the top 100 eligible S&P 500 companies by market cap (tickets 01, 10).
- Post-mortem of the old notebook (ticket 02). It found survivorship and look-ahead bias, shared-leg bugs, a flat 3% cash return, and parameter snooping.
- Strategy constants taken from the literature: GGR 2006, RLF 2016 (ticket 03).
- CRSP CIZ delisting behaviour (ticket 04). The delisting return sits on the `DlyDelFlg='Y'` row, and `stkdelists.delret` must never be added on top.
- Universe and data recipe (05), sector rule (06), strategy rulebook (07), evaluation and tear sheet (08), data checks (11), WRDS pull and universe audit (12).
- `spec.md`: the locked specification (ticket 09).

## 2. Documentation only vs. executable code

| Item | Before this session | Now |
|---|---|---|
| WRDS download script | run by Kevin, **not committed** | `download_wrds.py` (REST API, token from git-ignored `.env`) |
| Panel and universe build (`panel_2005_2025`, `universe_40_periods`) | run by Kevin, **not committed** | `pairs/data_prep.py` (rebuilt from the raw files) |
| 5 hard-fail data checks | documented results only | `pairs/data_prep.py::validate_data` |
| EG screen and top-20 selection | spec only | `pairs/selection.py` |
| Trading engine (5-step loop, 20 slots) | spec only | `pairs/backtest.py` |
| Tear sheet (Section 7) | spec only | `pairs/evaluation.py` |
| Robustness table (Section 7.6) | spec only | `pairs/robustness.py` |
| Tests | none | `tests/` (unittest, 46 tests) |
| Report | none | `report/report_draft.md` |

`python main.py` runs everything. See `README.md`.

## 3. Data files

WRDS files are downloaded with `python download_wrds.py` (token in the git-ignored `.env`), or copied from Kevin. They are git-ignored (licensed). Paths:

| Needed for | Path | Status |
|---|---|---|
| everything | `data/raw/dsf_v2_sp500_2004_2025.parquet` | present (downloaded 2026-12-11) |
| universe | `data/raw/dsp500list_v2.parquet` | present (downloaded 2026-12-11) |
| universe (GICS) | `data/raw/co_hgic.parquet` | present (downloaded 2026-12-11) |
| universe (CCM link) | `data/raw/ccmxpf_linktable.parquet` | present (downloaded 2026-12-11) |
| delisting fallback and table | `data/raw/stkdelists.parquet` | present (downloaded 2026-12-11) |
| beta / correlation | `data/raw/spy_2004_2025.parquet` | present (downloaded 2026-12-11) |
| risk-free rate | `data/raw/ff_factors_daily_2004_2025.parquet` | present (downloaded 2026-12-11) |
| reconciliation only (optional) | `data/raw/universe_40_periods.parquet`, `data/processed/panel_2005_2025.parquet` | not available (not needed) |

Without them, `main.py` runs on **synthetic** WRDS-shaped data (`pairs/synthetic.py`). Its output goes to `output_synthetic/`, with every figure watermarked. **None of those numbers are results.**

**Update 2026-12-11:** the data was downloaded independently with `download_wrds.py` and is now in `data/raw/` (git-ignored). Every audit figure is reproduced (`VALIDATION.md` §3), all hard-fail checks pass, and the real results are in `output/` and report §9–10.

## 4. Inconsistencies and methodological concerns found

1. **No build code was committed.** The audit numbers could not be reproduced from the repo. We rewrote the build from the spec, and `main.py` compares it with Kevin's files when they are present (`output/data_checks/reconciliation_with_kevin.csv`).
2. **Bidirectional EG screen is more anti-conservative than the notes say.** *(Verified 2026-12-11 with three nulls: independent random walks, random walks with drift, and correlated shocks with ρ = 0.6; 2,000 draws each, s.e. ≈ 0.7 pts. One direction: 6–7%; min of both: 10–11%; Bonferroni 2·min: 5–6%. The FDR diagnostic and the exploratory row E1 therefore use BH on p_pair = min(1, 2·min(p_ij, p_ji)). Exploratory rows are saved in `exploratory_multiple_testing.csv`, separate from the locked `robustness_table.csv`.)* `literature-constants.md` says taking the lower of two p-values "barely matters". Our simulation on independent random walks (252 days, 2,000 draws) gives a false-positive rate of **≈ 6% one direction and ≈ 10.7% for min of both directions**. With ~92 candidates per cohort, ~10 pairs are expected to "pass" by chance alone. Many of the top 20 may therefore not be truly cointegrated. **The locked baseline is not changed.** We report the expected-false-positive count per cohort (`multiple_testing_by_cohort.csv`) plus two clearly labelled supplementary rows (BH-FDR q < 5%, p < 1%) under the robustness table.
3. **Superseded statements in older notes.** These are not errors in `spec.md`, but readers should not quote them:
   - Ticket 12 says "only 1 mid-window normal-day missing return (REGN)"; ticket 11 and the spec say 3 stock-period rows (ABBV + REGN twice).
   - The audit says open 2008H1 LEH trades "could still carry into Sep 2008"; under the locked self-contained cohorts they cannot (spec 7.4).
   - The audit table says 977 S&P 500 PERMNOs touch 2005–2025 in `dsp500list_v2`; the spec says 985 in `dsf_v2`. These count different tables; the code prints both.
4. **Spec hard-codes Kevin's interpreter** (`C:\Users\kzhan\...`, pandas 2.3.2). We use relative paths and the course-pinned environment (`requirements.txt`: pandas 3.0.6, numpy 2.5.3, statsmodels 0.15.0, Python 3.13). The tests pass there.
5. **Course code rules vs. licensed data.** The course checker expects all inputs as CSV inside the project folder. WRDS data cannot be redistributed, so the submission cannot be self-contained. We state this in the README. The synthetic fallback keeps `python main.py` runnable.
6. **Choices that differ from the professor's meeting and our early layout doc.** The early plan was annual universe updates, quarterly hedge-ratio updates and a rolling 90-day σ. The spec instead uses semi-annual cohorts and a formation-frozen σ (GGR/RLF). Prof. Conklin said "just pick a method", so this is defensible, but the report explains it. Quarterly reselection is robustness row 6.
7. **Assignment questions out of scope.** These are a "shutoff signal" and NLP on news. They are not implemented (spec 1.3). We answer the shutoff question indirectly with the GFC/COVID regime table and say so explicitly.
8. **Citations not read in full** (from `literature-constants.md`): Do & Faff (2010, 2012), Caldeira & Moura (2013) and Dunis et al. (2010) are known only via Krauss (2017) or abstracts. Vidyamurthy (2004) is cited from memory. The report marks these and must not over-claim.
9. **Cash accounting (spec §6.4 vs shortcut 9).** For γ ≠ 1 an open slot is net long or short `pos·(w_A − w_B)` dollars. Financing that at rf (shortcut 9) implies an extra excess-return term `−pos·(w_A − w_B)·rf`, which the locked §6.4 formula omits. The headline keeps the locked formula; `headline_metrics.csv` reports `check_*_incl_net_financing` to show the size of the omission.
10. **Reference checks (2026-12-11).** Confirmed against abstracts or publisher pages: Do & Faff 2010 (FAJ 66(4)), Do & Faff 2012 (JFR 35(2)), RLF 2016 (QF 16(10)), MacKinnon 2010 (QED WP 1227), Schwarz, Walter & Weiss (JFQA 2026). The authors are *P.* Schwarz, *D.* Walter and P. Weiss; `spec.md` §9 wrongly gives C. and E. Shumway's −30% comes via Schwarz et al. (the 1997 full text is paywalled). Vidyamurthy's log-price formulation is known only from secondary sources. Caldeira & Moura 2013 and Dunis et al. 2010 exist but are not needed in the report, so we dropped them.
11. **Two implementation simplifications** (documented in `pairs/data_prep.py`; neither changes any result):
   - The panel starts in 2004 rather than 2005. The log-spread intercept absorbs the index base, so γ, σ and z are unchanged.
   - Daily GICS columns are not joined onto the panel, because pairing uses GICS frozen on the rank date.

## 5. Remaining tasks

- [x] **P0** WRDS data in `data/raw/` (downloaded with `download_wrds.py`; Kevin's files no longer needed).
- [x] **P0** `python main.py` on real data: all hard-fail checks pass, audit figures reproduced.
- [x] **P1** Real tables and figures in `report/report_draft.md` §3.5, §6.5, §7.5, §9–10, §12; Word version rebuilt.
- [x] **P2** Robustness and exploratory multiple-testing rows reviewed and discussed in §10.
- [ ] **P1** Both of us read the report and fill in `ai_log/AI_USAGE.md` in our own words.
- [ ] **P3** Final formatting; the checker run (`check_submission.py`) if the final project uses it.
