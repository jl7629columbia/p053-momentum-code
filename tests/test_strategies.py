"""Run: python test_strategies.py   (from the project root: python tests/test_strategies.py; about one minute)

Tests for strategy_core.py and skewt_core.py:
  1. Hand-checkable cases: expanding OLS, rolling hedge betas, transaction-cost formula, bootstrap.
  2. Reproduction: strategy_core rebuilds the real-time weights saved by 2_strategies.ipynb.
  3. No look-ahead (truncation): recomputing on data cut at date T gives identical weights,
     bear indicators, hedge betas and skew-t parameters/filter paths for every date <= T.
  4. No look-ahead (perturbation): scrambling returns after T leaves every value <= T unchanged.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))  # import p053 without installing
from p053.paths import DATA, AUTHOR, BASELINE, RESULTS
from pathlib import Path
import numpy as np
import pandas as pd
from p053 import strategy_core as sc

ROOT = Path(__file__).resolve().parents[1]
OUT = RESULTS
CUTOFFS = ["1932-06-30", "1987-10-30", "2009-03-31", "2024-06-28"]


def same(a, b, tol=1e-12):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.allclose(a, b, atol=tol, rtol=0, equal_nan=True)


def test_hand_cases():
    rng = np.random.default_rng(1)
    x = rng.normal(size=60); y = 0.5 + 2 * np.r_[np.nan, x[:-1]] + rng.normal(size=60) * .1
    mu = sc.expanding_ols_forecast(x, y, 10)
    j = 40
    b = np.linalg.lstsq(np.column_stack([np.ones(j), x[:j]]), y[1:j + 1], rcond=None)[0]
    assert np.isclose(mu[j], b[0] + b[1] * x[j - 1]), "expanding OLS forecast"

    X = pd.DataFrame(rng.normal(size=(300, 2)), columns=["f1", "f2"])
    yy = pd.Series(0.3 * X.f1 - 0.7 * X.f2 + rng.normal(size=300) * .01)
    B = sc.rolling_beta(yy, X, win=50)
    t = 200
    Z = np.column_stack([np.ones(50), X.values[t - 50:t]])
    bt = np.linalg.lstsq(Z, yy.values[t - 50:t], rcond=None)[0]
    assert np.allclose(B.iloc[t].values, bt, atol=1e-8), "rolling beta uses days t-50..t-1"

    w = pd.Series([1.0, 1.5, 1.5]); r = pd.Series([0.0, 0.02, -0.01])
    n = sc.net_paper(w, r, 0.001)
    assert np.isclose(n.iloc[1], (1 + 1.0 * .02) * (1 - .001 * .5) - 1), "paper cost formula"

    s = pd.Series(rng.normal(size=500))
    est, lo, hi, p = sc.block_bootstrap_sharpe_diff(s, s, reps=200)
    assert est == 0 and lo == 0 and hi == 0 and p == 1.0, "bootstrap of identical series"

    w = pd.Series([1.0, -2.0, 0.5])
    bc = sc.borrow_cost(w, 0.0252, 0.0504)
    assert np.isnan(bc.iloc[0]) and np.isclose(bc.iloc[1], 1e-4) and np.isclose(bc.iloc[2], 4e-4), \
        "borrow cost: short losers when w > 0, short winners when w < 0, on |w| of yesterday's position"


def load():
    return sc.load_daily_extended(AUTHOR, DATA, OUT / "A_wml_daily_12_2.csv")


def weights(df):
    W, Ib = sc.signals_daily(df)
    w, _ = sc.scale_realtime(W, df["WML"], df["mkt"])
    return W, w, Ib


def test_default_parameters(df, W):
    W2, _ = sc.signals_daily(df, var_win=126, bear_win=504)
    assert same(W2, W), "explicit default parameters differ from the defaults"


def test_reproduces_notebook2(df, W, w, Ib):
    saved = pd.read_csv(OUT / "B2_strategies_daily.csv", index_col=0, parse_dates=True)
    assert saved.index.equals(df.index), "date index differs from B2_strategies_daily.csv"
    for s in sc.STRATS:
        assert same(w[s], saved[f"w_{s}_realtime"], 1e-10), f"{s} real-time weight differs from notebook 2"
    assert same(Ib, saved["Ib_bear"]), "bear indicator differs from notebook 2"


def test_truncation(df, W, w, Ib):
    for cut in CUTOFFS:
        d = df.loc[:cut]
        W2, w2, Ib2 = weights(d)
        n = len(d)
        assert same(W2, W.iloc[:n]), f"unscaled weights change when data after {cut} are removed"
        assert same(w2, w.iloc[:n]), f"real-time weights change when data after {cut} are removed"
        assert same(Ib2, Ib.iloc[:n]), f"bear indicator changes when data after {cut} are removed"


def test_perturbation(df, W, w, Ib):
    rng = np.random.default_rng(7)
    cut = "2009-03-31"
    d = df.copy()
    after = d.index > cut
    d.loc[after, "WML"] = rng.normal(0, .05, after.sum())
    d.loc[after, "mkt"] = rng.normal(0, .03, after.sum())
    W2, w2, Ib2 = weights(d)
    n = (~after).sum()
    assert same(w2.iloc[:n], w.iloc[:n]), "scrambling future returns changed past weights"
    assert same(Ib2.iloc[:n], Ib.iloc[:n]), "scrambling future returns changed past bear indicator"


def test_hedge_no_lookahead(df):
    ff = sc.load_ff_daily(DATA).reindex(df.index)[["Mkt-RF", "SMB", "HML"]]
    B = sc.rolling_beta(df["WML"], ff)
    for cut in CUTOFFS:
        n = len(df.loc[:cut])
        B2 = sc.rolling_beta(df["WML"].iloc[:n], ff.iloc[:n])
        assert same(B2, B.iloc[:n]), f"hedge betas change when data after {cut} are removed"
    y = df["WML"].copy(); t = 20000
    y.iloc[t] += 0.5                                   # shock to day t's return
    B3 = sc.rolling_beta(y, ff)
    assert same(B3.iloc[:t + 1], B.iloc[:t + 1]), "beta on day t uses day t's own return"


def test_skewt_no_lookahead(df):
    from p053 import skewt_core as sk
    X = df["WML"].values; dates = df.index
    xi = X[dates.year < 1929]
    E = sk.init_values(xi - xi.mean())
    full = sk.skt_filter(X, np.array([.001, .06, .004]), E, .15, True)
    n = 15000
    part = sk.skt_filter(X[:n], np.array([.001, .06, .004]), E, .15, True)
    for a, b in zip(full[1:], part[1:]):
        assert same(a[:n + 1], b), "skew-t filter path depends on future data"
    cut = "1931-06-30"
    n = len(df.loc[:cut])
    _, est_a, p_a = sk.real_time(X[:n], dates[:n], E, 25499)
    _, est_b, p_b = sk.real_time(X[:n + 400], dates[:n + 400], E, 25499)
    common = p_a.index.intersection(p_b.index)
    assert len(common) == len(p_a) and same(p_a.loc[common], p_b.loc[common], 1e-12), \
        "real-time skew-t parameters change when later data are added"


def main():
    test_hand_cases()
    df = load()
    W, w, Ib = weights(df)
    test_reproduces_notebook2(df, W, w, Ib)
    test_default_parameters(df, W)
    test_truncation(df, W, w, Ib)
    test_perturbation(df, W, w, Ib)
    test_hedge_no_lookahead(df)
    test_skewt_no_lookahead(df)
    print("PASS: hand cases (incl. borrow cost), reproduction of notebook-2 weights, default parameters, truncation and perturbation "
          "no-look-ahead checks for strategy weights, bear indicator, hedge betas and skew-t estimates.")


if __name__ == "__main__":
    main()
