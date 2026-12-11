# AI usage summary

(Half a page, read together with `ai_log/prompts_and_sessions/`. Sections marked TODO must be written by us in our own words before submission.)

## Tools and models
- Claude Code (Anthropic, Claude Opus) in VS Code:
  - research tickets (literature constants, CRSP CIZ delisting rules, WRDS access) and the locked `spec.md` (Kevin's sessions, Dec 7–10);
  - implementation of the pipeline, tests, validation report and report draft (Wissal's session, Dec 11).
- TODO: list any other tools (ChatGPT for the early plan in `Actionables or plan based on chatgpt.txt`, ...).

## Context you gave the agent
- `spec.md` (locked specification), `GLOSSARY.md`, the tickets in `.scratch/pairs-backtest-spec/`, the meeting transcript with Prof. Conklin, the assignment e-mail, the course code-submission guidelines.
- Standing instructions: never change a locked parameter after seeing results; keep the code simple (plain pandas); never present synthetic output as results; never commit WRDS data or credentials.

## Workflow
Spec first (every constant fixed from the literature before any backtest) -> agent implements one stage at a time -> unit tests with hand-calculated expected values -> end-to-end run on synthetic data -> run on real WRDS data -> report.

## How you checked the agent's work
- Unit tests whose expected P&L we can compute by hand (`VALIDATION.md`), plus accounting identities checked on every run.
- Hard-fail data checks against known real events (Lehman −60%, Anheuser-Busch +2.07%, SVB, Signature Bank, GICS reshuffles).
- Reconciliation of the rebuilt universe and panel against the earlier build.
- TODO: our own spot checks (e.g. reading the trade ledger for a known pair such as KO/PEP, re-computing one trade in Excel).

## What we did ourselves, and what went wrong
- TODO (in our own words): design decisions we made (universe fallback, sub-industry pairing, frozen sigma, ...), and mistakes the agent made and how we caught them. Examples found during the build: a pandas map on an empty series crashed the data checks; a sub-period definition had the wrong shape; the research notes understated the multiple-testing problem of the bidirectional Engle-Granger screen (simulation shows ~10.7% instead of 5%).

## Prompt and session files included
- TODO: export the Claude Code sessions into `ai_log/prompts_and_sessions/` (remove any token or private path first).
