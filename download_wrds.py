"""Download the raw WRDS tables used by the study into data/raw/ (one-time, ~15-30 min).

    python download_wrds.py

Uses the WRDS REST API (documented in .scratch/pairs-backtest-spec/research/wrds-access.md):
  * auth header `Authorization: Token <WRDS_TOKEN>`; the token is loaded with python-dotenv
    from the git-ignored `.env` file in this folder, and is never printed or saved;
  * filters are exact-match only and unknown filters are SILENTLY IGNORED, so every response
    is checked (e.g. all returned PERMNOs must equal the one we asked for);
  * on crsp.dsf_v2 the `count`/`next` metadata is wrong, so we request one PERMNO at a time with
    limit=50000 and require fewer rows than the limit (proof that nothing was cut off);
  * small tables are pulled whole by following `next`, and the row count is checked;
  * each PERMNO is cached on its own, so an interrupted run resumes where it stopped;
  * 401/403 (no access) stops the script immediately; 429/5xx are retried with a pause.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
CACHE = RAW / "_dsf_cache"
BASE = "https://wrds-api.wharton.upenn.edu/data/"
START, END = "2004-01-01", "2025-12-31"
SPY_PERMNO = 84398
LIMIT = 50000
WORKERS = 4                      # modest concurrency


class AccessDenied(Exception):
    pass


def read_token():
    """Token from a git-ignored .env file in this folder (or the environment). Never printed."""
    load_dotenv(ROOT / ".env")
    token = os.environ.get("WRDS_TOKEN")
    if not token:
        sys.exit("WRDS_TOKEN not found. Put WRDS_TOKEN=... in a .env file in this folder (git-ignored).")
    return token


def get_json(url, token, tries=6):
    req = urllib.request.Request(url, headers={"Authorization": f"Token {token}", "Accept": "application/json"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise AccessDenied(f"HTTP {e.code} for {url.split('?')[0]}: no access, stopping.")
            if e.code not in (429, 500, 502, 503, 504) or attempt == tries - 1:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == tries - 1:
                raise
        time.sleep(5 * 2 ** attempt)          # back off on rate limits and server errors


def save(df, path):
    try:
        df.to_parquet(path, index=False)
    except Exception:                          # mixed-type JSON column: store as strings
        obj = df.select_dtypes("object").columns
        df[obj] = df[obj].astype("string")
        df.to_parquet(path, index=False)


def pull_whole(table, token):
    """Small tables: follow `next` (their count is correct) and check the total."""
    url, rows, count = f"{BASE}{table}/?format=json&limit=10000", [], None
    while url:
        page = get_json(url, token)
        count = page.get("count", count)
        rows += page["results"]
        url = page.get("next")
    if count is not None and len(rows) != count:
        raise RuntimeError(f"{table}: got {len(rows)} rows but count says {count}")
    return pd.DataFrame(rows)


def pull_permno(permno, token):
    """dsf_v2 for one PERMNO, trimmed to 2004-2025 locally."""
    path = CACHE / f"{permno}.parquet"
    if path.exists():
        return permno, len(pd.read_parquet(path)), "cached"
    page = get_json(f"{BASE}crsp.dsf_v2/?format=json&permno={permno}&limit={LIMIT}", token)
    rows = page["results"]
    if len(rows) >= LIMIT:
        raise RuntimeError(f"permno {permno}: {len(rows)} rows = limit, response may be truncated")
    df = pd.DataFrame(rows)
    if len(df) and set(pd.to_numeric(df["permno"]).astype(int)) != {permno}:
        raise RuntimeError(f"permno {permno}: filter ignored, response contains other PERMNOs")
    if len(df):
        df = df[(df["dlycaldt"] >= START) & (df["dlycaldt"] <= END)]
    save(df, path)
    return permno, len(df), f"{len(rows)} raw rows"


def main():
    token = read_token()
    RAW.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(exist_ok=True)

    # 1. Small reference tables, pulled whole
    for table, name in [("crsp.dsp500list_v2", "dsp500list_v2.parquet"), ("crsp.stkdelists", "stkdelists.parquet"),
                        ("comp.co_hgic", "co_hgic.parquet"), ("crsp.ccmxpf_linktable", "ccmxpf_linktable.parquet"),
                        ("ff.factors_daily", "ff_factors_daily_2004_2025.parquet")]:
        if (RAW / name).exists():
            print(f"{name}: already downloaded")
            continue
        t0 = time.time()
        df = pull_whole(table, token)
        if table == "ff.factors_daily":
            df = df[df["date"] >= START]
        save(df, RAW / name)
        print(f"{name}: {len(df):,} rows ({time.time() - t0:.0f}s)")

    # 2. Every PERMNO in the S&P 500 at any time in 2004-2025
    sp = pd.read_parquet(RAW / "dsp500list_v2.parquet")
    end = sp["mbrenddt"].fillna("9999-12-31").astype(str)
    touch = sp[(sp["mbrstartdt"].astype(str) <= END) & (end >= START)]
    permnos = sorted(pd.to_numeric(touch["permno"]).astype(int).unique().tolist())
    print(f"membership intervals: {len(sp):,}; PERMNOs touching {START[:4]}-{END[:4]}: {len(permnos)}")

    # 3. Daily stock file, one PERMNO per request (plus SPY for the benchmark)
    todo = permnos + [SPY_PERMNO]
    done, t0 = 0, time.time()
    with ThreadPoolExecutor(WORKERS) as pool:
        futures = [pool.submit(pull_permno, p, token) for p in todo]
        for f in as_completed(futures):
            try:
                f.result()
            except AccessDenied as e:
                pool.shutdown(cancel_futures=True)
                sys.exit(str(e))
            done += 1
            if done % 50 == 0 or done == len(todo):
                print(f"  dsf_v2: {done}/{len(todo)} PERMNOs ({time.time() - t0:.0f}s)")

    frames = [pd.read_parquet(CACHE / f"{p}.parquet") for p in permnos]
    dsf = pd.concat([f for f in frames if len(f)], ignore_index=True)
    dups = dsf.duplicated(["permno", "dlycaldt"]).sum()
    save(dsf, RAW / "dsf_v2_sp500_2004_2025.parquet")
    spy = pd.read_parquet(CACHE / f"{SPY_PERMNO}.parquet")[["permno", "dlycaldt", "dlyret"]]
    save(spy, RAW / "spy_2004_2025.parquet")

    print("\nSummary (audit reference values in brackets)")
    print(f"  membership intervals {len(sp):,} [2,084]; PERMNOs {len(permnos)} [996]")
    print(f"  dsf_v2 rows {len(dsf):,} [3,973,530]; PERMNOs with data {dsf['permno'].nunique()}; "
          f"duplicates {dups} [0]; dates {dsf['dlycaldt'].min()} .. {dsf['dlycaldt'].max()}")
    print(f"  SPY rows {len(spy):,} [5,535]")


if __name__ == "__main__":
    main()
