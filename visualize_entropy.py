import argparse
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


def shannon_entropy_bits(actions: np.ndarray) -> float:
    """Base-2 Shannon entropy in bits over discrete states (0=HOLD, 1=BUY, 2=SELL)."""
    if actions.size == 0:
        return 0.0
    _, counts = np.unique(actions, return_counts=True)
    probs = counts / counts.sum()
    probs = probs[probs > 0]
    return float(-np.sum(probs * np.log2(probs)))


def compute_window_metrics(
    prices: np.ndarray,
    actions: np.ndarray,
    window: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (entropies, realized_vols, return_magnitudes) for rolling windows."""
    n = len(prices)
    if n < 2 or window < 2:
        return np.array([]), np.array([]), np.array([])

    rets = np.diff(np.log(prices))
    act_aligned = actions[1 : 1 + len(rets)]
    if len(rets) < window or len(act_aligned) < window:
        return np.array([]), np.array([]), np.array([])

    entropies = []
    vols = []
    mags = []
    for end in range(window, len(rets) + 1):
        start = end - window
        w_act = act_aligned[start:end]
        w_ret = rets[start:end]
        entropies.append(shannon_entropy_bits(w_act))
        vols.append(float(np.std(w_ret, ddof=1)) if window > 1 else 0.0)
        mags.append(float(np.mean(np.abs(w_ret))))

    return np.array(entropies), np.array(vols), np.array(mags)


def permutation_control(
    prices: np.ndarray,
    actions: np.ndarray,
    window: int,
    n_perm: int = 200,
    seed: int = 42,
) -> dict:
    """Compare observed entropy-volatility correlation against action-order permutations."""
    obs_h, obs_vol, _ = compute_window_metrics(prices, actions, window)
    if len(obs_h) < 3 or np.std(obs_h) == 0.0 or np.std(obs_vol) == 0.0:
        return {
            "n_windows": int(len(obs_h)),
            "obs_corr": np.nan,
            "perm_mean_corr": np.nan,
            "perm_p_value": np.nan,
        }

    obs_corr = float(np.corrcoef(obs_h, obs_vol)[0, 1])
    rng = np.random.default_rng(seed)
    perm_corrs = []

    for _ in range(n_perm):
        perm_actions = actions.copy()
        if len(perm_actions) > 1:
            perm_actions[1:] = rng.permutation(perm_actions[1:])
        p_h, p_vol, _ = compute_window_metrics(prices, perm_actions, window)
        if len(p_h) >= 3 and np.std(p_h) > 0.0 and np.std(p_vol) > 0.0:
            c = float(np.corrcoef(p_h, p_vol)[0, 1])
            if np.isfinite(c):
                perm_corrs.append(c)

    if not perm_corrs:
        return {
            "n_windows": int(len(obs_h)),
            "obs_corr": obs_corr,
            "perm_mean_corr": np.nan,
            "perm_p_value": np.nan,
        }

    perm_arr = np.array(perm_corrs)
    p_val = float(np.mean(np.abs(perm_arr) >= abs(obs_corr)))
    return {
        "n_windows": int(len(obs_h)),
        "obs_corr": obs_corr,
        "perm_mean_corr": float(np.mean(perm_arr)),
        "perm_p_value": p_val,
    }


def load_symbol_df(data_dir: Path, symbol: str, include_stale: bool) -> pd.DataFrame:
    sym_lower = symbol.lower()
    csv_path = data_dir / f"{sym_lower}_live_data.csv"
    if not csv_path.exists():
        raise FileNotFoundError(f"Missing raw data file: {csv_path}")

    df = pd.read_csv(csv_path)
    if df.empty or "Price" not in df.columns:
        raise ValueError(f"Invalid or empty data in {csv_path}")

    df["Price"] = pd.to_numeric(df["Price"], errors="coerce")
    df = df.dropna(subset=["Price"])
    df = df[df["Price"] > 0].copy()

    if "NewQuote" in df.columns and not include_stale:
        df["NewQuote"] = pd.to_numeric(df["NewQuote"], errors="coerce").fillna(1)
        df = df[df["NewQuote"] != 0].copy()

    df = df.reset_index(drop=True)
    if len(df) == 0:
        raise ValueError(f"No usable rows left after filtering in {csv_path}")

    diffs = np.diff(df["Price"].to_numpy(dtype=float))
    actions = np.zeros(len(df), dtype=int)
    actions[0] = 0
    for i, d in enumerate(diffs, start=1):
        if d > 0:
            actions[i] = 1
        elif d < 0:
            actions[i] = 2
        else:
            actions[i] = 0
    df["ActionClean"] = actions
    return df


def analyze_symbol(
    symbol: str,
    data_dir: Path,
    out_dir: Path,
    window: int,
    n_perm: int,
    include_stale: bool,
) -> dict:
    df = load_symbol_df(data_dir, symbol, include_stale=include_stale)
    prices = df["Price"].to_numpy(dtype=float)
    actions = df["ActionClean"].to_numpy(dtype=int)

    entropies, vols, mags = compute_window_metrics(prices, actions, window=window)
    perm_stats = permutation_control(prices, actions, window=window, n_perm=n_perm)

    sym_lower = symbol.lower()
    win_df = pd.DataFrame({
        "window_idx": np.arange(len(entropies), dtype=int),
        "entropy_bits": entropies,
        "realized_vol": vols,
        "mean_abs_return": mags,
    })
    win_path = out_dir / f"{sym_lower}_windows.csv"
    win_df.to_csv(win_path, index=False)

    fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=False)
    fig.suptitle(f"{symbol.upper()} - Action Entropy & Volatility (window={window})")

    if len(entropies) > 0:
        axes[0].plot(win_df["window_idx"], win_df["entropy_bits"], marker="o", markersize=3)
        axes[0].set_ylabel("Entropy (bits)")
        axes[0].axhline(np.log2(3), linestyle="--", linewidth=1, label="Max H (log2(3))")
        axes[0].legend(loc="best")
        axes[0].grid(True, alpha=0.3)

        axes[1].scatter(win_df["entropy_bits"], win_df["realized_vol"], alpha=0.75)
        axes[1].set_xlabel("Entropy (bits)")
        axes[1].set_ylabel("Realized Vol")
        axes[1].grid(True, alpha=0.3)
    else:
        axes[0].text(0.5, 0.5, "Not enough rows for rolling window yet", ha="center", va="center")
        axes[1].axis("off")

    plt.tight_layout()
    plot_path = out_dir / f"{sym_lower}_analysis.png"
    plt.savefig(plot_path, dpi=150)
    plt.close(fig)

    return {
        "symbol": symbol.upper(),
        "rows_used": int(len(df)),
        "window": int(window),
        "n_windows": perm_stats["n_windows"],
        "mean_entropy_bits": float(np.mean(entropies)) if len(entropies) > 0 else np.nan,
        "mean_realized_vol": float(np.mean(vols)) if len(vols) > 0 else np.nan,
        "obs_corr": perm_stats["obs_corr"],
        "perm_mean_corr": perm_stats["perm_mean_corr"],
        "perm_p_value": perm_stats["perm_p_value"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze market action entropy and volatility.")
    parser.add_argument("--data-dir", type=Path, default=Path("data/raw"), help="Directory with *_live_data.csv")
    parser.add_argument("--out-dir", type=Path, default=Path("data/processed"), help="Output directory for results")
    parser.add_argument("--symbols", nargs="+", default=["BTCUSDT", "ETHUSDT", "SOLUSDT"], help="Symbols to analyze")
    parser.add_argument("--window", type=int, default=15, help="Rolling window size in observations")
    parser.add_argument("--perms", type=int, default=200, help="Number of permutations for control test")
    parser.add_argument("--include-stale", action="store_true", help="Keep rows where NewQuote == 0 if present")
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)

    summaries = []
    for sym in args.symbols:
        try:
            row = analyze_symbol(
                symbol=sym,
                data_dir=args.data_dir,
                out_dir=args.out_dir,
                window=args.window,
                n_perm=args.perms,
                include_stale=args.include_stale,
            )
            summaries.append(row)
            print(
                f"{row['symbol']}: rows={row['rows_used']}, windows={row['n_windows']}, "
                f"mean_H={row['mean_entropy_bits']:.4f} bits, corr={row['obs_corr']:.4f}, "
                f"p={row['perm_p_value']:.4f}"
            )
        except Exception as exc:
            print(f"{sym.upper()}: skipped ({exc})")

    if summaries:
        summary_path = args.out_dir / "results_summary.csv"
        pd.DataFrame(summaries).to_csv(summary_path, index=False)
        print(f"Summary saved to {summary_path}")


if __name__ == "__main__":
    main()
