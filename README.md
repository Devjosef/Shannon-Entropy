# Shannon Entropy & Market Analysis

Earlier results (`r = -0.193` live, `r = -0.601` simulation) came from a pooled multi-symbol file polled on a fixed rotation with an undocumented volatility definition. They are withdrawn until re-run. See `data/legacy/README.md`.

## What This Tests

Whether Shannon entropy of price-move actions tracks realized volatility. This is exploratory measurement only, not a predictive model.

## Definitions

- **Action** (`accumulator.cpp`): Per symbol vs. the prior snapshot—up = `1` (buy), down = `2` (sell), flat = `0` (hold).
- **Entropy** (`visualize_entropy.py`): $H = -\sum_i p_i \log_2(p_i)$ over window action counts, reaching $\log_2(3) \approx 1.585\text{ bits}$ when counts are uniform.
- **Volatility** (`visualize_entropy.py`): Sample standard deviation of consecutive log returns over non-overlapping windows by default.

Because entropy and volatility derive from the same return series, some correlation is expected mechanically; a permutation control estimates how much arises by chance.

## Synthetic Check (`entropy.cpp`)

| Window | Actions | Entropy (bits) | Note |
| --- | --- | ---: | --- |
| 1 | `[0,0,1,2,2,0,1]` | 1.557 | 3 hold, 2 buy, 2 sell |
| 2 | `[0,0,0,0,0,0,0]` | 0.000 | All hold |
| 3 | `[0,1,2,0,1,2,0]` | 1.557 | 3 hold, 2 buy, 2 sell (not max) |
| 4 | `[0,1,2,0,1,2]` | 1.585 | Uniform = $\log_2(3)$ |

*(Earlier notes listed `1.251` and `1.585` for windows 1 and 3.)*

## Run

```bash
g++ -std=c++17 -Wall -Wextra -o entropy entropy.cpp && ./entropy
g++ -std=c++17 -o accumulator accumulator.cpp      # needs nlohmann/json
echo 'FINNHUB_API_KEY=...' > .env
MAX_LOOPS=500 ./collect_multi.sh                   # per-symbol CSVs in tests/
python visualize_entropy.py SPY QQQ AAPL TSLA --window 20
```

`entropy.hpp` is the single source for `shannon_entropy` and `shannon_entropy_from_probabilities`.

Per-symbol CSVs record both local poll time and Finnhub QuoteTime so stale quotes show up.

Symbols run in randomized order with 15–24 s jitter; HTTP 429 backs off only the affected symbol, and raw responses go to `tests/raw_log.csv`.

Output reports per asset: `r`, 95% block-bootstrap CI, permutation-null band and p-value, and `r` in low/high volatility regimes.

Target: 1–2 weeks during US hours (15:30–22:00 CET), covering at least one high-volatility event (e.g., TSLA earnings or a macro print).

## Results
Session date: [fill at specific date]

Per-asset `r` (CI): [fill]

Permutation result: [fill]

Regime-conditional `r`: [fill]

## Reference
Shannon, C. E. (1948). *A Mathematical Theory of Communication.*
