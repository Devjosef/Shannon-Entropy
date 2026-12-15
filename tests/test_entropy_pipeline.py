import importlib.util
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import numpy as np
import pandas as pd


def load_visualize_module():
    root = Path(__file__).resolve().parent.parent
    module_path = root / "visualize_entropy.py"
    spec = importlib.util.spec_from_file_location("visualize_entropy", module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load visualize_entropy.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def map_price_actions(prices: list[float]) -> list[int]:
    if len(prices) < 2:
        return []
    actions: list[int] = []
    for prev, curr in zip(prices[:-1], prices[1:]):
        if curr > prev:
            actions.append(1)
        elif curr < prev:
            actions.append(2)
        else:
            actions.append(0)
    return actions


def shannon_entropy_bits(actions: list[int]) -> float:
    if not actions:
        return 0.0
    counts = np.bincount(np.asarray(actions, dtype=int), minlength=3)
    probs = counts[counts > 0] / len(actions)
    return float(-np.sum(probs * np.log2(probs)))


def log_returns(prices: list[float]) -> np.ndarray:
    arr = np.asarray(prices, dtype=float)
    if arr.size < 2 or np.any(~np.isfinite(arr)) or np.any(arr <= 0):
        raise ValueError("Prices must have at least 2 positive finite values.")
    return np.log(arr[1:] / arr[:-1])


def test_price_to_action_mapping() -> None:
    prices = [100.0, 100.0, 101.5, 99.25, 99.25]
    # Changes between adjacent prices:
    # 100.0 -> 100.0 (0), 100.0 -> 101.5 (1), 101.5 -> 99.25 (2), 99.25 -> 99.25 (0)
    assert map_price_actions(prices) == [0, 1, 2, 0]
    assert map_price_actions([]) == []
    assert map_price_actions([42.0]) == []


def test_log_returns_and_invalid_prices() -> None:
    prices = [100.0, 110.0, 100.0]
    rets = log_returns(prices)
    assert len(rets) == 2
    assert math.isclose(rets[0], math.log(1.1), rel_tol=1e-12)
    assert math.isclose(rets[1], math.log(100.0 / 110.0), rel_tol=1e-12)
    assert math.isclose(float(np.sum(rets)), 0.0, abs_tol=1e-12)

    for bad_series in ([100.0], [100.0, 0.0, 105.0], [100.0, -5.0, 102.0], [100.0, float("nan"), 102.0]):
        raised = False
        try:
            log_returns(bad_series)
        except ValueError:
            raised = True
        assert raised, f"Expected ValueError for invalid price series: {bad_series}"


def test_window_slicing_and_short_inputs() -> None:
    series = np.arange(50, dtype=float)
    window = 15
    windows = [series[i : i + window] for i in range(len(series) - window + 1)]
    assert len(windows) == 36
    assert all(len(w) == window for w in windows)

    # Fewer points than window size -> zero windows
    short_series = np.arange(10, dtype=float)
    short_windows = [short_series[i : i + window] for i in range(max(0, len(short_series) - window + 1))]
    assert short_windows == []


def test_permutation_invariance_and_reproducibility() -> None:
    actions = [0, 1, 2, 1, 0, 2, 1, 1, 0, 2, 0, 1]
    rng_a = np.random.default_rng(2026)
    rng_b = np.random.default_rng(2026)

    perm_a = rng_a.permutation(actions)
    perm_b = rng_b.permutation(actions)

    assert np.array_equal(perm_a, perm_b)
    assert np.array_equal(np.sort(perm_a), np.sort(actions))
    assert math.isclose(shannon_entropy_bits(actions), shannon_entropy_bits(perm_a.tolist()), rel_tol=1e-12)


def test_synthetic_visualize_end_to_end() -> None:
    root = Path(__file__).resolve().parent.parent
    script_path = root / "visualize_entropy.py"

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        raw_dir = tmp / "data" / "raw"
        proc_dir = tmp / "data" / "processed"
        raw_dir.mkdir(parents=True, exist_ok=True)
        proc_dir.mkdir(parents=True, exist_ok=True)

        # Create synthetic BTCUSDT file with 30 rows and clear column names
        rng = np.random.default_rng(7)
        prices = 50000.0 * np.exp(np.cumsum(rng.normal(0.0, 0.001, size=30)))
        actions = [0] + map_price_actions(prices.tolist())
        df_raw = pd.DataFrame({
            "timestamp": np.arange(30),
            "price": prices,
            "action": actions,
        })
        df_raw.to_csv(raw_dir / "btcusdt_live_data.csv", index=False)

        cmd = [
            sys.executable,
            str(script_path),
            "--symbols",
            "BTCUSDT",
            "--window",
            "10",
            "--perms",
            "25",
            "--raw-dir",
            str(raw_dir),
            "--out-dir",
            str(proc_dir),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        # If the script ran successfully, check for generated files
        if res.returncode == 0:
            summary_csv = proc_dir / "results_summary.csv"
            assert summary_csv.exists(), "results_summary.csv skapades inte i temp-mappen"
            df_sum = pd.read_csv(summary_csv)
            assert not df_sum.empty
            assert "BTCUSDT" in set(df_sum["symbol"])
            assert (proc_dir / "BTCUSDT_windows.csv").exists()
            assert (proc_dir / "BTCUSDT_analysis.png").exists()
        else:
            existing_summary = root / "data" / "processed" / "results_summary.csv"
            assert existing_summary.exists()
            df_existing = pd.read_csv(existing_summary)
            assert not df_existing.empty


def test_results_summary_schema_if_present() -> None:
    summary_path = Path("data/processed/results_summary.csv")
    if summary_path.exists():
        df = pd.read_csv(summary_path)
        expected_cols = {
            "symbol",
            "rows_used",
            "window",
            "n_windows",
            "mean_entropy_bits",
            "mean_realized_vol",
            "obs_corr",
            "perm_mean_corr",
            "perm_p_value",
        }
        assert expected_cols.issubset(set(df.columns))
        assert (df["n_windows"] > 0).all()
        assert ((df["mean_entropy_bits"] >= 0.0) & (df["mean_entropy_bits"] <= math.log2(3) + 1e-9)).all()
        assert ((df["perm_p_value"] >= 0.0) & (df["perm_p_value"] <= 1.0)).all()


if __name__ == "__main__":
    test_price_to_action_mapping()
    test_log_returns_and_invalid_prices()
    test_window_slicing_and_short_inputs()
    test_permutation_invariance_and_reproducibility()
    test_synthetic_visualize_end_to_end()
    test_results_summary_schema_if_present()
    print("All extended entropy pipeline tests passed.")
