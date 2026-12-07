# Test WRDS access

Type: task
Status: open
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
