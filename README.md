# Shannon Entropy & Market Analysis

Earlier results (`r = -0.193` live, `r = -0.601` simulation) came from a pooled multi-symbol file polled on a fixed rotation with an undocumented volatility definition. They are withdrawn until re-run. See `data/legacy/README.md`.

Exploratory pipeline for measuring base-2 Shannon entropy ($H(X)$) of discrete price-move states (`0 = HOLD`, `1 = BUY`, `2 = SELL`) across live market tickers and comparing it against realized return volatility. Exploratory measurement only—not a trading signal or predictor.

Earlier results from pooled multi-symbol files on a fixed rotation with Finnhub/legacy definitions are superseded by per-symbol live collection under `data/raw/`.

## Repository Layout

- `include/entropy.hpp` — Header-only Shannon entropy functions (`shannon_entropy` and `shannon_entropy_from_probabilities`).
- `src/accumulator.cpp` — Parses Binance `/api/v3/ticker/price` JSON responses, detects price direction (`1` up, `2` down, `0` flat) against the prior saved price, and appends rows to `data/raw/<symbol>_live_data.csv`.
- `src/market_mapping.cpp` — Maps price changes into discrete market action states and exercises entropy calculations.
- `collect_multi.sh` — Bash 3.2-compatible collector that shuffles symbols per loop, logs raw HTTP responses to `data/raw/raw_log.csv`, backs off individual symbols on HTTP `429`/`418`, and invokes `./accumulator`.
- `visualize_entropy.py` — Computes rolling window action entropy, realized return volatility, and an action-order permutation control, writing `data/processed/*_windows.csv`, `data/processed/*_analysis.png`, and `data/processed/results_summary.csv`.
- `tests/` — C++ unit tests (`tests/test_entropy.cpp`) against `include/entropy.hpp` and Python pipeline tests (`tests/test_entropy_pipeline.py`).
- `data/raw/` — Raw CSV files (`*_live_data.csv` and `raw_log.csv`), ignored by Git except `.gitkeep`.
- `data/processed/` — Generated window CSVs, charts, and `results_summary.csv`, ignored by Git except `.gitkeep`.

## Definitions

- **Action state:** Compared to the previous recorded price for the same symbol:
  - `1` — price increased (`price > prev`)
  - `2` — price decreased (`price < prev`)
  - `0` — price unchanged (`price == prev`)
- **Shannon entropy:** $H = -\sum_i p_i \log_2 p_i$ in bits over the three action states, reaching a maximum of $\log_2(3) \approx 1.585$ bits when all three states occur equally often.
- **Realized volatility & permutation control:** `visualize_entropy.py` computes log-return rolling window metrics and compares the observed entropy–volatility correlation against permutations of post-initial action transitions. Because entropy and volatility share return inputs, part of any correlation can be mechanical.

## Setup & Usage

### 1. Build C++ components

```bash
g++ -std=c++17 -Wall -Wextra -Wpedantic -I/opt/homebrew/include src/accumulator.cpp -o accumulator
```

### 2. Python virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
```

### 3. Collect live Binance data

```bash
./collect_multi.sh
# Optional overrides:
# MAX_LOOPS=50 SYMBOLS="BTCUSDT ETHUSDT SOLUSDT" BACKOFF=60 ./collect_multi.sh
```

### 4. Run entropy & volatility analysis

```bash
source .venv/bin/activate
python3 visualize_entropy.py
# Optional flags:
# python3 visualize_entropy.py --symbols BTCUSDT ETHUSDT SOLUSDT --window 15 --perms 200
```

### 5. Run tests

```bash
g++ -std=c++17 -Wall -Wextra -Wpedantic -Iinclude tests/test_entropy.cpp -o tests/test_entropy
./tests/test_entropy

source .venv/bin/activate
python3 tests/test_entropy_pipeline.py
```
## Results

- **Collection run:** 2026-12-15, 50 loops (`window=15`, `n_windows=35` per symbol, 50 data rows per CSV)
- **Symbols:** `BTCUSDT` (`mean_H=0.9654` bits, `vol=0.000641`, `r=0.0650`, `p=0.820`), `ETHUSDT` (`mean_H=0.9752` bits, `vol=0.000592`, `r=-0.3420`, `p=0.305`), `SOLUSDT` (`mean_H=1.3363` bits, `vol=0.000787`, `r=-0.2916`, `p=0.450`)
- **Summary table:** `data/processed/results_summary.csv`
- **Charts:** Generated `*_analysis.png` files are saved in full resolution without additional display-cropping rules.
- **Notes:** `SOLUSDT` showed the highest action entropy and mean realized volatility; none of the observed correlations reached statistical significance (`p > 0.30`) over this 50-sample window.

## Reference

- Shannon, C. E. (1948). *A Mathematical Theory of Communication.* Bell System Technical Journal.