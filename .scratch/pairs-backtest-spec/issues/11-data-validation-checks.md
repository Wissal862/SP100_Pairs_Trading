# Data validation checks

Type: grilling
Status: open
Assignee: Kevin (claimed 2026-12-08)
Blocked by: 05, 06, 12

## Question

Prof. Conklin stressed testing AI-written data code. Which checks, run on the built panel from [Universe and data recipe](05-universe-and-data-recipe.md), prove it's right, and which ones fail the build rather than just warn?

Candidates to decide on:
- Universe size per ranking date (100 companies) and drop counts per eligibility filter (IPOs/spin-offs and known unlinked securities only; beyond a handful = bug).
- No duplicate `(date, permno)`, and one security per company per ranking date.
- Count of 0%-filled normal-day returns (expect ≈ 0 in large caps), and the list of delisting-return fills (verifying `DlyDelFlg='Y'` rows survive CCM/GICS left joins and use `abs(DlyPrc)`).
- Known events present with sane values: Lehman 2008-09-18 ≈ −60%, Anheuser-Busch 2008-11-18 ≈ +2%, SVB / Signature 2023-03-13 ≈ −99%.
- GICS: every universe member has a sub-industry (`gsubind`) and higher GICS levels on every date, and the 2016 Real Estate and 2018 Communication Services moves show up.
- Spot-check a few `tr_index` series against an independent price source (which one, given WRDS-only?).
