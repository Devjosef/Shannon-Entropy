import argparse
import os

import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def load_symbol(sym, data_dir="tests"):
    path = os.path.join(data_dir, f"{sym.lower()}_live_data.csv")
    if not os.path.exists(path):
        print(f"[{sym}] not found: {path}")
        return None
    df = pd.read_csv(path, on_bad_lines="skip")
    for col in ["QuoteTime", "Price", "Action"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["Price"]).reset_index(drop=True)
    df = df[df["Price"] > 0].reset_index(drop=True)
    df["LogRet"] = np.log(df["Price"]).diff()
    df["Stale"] = df["QuoteTime"].diff() == 0
    return df



def shannon_entropy(actions):
    _, counts = np.unique(actions, return_counts=True)
    p = counts / counts.sum()
    return float(-(p * np.log2(p)).sum())


def make_windows(actions, rets, window, step):
    rows = []
    for s in range(0, len(actions) - window + 1, step):
        a, r = actions[s:s + window], rets[s:s + window]
        rows.append((s, shannon_entropy(a), float(np.std(r, ddof=1))))
    return pd.DataFrame(rows, columns=["Start", "Entropy", "Volatility"])


def pearson(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) < 3 or np.std(x) == 0 or np.std(y) == 0:
        return np.nan
    return float(np.corrcoef(x, y)[0, 1])


def block_bootstrap_ci(x, y, n_boot=1000, block=5, seed=0):
    rng = np.random.default_rng(seed)
    n = len(x)
    if n < 6:
        return (np.nan, np.nan)
    block = min(block, n)
    n_blocks = int(np.ceil(n / block))
    rs = []
    for _ in range(n_boot):
        starts = rng.integers(0, n - block + 1, n_blocks)
        idx = np.concatenate([np.arange(s, s + block) for s in starts])[:n]
        r = pearson(x[idx], y[idx])
        if not np.isnan(r):
            rs.append(r)
    if not rs:
        return (np.nan, np.nan)
    return tuple(np.percentile(rs, [2.5, 97.5]))


def permutation_control(actions, rets, window, step, n_perm=1000, seed=0):
    rng = np.random.default_rng(seed)
    null_r = []
    last = None
    for _ in range(n_perm):
        p = rng.permutation(len(actions))
        w = make_windows(actions[p], rets[p], window, step)
        null_r.append(pearson(w["Entropy"], w["Volatility"]))
        last = w
    return np.array(null_r), last


def regime_split(w, quantile=0.5):
    thr = w["Volatility"].quantile(quantile)
    out = {}
    for name, sub in (("low_vol", w[w["Volatility"] <= thr]),
                      ("high_vol", w[w["Volatility"] > thr])):
        out[name] = (len(sub), pearson(sub["Entropy"], sub["Volatility"]))
    return thr, out



def analyze(sym, window, step, n_boot, n_perm, out_dir):
    df = load_symbol(sym)
    if df is None:
        return None
    d = df.dropna(subset=["Action", "LogRet"])
    actions = d["Action"].astype(int).to_numpy()
    rets = d["LogRet"].to_numpy()

    w = make_windows(actions, rets, window, step)
    if len(w) < 6:
        print(f"[{sym}] only {len(w)} windows (need >= 6) - collect more data")
        return None

    os.makedirs(out_dir, exist_ok=True)
    w.to_csv(os.path.join(out_dir, f"{sym.lower()}_windows.csv"), index=False)

    r = pearson(w["Entropy"], w["Volatility"])
    lo, hi = block_bootstrap_ci(w["Entropy"].to_numpy(), w["Volatility"].to_numpy(), n_boot)
    null_r, shuf = permutation_control(actions, rets, window, step, n_perm)
    null_r = null_r[~np.isnan(null_r)]
    null_lo, null_hi = np.percentile(null_r, [2.5, 97.5])
    p_perm = float((np.abs(null_r) >= abs(r)).mean())
    thr, regimes = regime_split(w)

    print(f"\n=== {sym} ===  snapshots={len(df)}  windows={len(w)}  "
          f"stale={df['Stale'].mean():.1%}")
    print(f"r = {r:.3f}   95% block-bootstrap CI [{lo:.3f}, {hi:.3f}]")
    print(f"permutation null: mean={null_r.mean():.3f}  95% band [{null_lo:.3f}, {null_hi:.3f}]  p={p_perm:.3f}")
    for name, (n, rr) in regimes.items():
        print(f"  {name:8s} n={n:3d}  r={rr:.3f}   (vol threshold {thr:.5f})")

    fig, ax = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle(f"{sym}: entropy vs volatility (window={window}, step={step})")
    ax[0, 0].scatter(w["Entropy"], w["Volatility"], alpha=0.7)
    ax[0, 0].set_title(f"r={r:.3f}  CI[{lo:.2f},{hi:.2f}]")
    ax[0, 0].set_xlabel("Entropy (bits)"); ax[0, 0].set_ylabel("Volatility")
    ax[0, 1].hist(null_r, bins=40, alpha=0.7)
    ax[0, 1].axvline(r, color="red", label="observed")
    ax[0, 1].set_title("Permutation null for r"); ax[0, 1].legend()
    ax[1, 0].plot(w["Entropy"], label="observed")
    ax[1, 0].plot(shuf["Entropy"].to_numpy(), alpha=0.5, label="shuffled")
    ax[1, 0].set_title("Entropy over windows"); ax[1, 0].legend()
    ax[1, 1].plot(w["Volatility"])
    ax[1, 1].set_title("Volatility over windows")
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, f"{sym.lower()}_analysis.png"), dpi=150)
    plt.close(fig)

    return dict(symbol=sym, snapshots=len(df), windows=len(w), stale_frac=df["Stale"].mean(),
                r=r, ci_lo=lo, ci_hi=hi, null_lo=null_lo, null_hi=null_hi, p_perm=p_perm,
                n_low=regimes["low_vol"][0], r_low=regimes["low_vol"][1],
                n_high=regimes["high_vol"][0], r_high=regimes["high_vol"][1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("symbols", nargs="*", default=["SPY", "QQQ", "AAPL", "TSLA"])
    ap.add_argument("--window", type=int, default=20)
    ap.add_argument("--step", type=int, default=None, help="default = window (non-overlapping)")
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--perm", type=int, default=1000)
    ap.add_argument("--out", default="data/processed")
    a = ap.parse_args()
    step = a.step or a.window

    results = [r for r in (analyze(s, a.window, step, a.boot, a.perm, a.out) for s in a.symbols) if r]
    if results:
        os.makedirs(a.out, exist_ok=True)
        pd.DataFrame(results).to_csv(os.path.join(a.out, "results_summary.csv"), index=False)
        print(f"\nSummary written to {os.path.join(a.out, 'results_summary.csv')}")
    else:
        print("No symbol had enough data.")


if __name__ == "__main__":
    main()