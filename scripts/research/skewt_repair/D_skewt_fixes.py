"""Exploratory skew-t signal variants; gross returns, not a main-strategy replacement.

The recent extension (2024-2026) was seen during the broader project. Selection
chronology in the incoming submission is unverified. The frozen main selection
rule in Notebook I is unchanged. Inputs default to freshly generated project
outputs, and outputs are written to a separate exploratory directory.
"""
import sys
from pathlib import Path
import argparse

import numpy as np
import pandas as pd

PROJECT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT / "src"))  # import p053 without installing
from p053.paths import RESULTS
OUT = RESULTS
W_MIN, W_MAX = -2.0, 4.0
MIN_HIST = 252 * 5
Z_WINDOW = 252 * 5          # trailing window for standardizing the signal
SHOW_OOS = False            # design diagnostics only; use the companion script for recent results

PERIODS = [("1935", "2009", "Design (exploratory)"),
           ("2010", "2023", "Historical validation (exploratory)")]
if SHOW_OOS:
    PERIODS.append(("2024", "2026", "Recent extension (exploratory)"))


# ---------------------------------------------------------------- helpers (from B2)
def expanding_ols_forecast(x_all, y_all, i0):
    """Expanding OLS of y[s+1] on 1 + x[s]; forecast for t+1 uses data through t."""
    T = len(y_all)
    x, y = x_all[:-1], y_all[1:]
    ok = ~np.isnan(x)
    cs = lambda v: np.cumsum(np.where(ok, v, 0.0))
    n, sx, sy, sxx, sxy = np.cumsum(ok), cs(x), cs(y), cs(x * x), cs(x * y)
    mu = np.full(T, np.nan)
    for j in range(max(i0, 1), T):
        k = j - 1
        if n[k] < 2:
            continue
        den = n[k] * sxx[k] - sx[k] ** 2
        b1 = (n[k] * sxy[k] - sx[k] * sy[k]) / den if abs(den) > 1e-30 else 0.0
        mu[j] = (sy[k] - b1 * sx[k]) / n[k] + b1 * x_all[j - 1]
    return mu


def scale_realtime(W, wml, target):
    """Expanding-window volatility targeting with position limits (same as B2/C)."""
    mp = W.shift(1).mul(wml, axis=0)
    k = target.expanding(min_periods=MIN_HIST).std().values[:, None] / mp.expanding(min_periods=MIN_HIST).std()
    return (W * k).clip(W_MIN, W_MAX)


def perf(r, ann=252):
    r = r.dropna()
    down = np.sqrt((np.minimum(r, 0) ** 2).mean() * ann)
    return pd.Series({"Ann. return %": r.mean() * ann * 100,
                      "Ann. vol %": r.std() * np.sqrt(ann) * 100,
                      "Sharpe": r.mean() / r.std() * np.sqrt(ann),
                      "Sortino": r.mean() * ann / down})


# ---------------------------------------------------------------- data
def load():
    b2 = pd.read_csv(OUT / "B2_strategies_daily.csv", index_col=0, parse_dates=True)
    c = pd.read_csv(OUT / "C_skewt_daily.csv", index_col=0, parse_dates=True)
    df = b2[["WML_ret", "mkt_excess", "Ib_bear", "w_DM2016_realtime"]].join(
        c[["sigma", "rho", "skew", "risk", "w_skt_risk_Ib_realtime"]], how="inner")
    df["rvwml"] = (np.log1p(df["WML_ret"]) ** 2).rolling(126).sum().shift(1) / 6
    return df

def zscore(s, window=Z_WINDOW):
    m = s.rolling(window, min_periods=window).mean()
    sd = s.rolling(window, min_periods=window).std()
    return (s - m) / sd

# ---------------------------------------------------------------- variants
def build_signals(df):
    """Each entry: predictor x_t used in WML[t+1] ~ 1 + x_t. Add new variants here."""
    return {
        "risk (baseline)": df["risk"],
        "risk z-score": zscore(df["risk"]),
        "rho only": df["rho"],
        "rho z-score": zscore(df["rho"]),
    }


def build_positions(df):
    y = df["WML_ret"].values
    Ib = df["Ib_bear"].values
    i0 = np.argmax(df.index.year >= 1930) - 1
    W = {}
    for name, x in build_signals(df).items():
        F = expanding_ols_forecast(x.values.astype(float), y, i0)
        W[name] = F / df["rvwml"].values
        # Sign restriction: no shorting WML outside bear markets
        W[name + " | signed"] = np.where(Ib == 1, F, np.maximum(F, 0)) / df["rvwml"].values
    W = pd.DataFrame(W, index=df.index)
    w = scale_realtime(W, df["WML_ret"], df["mkt_excess"])
    # Benchmarks already scaled in real time by B2 / C
    w["DM2016 (benchmark)"] = df["w_DM2016_realtime"]
    w["skt_risk_Ib (benchmark)"] = df["w_skt_risk_Ib_realtime"]
    return w


# ---------------------------------------------------------------- evaluation
def evaluate(df, w):
    R = w.shift(1).mul(df["WML_ret"], axis=0)
    tables = {}
    for a, z, label in PERIODS:
        common = R.loc[a:z].dropna()
        table = pd.concat({s: perf(common[s]) for s in w.columns}, axis=1).T.round(2)
        table["Observations"] = len(common)
        table["Sample start"] = str(common.index.min().date())
        table["Sample end"] = str(common.index.max().date())
        tables[label] = table
    return tables


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=OUT)
    parser.add_argument("--output-dir", type=Path, default=RESULTS / "exploratory_skewt_repair")
    args = parser.parse_args()
    OUT = args.input_dir.resolve()
    destination = args.output_dir.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    print("EXPLORATORY: gross returns; recent extension is not an untouched holdout.")
    df = load()
    if not SHOW_OOS:
        df = df.loc[:"2023-12-31"]
    w = build_positions(df)
    for label, tbl in evaluate(df, w).items():
        print(f"\n=== {label} ===")
        print(tbl.to_string())
    w.to_csv(destination / "D_design_variant_positions.csv")
    print("\n=== Positions 1935-2023 ===")
    ws = w.loc["1935":"2023"]
    diag = pd.DataFrame({
        "Avg position": ws.mean(),
        "Share at -2": (ws <= W_MIN).mean(),
        "Share at +4": (ws >= W_MAX).mean(),
    }).round(3)
    print(diag.to_string())
    R = w.shift(1).mul(df["WML_ret"], axis=0)
    cols = ["risk z-score | signed", "DM2016 (benchmark)"]
    print("\n=== Ann. vol % by decade ===")
    print((R[cols].groupby(R.index.year // 10 * 10).std() * np.sqrt(252) * 100).round(1).to_string())
