# Write the locked spec

Type: task
Status: resolved
Assignee: Kevin (claimed 2026-12-08)
Blocked by: 05, 06, 07, 08, 11, 12

## Question

Assemble every resolved decision into one `spec.md` (data recipe, universe, sector rule, rulebook, evaluation, assumptions, documented shortcuts) that a builder can implement end to end. This is the destination; it also seeds the proposal/slides map.

## Answer

Resolved AFK, 2026-12-08.

Assembled every locked decision, verified on-disk parquet schema/dtype (`data/raw/` and `data/processed/panel_2005_2025.parquet`), validation assertion, 5-step daily trading loop, evaluation/tear-sheet formula, 7-row single-change robustness table, 10 documented shortcuts, and literature/CRSP CIZ reference into [`spec.md`](../../../spec.md), strictly adhering to `GLOSSARY.md`. This completes the destination of the backtest-spec map and directly seeds the upcoming proposal/slides and implementation efforts.
