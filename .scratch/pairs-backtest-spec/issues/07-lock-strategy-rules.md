# Lock the strategy rules

Type: grilling
Status: open
Assignee: Kevin (claimed 2026-12-08)
Blocked by: 02, 03

## Question

Given the literature constants (03) and the post-mortem (02), what are the complete, final trading rules?

Beyond the constants, decide:
- **Position sizing**: equal capital per pair? Dollar-neutral legs ($1 long / $1 short) or γ-weighted?
- **Max open pairs**, and what happens when more pairs qualify than slots (rank by p-value? half-life?).
- **Transaction costs**: one flat bps charge per leg per trade (what number?). Ignore borrow costs?
- **Idle capital**: earns nothing, or the risk-free rate (the old project's "Raw + Cash Interest")?
- Timing: signal on close t, trade on close t+1 (avoid same-bar look-ahead). GGR find this one-day wait costs ~30–55 bp/month (bid-ask bounce); accept it as the honest choice?
- **Max holding period** (surfaced by ticket 03): in GGR/RLF the 6-month trading period works as a time stop. Our "open trades run to their own exit" has no cap, so a trade that never converges and never hits |z| = 4 lives forever. Add a 6-month max hold, or force-close at the next reselection?
- **Literature vs. post-mortem conflict**: the post-mortem said keep 2-year formation, quarterly reselection and the half-life filter; the literature says 12 months, 6 months and no half-life filter. Confirm the literature values win (the rule is: constants come from literature).

Written as a numbered rulebook a builder can implement without asking a question.
