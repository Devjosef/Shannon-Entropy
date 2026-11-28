# Legacy data — superseded

`spy_live_data.csv` (move the old pooled file here: `git mv tests/spy_live_data.csv data/legacy/`)

This file mixed SPY, QQQ, AAPL, and TSLA quotes in a single dataset. As a result, the prices and the calculated “volatility” could not be interpreted reliably (see Limitation 2). It was also collected using a fixed four-symbol rotation (Limitation 3).

It is retained only as an audit trail. Do not cite or rely on any results derived from it.

This file has been superseded by the per-symbol files in `tests/<sym>_live_data.csv`.