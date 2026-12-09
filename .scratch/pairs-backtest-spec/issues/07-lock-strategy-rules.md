# Lock the strategy rules

Type: grilling
Status: resolved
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

## Answer

Resolved by grilling, 2026-12-08. Literature constants win over the post-mortem across the board, and every execution/accounting choice takes the simplest self-contained formulation.

### Strategy Rulebook

1. **Schedule & self-contained cohorts (40 trading periods, `2006H1`–`2025H2`):**
   - Each cohort consists of a **12-calendar-month formation window** `[form_start .. rank_date]` (~252 trading days; first window `2005-01-03 .. 2005-12-30`) followed by a **non-overlapping 6-calendar-month trading period** `[trade_start .. trade_end]` (~126 trading days; first period `2006-01-03 .. 2006-06-30`), using the exact boundary dates in `universe_40_periods.parquet`.
   - Every cohort starts flat on `trade_start` and force-closes any still-open positions at the close of `trade_end` (matching GGR 2006 and RLF 2016). No positions carry across `trade_end`; `trade_end` acts as the implicit 6-month maximum holding period.

2. **Candidate pool, bidirectional Engle–Granger screen & top-20 cap:**
   - On `rank_date`, form all unordered pairs `{i, j}` of securities in that cohort's 100-company **universe** that share the same GICS **sub-industry** (`gsubind`) on `rank_date`.
   - Over `t ∈ [form_start .. rank_date]`, let `y_{k,t} = log(tr_index_{k,t})`. Run the two-step Engle–Granger test (`statsmodels.tsa.stattools.coint(y_A, y_B, trend='c', autolag='aic')`) in **both** orderings `(i, j)` and `(j, i)`, and keep the ordered pair `(A, B)` with the lower MacKinnon *p*-value (break exact ties by `permno_A < permno_B`).
   - Fit OLS with intercept on `[form_start .. rank_date]` in that winning direction: `y_{A,t} = c + γ · y_{B,t} + e_t`, and compute the formation residual standard deviation `σ = std(e_t, ddof=1)` (residual mean is `0` by OLS construction).
   - Keep pairs satisfying **`p < 0.05` and `γ > 0`** (and `σ > 0`). Apply **no half-life filter** and **no per-sub-industry cap**.
   - Rank qualifying pairs by ascending *p*-value (break ties by `(min(permno_A, permno_B), max(permno_A, permno_B))`) and select the **top `M ≤ 20` pairs** (`N_max = 20`; trade fewer if fewer than 20 pass, or 0 if none pass).
   - Freeze `(A, B, γ, c, σ)` for the entire 6-month trading period.

3. **Spread & z-score signal:**
   - For each selected pair `(A, B)` and each trading day `t ∈ [trade_start .. trade_end]` while both legs remain listed:
     `s_t = log(tr_index_{A,t}) - γ · log(tr_index_{B,t}) - c` and `z_t = s_t / σ`.

4. **Independent per-pair books & hedge-ratio leg weights (`1 : γ`):**
   - Every selected pair is tracked in its own independent pair book `pos ∈ {-1, 0, +1}` (`+1` = long spread: long A, short B; `-1` = short spread: short A, long B; `0` = flat). Two pairs sharing a security never net or overwrite each other's state.
   - Within each active slot, per `$1` of slot gross exposure, leg weights are fixed from formation at **`w_A = 1 / (1 + γ)`** on Leg A and **`w_B = γ / (1 + γ)`** on Leg B (`w_A + w_B = 1`, dollar ratio `w_A : w_B = 1 : γ`, matching the `log A - γ log B` spread without intra-trade weight drift).

5. **Execution timing (GGR one-day wait), stop retirement & exact daily loop:**
   - Signals observed at day `t`'s close execute unconditionally at day `t+1`'s close, except for two same-day events: **delistings** (close on the CRSP `DlyDelFlg = 'Y'` date `D`) and **period-end closes** (close on `trade_end`).
   - If a pair hits its `|z| ≥ 4` stop-loss, once that stop exit fills it is **retired for the rest of the 6-month trading period** (preventing immediate re-entry into a broken spread still sitting beyond `|z| ≥ 2`).
   - Initialize each selected pair before `trade_start` with `pos = 0`, `pending_order = None`, `retired = False`, `pending_retire = False`. For each trading day `t ∈ [trade_start .. trade_end]`, execute in exact order:
     1. **Book daily gross return:** `r_slot = pos * (w_A * ret_{A,t} - w_B * ret_{B,t})` if `pos != 0`, else `0.0`.
     2. **Delisting override:** if either leg has `delisted_flag == True` on day `t`: if `pos != 0`, subtract exit cost `0.0005` (`5 bps` × `(w_A + w_B)`) from `r_slot` and set `pos = 0`; set `pending_order = None`, `retired = True`, and finish day `t`.
     3. **Fill queued `t-1` order at `close_t`:** if `pending_order is not None`: subtract `0.0005` from `r_slot`, set `pos = pending_order`, `pending_order = None`; if `pending_retire` is True, set `retired = True` and `pending_retire = False`.
     4. **Period-end force-close (`t == trade_end`):** if `t == trade_end`: if `pos != 0`, subtract exit cost `0.0005` from `r_slot` and set `pos = 0`; finish the cohort.
     5. **Observe `z_t` at `close_t` to queue order for `close_{t+1}` (when `t < trade_end` and `not retired`):**
        - If `pos == +1`: queue `pending_order = 0` on `z_t >= 0` (profit exit), else queue `pending_order = 0, pending_retire = True` on `z_t <= -4` (stop-loss).
        - Else if `pos == -1`: queue `pending_order = 0` on `z_t <= 0` (profit exit), else queue `pending_order = 0, pending_retire = True` on `z_t >= +4` (stop-loss).
        - Else (`pos == 0`), provided `t < trade_end - 1 trading day` (so at least one holding day remains before `trade_end`): queue `pending_order = +1` if `-4 < z_t <= -2`, or `pending_order = -1` if `+2 <= z_t < +4`.

6. **Transaction costs & short-borrow costs:**
   - **Flat `5 bps` (`0.0005`) per leg per one-way trade**, always on, applied to the leg's dollar notional traded (`0.0005 * w_A + 0.0005 * w_B = 0.0005` of slot gross capital at entry and `0.0005` at exit = `10 bps` round-trip per slot).
   - **Short-borrow fees: `0 bps`** (ignored and recorded as a documented shortcut; top-100 S&P 500 mega-caps trade as general collateral).

7. **Portfolio capital slots & idle capital (self-financing excess returns):**
   - **Fixed committed-capital slots (`1 / 20 = 5%` of portfolio capital per slot):** daily portfolio excess return is `R_{p,t} = (1 / 20) * sum_{i=1}^{M} r_{slot,i,t}`.
   - Unselected slots (`20 - M` when `M < 20`) and flat slots (`pos == 0`) earn **`0%` excess return** (economically equivalent to holding cash collateral at the risk-free rate `r_f` and measuring portfolio performance in excess of `r_f`, eliminating the old project's flat-3%-cash Sharpe distortion). Any net-dollar imbalance `(w_A - w_B)` when `γ ≠ 1` is treated as self-financed at zero spread over `r_f` (documented shortcut).
