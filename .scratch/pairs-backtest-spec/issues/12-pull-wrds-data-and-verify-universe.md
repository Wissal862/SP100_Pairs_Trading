# Pull WRDS data and verify the universe

Type: task
Status: open
Assignee: Kevin (claimed 2026-12-08)
Blocked by: 01, 05, 06

## Question

Can we actually download the full 2005–2025 WRDS dataset with our `.env` REST API token (no throttling, truncation, or schema surprises across all ~996 S&P 500 securities), and does the universe recipe from [Universe and data recipe](05-universe-and-data-recipe.md) + [Sector mapping rule](06-sector-mapping-rule.md) produce a clean, sensible 100-company universe across every 6-month ranking date?

Execute and record:
1. Pull and cache the reference tables (`crsp.dsp500list_v2`, `crsp.stkdelists`, `comp.co_hgic`, `crsp.ccmxpf_linktable`) to `data/raw/`.
2. Pull and cache `crsp.dsf_v2` (2005–2025) for every S&P 500 `PERMNO` touching 2005–2025 (`limit=50000` per security, asserting `rows < 50000`), recording pull time, row counts, and any API errors.
3. Build and audit the 40 semi-annual universes (formation windows starting Jan 2005 through Jul 2024, trading Jan 2006 through Dec 2025):
   - Exact drop counts per eligibility filter (trading at formation start, CCM link, GICS history) on every ranking date.
   - Multi-share-class companies (PERMCOs with >1 PERMNO) and which security wins.
   - Spot-check major names across eras (e.g., GE, XOM, MSFT, LEH before Sep 2008, AAPL, META, NVDA) and sub-industry candidate-pair counts per period.
   - Missing-return and delisting-return counts inside the universe.
