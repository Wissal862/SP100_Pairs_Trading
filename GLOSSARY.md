# S&P 100 Pairs Backtest

A pairs-trading backtest on the largest US stocks, 2005–2025, built as a proof of concept that we understand backtesting and pairs trading.

## Language

**Company**:
One issuing firm, identified by its CRSP PERMCO. It takes one slot in the universe however many share classes it has.
_Avoid_: firm, stock, name

**Universe**:
The set of companies pairs may be formed from during one trading period: the 100 largest eligible S&P 500 companies, fixed on the last day of the formation window.
_Avoid_: S&P 100 (unless it really is the official index), index, basket

**Eligible**:
A company that can enter the universe on a ranking date: in the index, already trading when the formation window starts, and linked to a GICS sector history.
_Avoid_: valid, clean

**Security**:
One tradable share class of a company, identified by its CRSP PERMNO. Each company trades through its largest-cap security.
_Avoid_: ticker, share class, stock

**Sub-industry**:
The GICS sub-industry a company belongs to on the ranking date. Two companies can form a pair only if they share one.
_Avoid_: sector (that's the broadest GICS level), industry
