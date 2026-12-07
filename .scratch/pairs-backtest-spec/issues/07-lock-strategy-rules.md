# Lock the strategy rules

Type: grilling
Status: open
Blocked by: 02, 03

## Question

Given the literature constants (03) and the post-mortem (02), what are the complete, final trading rules?

Beyond the constants, decide:
- **Position sizing**: equal capital per pair? Dollar-neutral legs ($1 long / $1 short) or γ-weighted?
- **Max open pairs**, and what happens when more pairs qualify than slots (rank by p-value? half-life?).
- **Transaction costs**: one flat bps charge per leg per trade (what number?). Ignore borrow costs?
- **Idle capital**: earns nothing, or the risk-free rate (the old project's "Raw + Cash Interest")?
- Timing: signal on close t, trade on close t+1 (avoid same-bar look-ahead).

Written as a numbered rulebook a builder can implement without asking a question.
