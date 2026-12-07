# Test WRDS access

Type: task
Status: resolved
Assignee: Kevin (claimed 2026-12-07)
Blocked by: none

## Question

Can we connect to WRDS from Python with the credentials in `.env` (`WRDS_TOKEN`), and does our NYU subscription include the four tables the spec depends on?

Check each, recording table name, row count / date coverage, and any permission errors:

1. **Historical index constituents** (Compustat `comp.idxcst_his` + `comp.idx_index`): is the **S&P 100** there (find its `gvkeyx`)? Coverage back to 2005?
   - Fallback if not: CRSP S&P 500 membership (`crsp.dsp500list_v2` or similar). We'd then take the top 100 by market cap each year (Prof. Conklin endorsed this shortcut).
2. **CRSP CIZ daily stock file** (`crsp.dsf_v2` / `crsp.stkdlysecuritydata`): `PERMNO, PERMCO, DlyCalDt, DlyPrc, DlyRet, DlyCap, DlyDelFlg, DlyRetMissFlg`, plus ticker.
3. **Compustat historical GICS** (`comp.co_hgic`): gvkey, gsector, ggroup, gind, gsubind, indfrom/indthru.
4. **CCM link table** (`crsp.ccmxpf_linktable` or the v2 equivalent): gvkey ↔ lpermno with link dates, linktype, linkprim.

Also verify against real data (left open by ticket 04, see `../research/crsp-ciz-delisting.md`):
- The `DlyRetMissFlg` codes, and which delisting-type field/values mean merger or exchange (they decide the 0% vs −30% fill).
- Lehman (2008) and one cash buyout show a `DlyDelFlg='Y'` row with a sane `DlyRet`.

Record how auth works: is `WRDS_TOKEN` a password for the `wrds` package / pgpass, or a token for some other API? Does Duo 2FA get in the way? If the agent can't authenticate alone, hand the human a precise checklist (HITL).

## Answer

- **Auth works, AFK.** `WRDS_TOKEN` is a WRDS **REST API** token (header `Authorization: Token …` on `https://wrds-api.wharton.upenn.edu/data/<table>/`). It is not a Postgres/`wrds`-package password, and there is no Duo prompt. Every table we need returns data.
- **Compustat `idxcst_his` is not point-in-time** for us. The S&P 100 (`gvkeyx 000664`) and the S&P 500 list only today's members, with no `thru` dates (38 S&P 100 members "on" 2005-01-03). → Use the fallback: **CRSP `dsp500list_v2`** (clean, ~500 members on every date 2005–2025), then the top 100 by `DlyCap`.
- `dsf_v2`, `co_hgic` (from 1999) and `ccmxpf_linktable` are all good, through 2025-12-31. 993 of 996 S&P 500 PERMNOs link to a GICS history.
- **API traps:** filters are exact-match on whitelisted fields only, and unknown params are silently ignored. `count`/`next` are wrong for `dsf_v2`, which silently truncates. Pull one request per PERMNO with `limit=50000` and assert rows < limit. ≈ 30–60 min for the 996 PERMNOs.
- **Delistings verified:** Lehman's `Y` row = −60% (2008-09-18). The Anheuser-Busch cash buyout `Y` row = +2.07% ($70 cash). Merger vs. other = `stkdelists.delactiontype` (`MER`/`GEX`/`GDR`/`GLI`). Only 2 NULL delisting returns in the universe (SVB, Signature Bank, 2023). Their `Y`-row price implies ≈ −99%, not −30%; this is raised in "Universe and data recipe".
- Details: [../research/wrds-access.md](../research/wrds-access.md)
